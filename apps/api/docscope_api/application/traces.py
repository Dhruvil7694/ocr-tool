"""Canonical trace ingestion contracts and application service for P06."""

from __future__ import annotations

import hashlib
import json
import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from io import BytesIO
from typing import Protocol

from docscope_api.application.artifacts import (
    ArtifactCatalogService,
    ArtifactCreateCommand,
    ArtifactObjectNotFound,
    ArtifactParent,
)
from docscope_api.application.jobs import OutboxEventCreateCommand
from docscope_domain import (
    ArtifactId,
    ArtifactKind,
    ArtifactLineageRelationship,
    DocumentId,
    PageId,
    PipelineExecutionId,
    PipelineExecutionStatus,
    PipelineStageId,
    ProducerType,
    ProjectScope,
    TraceId,
    require_aware_datetime,
)
from docscope_domain.value_objects import require_non_empty

logger = logging.getLogger(__name__)

CANONICAL_TRACE_SCHEMA_VERSION = 1
TRACE_PRODUCER_VERSION = "docscope-p06"
TRACE_INGESTED_EVENT = "trace.ingested"

MAX_TRACE_PAYLOAD_BYTES = 1_048_576
MAX_STAGES = 64
MAX_ARTIFACT_REFS = 128
MAX_FIELDS = 500
MAX_BOXES = 5_000
MAX_TABLES = 100
MAX_METADATA_ENTRIES = 64
MAX_METADATA_VALUE_LENGTH = 512
MAX_ERROR_MESSAGE_LENGTH = 1_000


class TraceIngestionError(Exception):
    """Base error for canonical trace ingestion failures."""

    code = "TRACE_INGESTION_ERROR"


class TraceValidationError(TraceIngestionError):
    """Raised when a canonical trace violates the P06 contract."""

    code = "VALIDATION_FAILED"


class TraceConflictError(TraceIngestionError):
    """Raised when an idempotency or execution identity conflict is detected."""

    code = "IDEMPOTENCY_CONFLICT"


class TraceNotFoundError(TraceIngestionError):
    """Raised when required scoped persistence rows do not exist."""

    code = "NOT_FOUND"


class CanonicalStageType(StrEnum):
    PREPROCESSING = "preprocessing"
    OCR = "ocr"
    LAYOUT = "layout"
    TABLE_EXTRACTION = "table_extraction"
    CHUNKING = "chunking"
    VLM_INFERENCE = "vlm_inference"
    FIELD_EXTRACTION = "field_extraction"
    VALIDATION = "validation"
    CUSTOM = "custom"


class CanonicalStageStatus(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    SKIPPED = "skipped"


class CanonicalFieldValueType(StrEnum):
    STRING = "string"
    NUMBER = "number"
    CURRENCY = "currency"
    DATE = "date"
    BOOLEAN = "boolean"
    ADDRESS = "address"
    JSON = "json"


class CanonicalBoxKind(StrEnum):
    WORD = "word"
    LINE = "line"
    PARAGRAPH = "paragraph"
    FIELD = "field"
    TABLE_CELL = "table_cell"
    SIGNATURE = "signature"
    CHECKBOX = "checkbox"


JsonScalar = str | int | float | bool | None
JsonObject = Mapping[str, object]
Metadata = Mapping[str, JsonScalar]


@dataclass(frozen=True, slots=True)
class CanonicalPipelineRef:
    name: str
    version_key: str
    engine_name: str
    engine_version: str
    pipeline_version_id: str | None = None
    prompt_version_id: str | None = None
    schema_version_id: str | None = None
    plugin_version_id: str | None = None

    def __post_init__(self) -> None:
        require_non_empty(self.name, "pipeline name")
        require_non_empty(self.version_key, "pipeline version key")
        require_non_empty(self.engine_name, "engine name")
        require_non_empty(self.engine_version, "engine version")


@dataclass(frozen=True, slots=True)
class CanonicalArtifactRef:
    artifact_id: ArtifactId
    role: str
    stage_id: PipelineStageId | None = None

    def __post_init__(self) -> None:
        require_non_empty(self.role, "artifact role")


@dataclass(frozen=True, slots=True)
class CanonicalTraceStage:
    stage_id: PipelineStageId
    stage_type: CanonicalStageType
    order: int
    status: CanonicalStageStatus
    started_at: datetime
    finished_at: datetime
    input_artifact_ids: tuple[ArtifactId, ...]
    output_artifact_ids: tuple[ArtifactId, ...]
    parent_stage_ids: tuple[PipelineStageId, ...]
    metadata: Metadata
    provider: str | None = None
    provider_version: str | None = None

    def __post_init__(self) -> None:
        if self.order < 1:
            raise TraceValidationError("stage order must be positive")
        require_aware_datetime(self.started_at, "stage.started_at")
        require_aware_datetime(self.finished_at, "stage.finished_at")
        if self.finished_at < self.started_at:
            raise TraceValidationError("stage finished_at cannot precede started_at")
        if self.stage_type is CanonicalStageType.CUSTOM and "extension_type" not in self.metadata:
            raise TraceValidationError("custom stages require metadata.extension_type")
        if self.provider is not None:
            require_non_empty(self.provider, "stage provider")
        if self.provider_version is not None:
            require_non_empty(self.provider_version, "stage provider version")
        _validate_metadata(self.metadata, field_name="stage metadata")


@dataclass(frozen=True, slots=True)
class CanonicalBox:
    box_id: str
    page_id: PageId
    kind: CanonicalBoxKind
    x: float
    y: float
    width: float
    height: float
    label: str | None = None
    text: str | None = None
    confidence: float | None = None
    source_ref: str | None = None

    def __post_init__(self) -> None:
        require_non_empty(self.box_id, "box id")
        if self.x < 0 or self.y < 0 or self.width <= 0 or self.height <= 0:
            raise TraceValidationError("box coordinates must be normalized positive dimensions")
        _validate_confidence(self.confidence, "box confidence")


@dataclass(frozen=True, slots=True)
class CanonicalField:
    field_id: str
    field_key: str
    field_label: str
    value_type: CanonicalFieldValueType
    value_text: str | None = None
    normalized_value: object | None = None
    confidence: float | None = None
    page_id: PageId | None = None
    bbox_id: str | None = None
    source: JsonObject | None = None

    def __post_init__(self) -> None:
        require_non_empty(self.field_id, "field id")
        require_non_empty(self.field_key, "field key")
        require_non_empty(self.field_label, "field label")
        _validate_confidence(self.confidence, "field confidence")
        if self.bbox_id is not None:
            require_non_empty(self.bbox_id, "field bbox id")


@dataclass(frozen=True, slots=True)
class CanonicalTable:
    table_id: str
    page_id: PageId
    row_count: int
    column_count: int
    label: str | None = None
    bbox: JsonObject | None = None
    cells: Sequence[JsonObject] | None = None
    confidence: float | None = None

    def __post_init__(self) -> None:
        require_non_empty(self.table_id, "table id")
        if self.row_count < 0 or self.column_count < 0:
            raise TraceValidationError("table dimensions must not be negative")
        _validate_confidence(self.confidence, "table confidence")


@dataclass(frozen=True, slots=True)
class CanonicalTraceError:
    code: str
    message: str
    category: str
    stage_id: PipelineStageId | None = None
    occurred_at: datetime | None = None
    retryable: bool | None = None
    artifact_ids: tuple[ArtifactId, ...] = ()

    def __post_init__(self) -> None:
        require_non_empty(self.code, "error code")
        require_non_empty(self.category, "error category")
        message = require_non_empty(self.message, "error message")
        if len(message) > MAX_ERROR_MESSAGE_LENGTH:
            raise TraceValidationError("error message exceeds maximum length")
        if self.occurred_at is not None:
            require_aware_datetime(self.occurred_at, "error occurred_at")


@dataclass(frozen=True, slots=True)
class CanonicalTrace:
    schema_version: int
    trace_id: TraceId
    execution_id: PipelineExecutionId
    scope: ProjectScope
    document_id: DocumentId
    pipeline: CanonicalPipelineRef
    status: PipelineExecutionStatus
    started_at: datetime
    finished_at: datetime
    stages: tuple[CanonicalTraceStage, ...]
    artifacts: tuple[CanonicalArtifactRef, ...]
    fields: tuple[CanonicalField, ...]
    boxes: tuple[CanonicalBox, ...]
    tables: tuple[CanonicalTable, ...]
    errors: tuple[CanonicalTraceError, ...]
    warnings: tuple[str, ...]
    metadata: Metadata

    def __post_init__(self) -> None:
        if self.schema_version != CANONICAL_TRACE_SCHEMA_VERSION:
            raise TraceValidationError("unsupported canonical trace schema_version")
        require_aware_datetime(self.started_at, "trace.started_at")
        require_aware_datetime(self.finished_at, "trace.finished_at")
        if self.finished_at < self.started_at:
            raise TraceValidationError("trace finished_at cannot precede started_at")
        if self.status not in {
            PipelineExecutionStatus.SUCCEEDED,
            PipelineExecutionStatus.FAILED,
            PipelineExecutionStatus.CANCELED,
        }:
            raise TraceValidationError("ingested traces must be terminal")
        if not self.stages:
            raise TraceValidationError("trace must include at least one stage")
        if self.status is PipelineExecutionStatus.FAILED and not self.errors:
            raise TraceValidationError("failed traces must include error evidence")
        if len(self.stages) > MAX_STAGES:
            raise TraceValidationError("trace exceeds maximum stage count")
        if len(self.artifacts) > MAX_ARTIFACT_REFS:
            raise TraceValidationError("trace exceeds maximum artifact reference count")
        if len(self.fields) > MAX_FIELDS:
            raise TraceValidationError("trace exceeds maximum field count")
        if len(self.boxes) > MAX_BOXES:
            raise TraceValidationError("trace exceeds maximum box count")
        if len(self.tables) > MAX_TABLES:
            raise TraceValidationError("trace exceeds maximum table count")
        _validate_metadata(self.metadata, field_name="trace metadata")
        _validate_stage_graph(self.stages)
        _validate_extract_references(self)


@dataclass(frozen=True, slots=True)
class ExistingTrace:
    execution_id: PipelineExecutionId
    trace_id: TraceId
    raw_artifact_id: ArtifactId
    normalized_artifact_id: ArtifactId
    raw_checksum: str


@dataclass(frozen=True, slots=True)
class PersistedTrace:
    execution_id: PipelineExecutionId
    trace_id: TraceId
    raw_artifact_id: ArtifactId
    normalized_artifact_id: ArtifactId
    created: bool


@dataclass(frozen=True, slots=True)
class TraceIngestionCommand:
    trace: CanonicalTrace
    raw_payload: JsonObject
    idempotency_key: str
    received_at: datetime

    def __post_init__(self) -> None:
        require_non_empty(self.idempotency_key, "idempotency key")
        require_aware_datetime(self.received_at, "received_at")


class TraceIngestionStore(Protocol):
    def project_scope(self, organization_id: str, project_id: str) -> ProjectScope | None: ...

    def validate_references(self, trace: CanonicalTrace) -> None: ...

    def find_existing(
        self,
        trace: CanonicalTrace,
        *,
        idempotency_key: str,
    ) -> ExistingTrace | None: ...

    def persist(
        self,
        trace: CanonicalTrace,
        *,
        idempotency_key: str,
        raw_artifact_id: ArtifactId,
        normalized_artifact_id: ArtifactId,
        table_cell_artifact_ids: Mapping[str, ArtifactId],
        received_at: datetime,
    ) -> PersistedTrace: ...


class TraceIngestionService:
    """Validates and persists provider-independent canonical traces."""

    def __init__(
        self,
        *,
        store: TraceIngestionStore,
        artifact_service: ArtifactCatalogService,
    ) -> None:
        self._store = store
        self._artifact_service = artifact_service

    def ingest(self, command: TraceIngestionCommand) -> PersistedTrace:
        scope = self._store.project_scope(
            command.trace.scope.organization_id.value,
            command.trace.scope.project_id.value,
        )
        if scope != command.trace.scope:
            raise TraceNotFoundError("project was not found in organization scope")

        raw_payload_bytes = canonical_json_bytes(command.raw_payload)
        raw_checksum = _sha256_hex(raw_payload_bytes)
        _validate_payload_size(raw_payload_bytes)

        existing = self._store.find_existing(command.trace, idempotency_key=command.idempotency_key)
        if existing is not None:
            if existing.raw_checksum != raw_checksum:
                raise TraceConflictError(
                    "same trace identity or idempotency key has different body"
                )
            logger.info(
                "trace_ingestion_duplicate",
                extra={
                    "trace_id": command.trace.trace_id.value,
                    "execution_id": existing.execution_id.value,
                },
            )
            return PersistedTrace(
                execution_id=existing.execution_id,
                trace_id=existing.trace_id,
                raw_artifact_id=existing.raw_artifact_id,
                normalized_artifact_id=existing.normalized_artifact_id,
                created=False,
            )

        self._store.validate_references(command.trace)
        normalized_payload = normalized_trace_payload(command.trace)
        normalized_payload_bytes = canonical_json_bytes(normalized_payload)
        stored_artifact_ids: list[ArtifactId] = []

        try:
            raw_artifact = self._artifact_service.store(
                ArtifactCreateCommand(
                    artifact_id=_artifact_id("trace_raw", raw_checksum),
                    scope=command.trace.scope,
                    kind=ArtifactKind.RAW_TRACE,
                    content_type="application/json",
                    producer_type=ProducerType.TRACE_INGESTION,
                    producer_version=TRACE_PRODUCER_VERSION,
                    artifact_version=1,
                    created_at=command.received_at,
                    document_id=command.trace.document_id,
                    logical_role="raw_trace",
                    parents=tuple(
                        ArtifactParent(
                            artifact_id=artifact_id,
                            relationship=ArtifactLineageRelationship.EXTRACTED_FROM,
                        )
                        for artifact_id in sorted(
                            _referenced_artifact_ids(command.trace), key=lambda item: item.value
                        )
                    ),
                ),
                BytesIO(raw_payload_bytes),
            )
            stored_artifact_ids.append(raw_artifact.artifact.artifact_id)

            normalized_artifact = self._artifact_service.store(
                ArtifactCreateCommand(
                    artifact_id=_artifact_id(
                        "trace_normalized",
                        _sha256_hex(normalized_payload_bytes),
                    ),
                    scope=command.trace.scope,
                    kind=ArtifactKind.NORMALIZED_TRACE,
                    content_type="application/json",
                    producer_type=ProducerType.TRACE_INGESTION,
                    producer_version=TRACE_PRODUCER_VERSION,
                    artifact_version=1,
                    created_at=command.received_at,
                    document_id=command.trace.document_id,
                    logical_role="normalized_trace",
                    parents=(
                        ArtifactParent(
                            artifact_id=raw_artifact.artifact.artifact_id,
                            relationship=ArtifactLineageRelationship.NORMALIZED_FROM,
                        ),
                    ),
                ),
                BytesIO(normalized_payload_bytes),
            )
            stored_artifact_ids.append(normalized_artifact.artifact.artifact_id)

            table_cell_artifact_ids = self._store_table_cell_artifacts(
                command.trace,
                normalized_parent_id=normalized_artifact.artifact.artifact_id,
                received_at=command.received_at,
            )
            stored_artifact_ids.extend(table_cell_artifact_ids.values())

            persisted = self._store.persist(
                command.trace,
                idempotency_key=command.idempotency_key,
                raw_artifact_id=raw_artifact.artifact.artifact_id,
                normalized_artifact_id=normalized_artifact.artifact.artifact_id,
                table_cell_artifact_ids=table_cell_artifact_ids,
                received_at=command.received_at,
            )
        except Exception:
            for artifact_id in reversed(stored_artifact_ids):
                try:
                    self._artifact_service.delete_object_only(command.trace.scope, artifact_id)
                except ArtifactObjectNotFound:
                    continue
            raise

        logger.info(
            "trace_ingested",
            extra={
                "trace_id": persisted.trace_id.value,
                "execution_id": persisted.execution_id.value,
                "stage_count": len(command.trace.stages),
                "artifact_reference_count": len(command.trace.artifacts),
            },
        )
        return persisted

    def _store_table_cell_artifacts(
        self,
        trace: CanonicalTrace,
        *,
        normalized_parent_id: ArtifactId,
        received_at: datetime,
    ) -> dict[str, ArtifactId]:
        artifact_ids: dict[str, ArtifactId] = {}
        for table in trace.tables:
            if table.cells is None:
                continue
            cells_payload = {"table_id": table.table_id, "cells": list(table.cells)}
            cells_bytes = canonical_json_bytes(cells_payload)
            artifact_id = _artifact_id("table_cells", _sha256_hex(cells_bytes))
            self._artifact_service.store(
                ArtifactCreateCommand(
                    artifact_id=artifact_id,
                    scope=trace.scope,
                    kind=ArtifactKind.TABLE_CELLS,
                    content_type="application/json",
                    producer_type=ProducerType.TRACE_INGESTION,
                    producer_version=TRACE_PRODUCER_VERSION,
                    artifact_version=1,
                    created_at=received_at,
                    document_id=trace.document_id,
                    logical_role=f"table_cells:{table.table_id}",
                    parents=(
                        ArtifactParent(
                            artifact_id=normalized_parent_id,
                            relationship=ArtifactLineageRelationship.EXTRACTED_FROM,
                        ),
                    ),
                ),
                BytesIO(cells_bytes),
            )
            artifact_ids[table.table_id] = artifact_id
        return artifact_ids


def canonical_json_bytes(payload: JsonObject) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode(
        "utf-8"
    )


def normalized_trace_payload(trace: CanonicalTrace) -> dict[str, object]:
    return {
        "schema_version": trace.schema_version,
        "trace_id": trace.trace_id.value,
        "execution_id": trace.execution_id.value,
        "organization_id": trace.scope.organization_id.value,
        "project_id": trace.scope.project_id.value,
        "document_id": trace.document_id.value,
        "pipeline": {
            "name": trace.pipeline.name,
            "version_key": trace.pipeline.version_key,
            "engine_name": trace.pipeline.engine_name,
            "engine_version": trace.pipeline.engine_version,
            "pipeline_version_id": trace.pipeline.pipeline_version_id,
            "prompt_version_id": trace.pipeline.prompt_version_id,
            "schema_version_id": trace.pipeline.schema_version_id,
            "plugin_version_id": trace.pipeline.plugin_version_id,
        },
        "status": trace.status.value,
        "started_at": trace.started_at.isoformat(),
        "finished_at": trace.finished_at.isoformat(),
        "stages": [
            {
                "stage_id": stage.stage_id.value,
                "type": stage.stage_type.value,
                "order": stage.order,
                "status": stage.status.value,
                "started_at": stage.started_at.isoformat(),
                "finished_at": stage.finished_at.isoformat(),
                "input_artifact_ids": [item.value for item in stage.input_artifact_ids],
                "output_artifact_ids": [item.value for item in stage.output_artifact_ids],
                "parent_stage_ids": [item.value for item in stage.parent_stage_ids],
                "provider": stage.provider,
                "provider_version": stage.provider_version,
                "metadata": dict(stage.metadata),
            }
            for stage in sorted(trace.stages, key=lambda item: (item.order, item.stage_id.value))
        ],
        "artifacts": [
            {
                "artifact_id": artifact.artifact_id.value,
                "role": artifact.role,
                "stage_id": artifact.stage_id.value if artifact.stage_id is not None else None,
            }
            for artifact in sorted(trace.artifacts, key=lambda item: item.artifact_id.value)
        ],
        "boxes": [
            {
                "box_id": box.box_id,
                "page_id": box.page_id.value,
                "kind": box.kind.value,
                "x": box.x,
                "y": box.y,
                "width": box.width,
                "height": box.height,
                "label": box.label,
                "text": box.text,
                "confidence": box.confidence,
                "source_ref": box.source_ref,
            }
            for box in sorted(trace.boxes, key=lambda item: item.box_id)
        ],
        "fields": [
            {
                "field_id": field.field_id,
                "field_key": field.field_key,
                "field_label": field.field_label,
                "value_type": field.value_type.value,
                "value_text": field.value_text,
                "normalized_value": field.normalized_value,
                "confidence": field.confidence,
                "page_id": field.page_id.value if field.page_id is not None else None,
                "bbox_id": field.bbox_id,
                "source": field.source,
            }
            for field in sorted(trace.fields, key=lambda item: item.field_id)
        ],
        "tables": [
            {
                "table_id": table.table_id,
                "page_id": table.page_id.value,
                "label": table.label,
                "row_count": table.row_count,
                "column_count": table.column_count,
                "bbox": table.bbox,
                "confidence": table.confidence,
                "cells": list(table.cells) if table.cells is not None else None,
            }
            for table in sorted(trace.tables, key=lambda item: item.table_id)
        ],
        "errors": [
            {
                "code": error.code,
                "category": error.category,
                "message": error.message,
                "stage_id": error.stage_id.value if error.stage_id is not None else None,
                "occurred_at": error.occurred_at.isoformat()
                if error.occurred_at is not None
                else None,
                "retryable": error.retryable,
                "artifact_ids": [item.value for item in error.artifact_ids],
            }
            for error in trace.errors
        ],
        "warnings": list(trace.warnings),
        "metadata": dict(trace.metadata),
    }


def trace_ingested_event(
    trace: CanonicalTrace,
    *,
    raw_artifact_id: ArtifactId,
    normalized_artifact_id: ArtifactId,
    created_at: datetime,
) -> OutboxEventCreateCommand:
    return OutboxEventCreateCommand(
        event_id=f"event.trace_ingested.{trace.execution_id.value}",
        organization_id=trace.scope.organization_id,
        project_id=trace.scope.project_id,
        event_type=TRACE_INGESTED_EVENT,
        aggregate_type="pipeline_execution",
        aggregate_id=trace.execution_id.value,
        payload={
            "schema_version": CANONICAL_TRACE_SCHEMA_VERSION,
            "trace_id": trace.trace_id.value,
            "execution_id": trace.execution_id.value,
            "project_id": trace.scope.project_id.value,
            "document_id": trace.document_id.value,
            "raw_artifact_id": raw_artifact_id.value,
            "normalized_artifact_id": normalized_artifact_id.value,
        },
        created_at=created_at,
    )


def _validate_stage_graph(stages: Sequence[CanonicalTraceStage]) -> None:
    seen_stage_ids: set[PipelineStageId] = set()
    seen_orders: set[int] = set()
    graph: dict[PipelineStageId, tuple[PipelineStageId, ...]] = {}
    for stage in stages:
        if stage.stage_id in seen_stage_ids:
            raise TraceValidationError("stage IDs must be unique")
        if stage.order in seen_orders:
            raise TraceValidationError("stage order values must be unique")
        if stage.stage_id in stage.parent_stage_ids:
            raise TraceValidationError("stage cannot parent itself")
        seen_stage_ids.add(stage.stage_id)
        seen_orders.add(stage.order)
        graph[stage.stage_id] = stage.parent_stage_ids

    for stage in stages:
        for parent_id in stage.parent_stage_ids:
            if parent_id not in seen_stage_ids:
                raise TraceValidationError("stage parent reference does not exist")

    visiting: set[PipelineStageId] = set()
    visited: set[PipelineStageId] = set()

    def visit(stage_id: PipelineStageId) -> None:
        if stage_id in visited:
            return
        if stage_id in visiting:
            raise TraceValidationError("stage graph must be acyclic")
        visiting.add(stage_id)
        for parent_id in graph[stage_id]:
            visit(parent_id)
        visiting.remove(stage_id)
        visited.add(stage_id)

    for stage_id in graph:
        visit(stage_id)


def _validate_extract_references(trace: CanonicalTrace) -> None:
    stage_ids = {stage.stage_id for stage in trace.stages}
    artifact_ids = _referenced_artifact_ids(trace)
    box_ids = {box.box_id for box in trace.boxes}
    if len(box_ids) != len(trace.boxes):
        raise TraceValidationError("box IDs must be unique")
    field_ids = {field.field_id for field in trace.fields}
    if len(field_ids) != len(trace.fields):
        raise TraceValidationError("field IDs must be unique")
    table_ids = {table.table_id for table in trace.tables}
    if len(table_ids) != len(trace.tables):
        raise TraceValidationError("table IDs must be unique")
    for artifact in trace.artifacts:
        if artifact.stage_id is not None and artifact.stage_id not in stage_ids:
            raise TraceValidationError("artifact stage reference does not exist")
    for field in trace.fields:
        if field.bbox_id is not None and field.bbox_id not in box_ids:
            raise TraceValidationError("field bbox reference does not exist")
    for error in trace.errors:
        if error.stage_id is not None and error.stage_id not in stage_ids:
            raise TraceValidationError("error stage reference does not exist")
        for artifact_id in error.artifact_ids:
            if artifact_id not in artifact_ids:
                raise TraceValidationError("error artifact reference does not exist")


def _referenced_artifact_ids(trace: CanonicalTrace) -> set[ArtifactId]:
    artifact_ids = {artifact.artifact_id for artifact in trace.artifacts}
    for stage in trace.stages:
        artifact_ids.update(stage.input_artifact_ids)
        artifact_ids.update(stage.output_artifact_ids)
    for error in trace.errors:
        artifact_ids.update(error.artifact_ids)
    return artifact_ids


def _validate_metadata(metadata: Metadata, *, field_name: str) -> None:
    if len(metadata) > MAX_METADATA_ENTRIES:
        raise TraceValidationError(f"{field_name} exceeds maximum entry count")
    for key, value in metadata.items():
        require_non_empty(key, "metadata key")
        if not isinstance(value, str | int | float | bool | None):
            raise TraceValidationError("metadata values must be JSON scalar values")
        if isinstance(value, str) and len(value) > MAX_METADATA_VALUE_LENGTH:
            raise TraceValidationError("metadata string value exceeds maximum length")


def _validate_confidence(value: float | None, field_name: str) -> None:
    if value is not None and not (0 <= value <= 1):
        raise TraceValidationError(f"{field_name} must be between 0 and 1")


def _validate_payload_size(payload_bytes: bytes) -> None:
    if len(payload_bytes) > MAX_TRACE_PAYLOAD_BYTES:
        raise TraceValidationError("trace payload exceeds maximum size")


def _sha256_hex(payload_bytes: bytes) -> str:
    return hashlib.sha256(payload_bytes).hexdigest()


def _artifact_id(prefix: str, checksum: str) -> ArtifactId:
    return ArtifactId(f"{prefix}_{checksum[:24]}")
