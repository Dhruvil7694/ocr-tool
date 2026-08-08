from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import BinaryIO

import pytest

from docscope_api.application.artifacts import (
    ArtifactCreateCommand,
    ArtifactObjectNotFound,
    CatalogedArtifact,
    StorageLocator,
)
from docscope_api.application.traces import (
    CanonicalArtifactRef,
    CanonicalBox,
    CanonicalBoxKind,
    CanonicalField,
    CanonicalFieldValueType,
    CanonicalPipelineRef,
    CanonicalStageStatus,
    CanonicalStageType,
    CanonicalTable,
    CanonicalTrace,
    CanonicalTraceStage,
    ExistingTrace,
    PersistedTrace,
    TraceConflictError,
    TraceIngestionCommand,
    TraceIngestionService,
    TraceValidationError,
    canonical_json_bytes,
)
from docscope_domain import (
    Artifact,
    ArtifactId,
    ArtifactKind,
    ArtifactLineage,
    Checksum,
    DocumentId,
    OrganizationId,
    PageId,
    PipelineExecutionId,
    PipelineExecutionStatus,
    PipelineStageId,
    ProjectId,
    ProjectScope,
    Provenance,
    TraceId,
)

NOW = datetime(2026, 8, 8, 12, tzinfo=UTC)
SCOPE = ProjectScope(OrganizationId("org_trace"), ProjectId("project_trace"))


class FakeTraceStore:
    def __init__(self, *, existing: ExistingTrace | None = None) -> None:
        self.existing = existing
        self.persisted: PersistedTrace | None = None
        self.validated = False

    def project_scope(self, organization_id: str, project_id: str) -> ProjectScope | None:
        if organization_id == SCOPE.organization_id.value and project_id == SCOPE.project_id.value:
            return SCOPE
        return None

    def validate_references(self, trace: CanonicalTrace) -> None:
        self.validated = True

    def find_existing(
        self,
        trace: CanonicalTrace,
        *,
        idempotency_key: str,
    ) -> ExistingTrace | None:
        return self.existing

    def persist(
        self,
        trace: CanonicalTrace,
        *,
        idempotency_key: str,
        raw_artifact_id: ArtifactId,
        normalized_artifact_id: ArtifactId,
        table_cell_artifact_ids: Mapping[str, ArtifactId],
        received_at: datetime,
    ) -> PersistedTrace:
        self.persisted = PersistedTrace(
            execution_id=trace.execution_id,
            trace_id=trace.trace_id,
            raw_artifact_id=raw_artifact_id,
            normalized_artifact_id=normalized_artifact_id,
            created=True,
        )
        return self.persisted


class FakeArtifactService:
    def __init__(self) -> None:
        self.records: dict[str, CatalogedArtifact] = {}
        self.deleted: list[str] = []

    def store(self, command: ArtifactCreateCommand, body: BinaryIO) -> CatalogedArtifact:
        data = body.read()

        artifact = Artifact(
            artifact_id=command.artifact_id,
            scope=command.scope,
            kind=command.kind,
            content_type=command.content_type,
            byte_size=len(data),
            checksum=Checksum("sha256", hashlib.sha256(data).hexdigest()),
            provenance=Provenance(command.producer_type, command.producer_version),
            artifact_version=command.artifact_version,
            created_at=command.created_at,
            document_id=command.document_id,
            logical_role=command.logical_role,
        )
        lineage = tuple(
            ArtifactLineage(
                parent_artifact_id=parent.artifact_id,
                child_artifact_id=command.artifact_id,
                relationship=parent.relationship,
                created_at=command.created_at,
            )
            for parent in command.parents
        )
        record = CatalogedArtifact(
            artifact=artifact,
            storage_locator=StorageLocator("s3://docscope-local/fake"),
            lineage=lineage,
        )
        self.records[command.artifact_id.value] = record
        return record

    def delete_object_only(self, scope: ProjectScope, artifact_id: ArtifactId) -> None:
        if artifact_id.value not in self.records:
            raise ArtifactObjectNotFound(artifact_id.value)
        self.deleted.append(artifact_id.value)


def _trace() -> CanonicalTrace:
    return CanonicalTrace(
        schema_version=1,
        trace_id=TraceId("trace_1"),
        execution_id=PipelineExecutionId("run_1"),
        scope=SCOPE,
        document_id=DocumentId("document_1"),
        pipeline=CanonicalPipelineRef(
            name="Invoice Extractor",
            version_key="v1",
            engine_name="external",
            engine_version="2026.08",
        ),
        status=PipelineExecutionStatus.SUCCEEDED,
        started_at=NOW,
        finished_at=NOW + timedelta(seconds=2),
        stages=(
            CanonicalTraceStage(
                stage_id=PipelineStageId("stage_ocr"),
                stage_type=CanonicalStageType.OCR,
                order=1,
                status=CanonicalStageStatus.SUCCEEDED,
                started_at=NOW,
                finished_at=NOW + timedelta(seconds=1),
                input_artifact_ids=(ArtifactId("artifact_input"),),
                output_artifact_ids=(),
                parent_stage_ids=(),
                metadata={"provider": "external"},
            ),
        ),
        artifacts=(CanonicalArtifactRef(ArtifactId("artifact_input"), role="source_document"),),
        fields=(
            CanonicalField(
                field_id="field_invoice_number",
                field_key="invoice_number",
                field_label="Invoice Number",
                value_type=CanonicalFieldValueType.STRING,
                value_text="INV-001",
                page_id=PageId("page_1"),
                bbox_id="box_1",
            ),
        ),
        boxes=(
            CanonicalBox(
                box_id="box_1",
                page_id=PageId("page_1"),
                kind=CanonicalBoxKind.FIELD,
                x=0.1,
                y=0.1,
                width=0.2,
                height=0.05,
            ),
        ),
        tables=(
            CanonicalTable(
                table_id="table_items",
                page_id=PageId("page_1"),
                label="Items",
                row_count=1,
                column_count=2,
                cells=({"row": 1, "column": 1, "text": "Widget"},),
            ),
        ),
        errors=(),
        warnings=(),
        metadata={"source": "test"},
    )


def test_canonical_trace_rejects_duplicate_stage_ids() -> None:
    trace = _trace()
    duplicate = replace(trace.stages[0], order=2)

    with pytest.raises(TraceValidationError, match="stage IDs"):
        replace(trace, stages=(trace.stages[0], duplicate))


def test_canonical_trace_rejects_stage_cycles() -> None:
    trace = _trace()
    first = replace(
        trace.stages[0],
        parent_stage_ids=(PipelineStageId("stage_extract"),),
    )
    second = CanonicalTraceStage(
        stage_id=PipelineStageId("stage_extract"),
        stage_type=CanonicalStageType.FIELD_EXTRACTION,
        order=2,
        status=CanonicalStageStatus.SUCCEEDED,
        started_at=NOW + timedelta(seconds=1),
        finished_at=NOW + timedelta(seconds=2),
        input_artifact_ids=(),
        output_artifact_ids=(),
        parent_stage_ids=(PipelineStageId("stage_ocr"),),
        metadata={},
    )

    with pytest.raises(TraceValidationError, match="acyclic"):
        replace(trace, stages=(first, second))


def test_failed_trace_requires_error_evidence() -> None:
    trace = _trace()

    with pytest.raises(TraceValidationError, match="error evidence"):
        replace(trace, status=PipelineExecutionStatus.FAILED)


def test_service_returns_existing_for_same_idempotent_payload() -> None:
    trace = _trace()
    raw_payload = {"trace_id": trace.trace_id.value}
    checksum = hashlib.sha256(canonical_json_bytes(raw_payload)).hexdigest()
    existing = ExistingTrace(
        execution_id=trace.execution_id,
        trace_id=trace.trace_id,
        raw_artifact_id=ArtifactId("artifact_raw"),
        normalized_artifact_id=ArtifactId("artifact_normalized"),
        raw_checksum=checksum,
    )
    store = FakeTraceStore(existing=existing)

    result = TraceIngestionService(
        store=store,
        artifact_service=FakeArtifactService(),  # type: ignore[arg-type]
    ).ingest(
        TraceIngestionCommand(
            trace=trace,
            raw_payload=raw_payload,
            idempotency_key="idem_1",
            received_at=NOW,
        )
    )

    assert result.created is False
    assert store.validated is False


def test_service_rejects_same_identity_with_different_payload() -> None:
    trace = _trace()
    existing = ExistingTrace(
        execution_id=trace.execution_id,
        trace_id=trace.trace_id,
        raw_artifact_id=ArtifactId("artifact_raw"),
        normalized_artifact_id=ArtifactId("artifact_normalized"),
        raw_checksum="0" * 64,
    )

    with pytest.raises(TraceConflictError):
        TraceIngestionService(
            store=FakeTraceStore(existing=existing),
            artifact_service=FakeArtifactService(),  # type: ignore[arg-type]
        ).ingest(
            TraceIngestionCommand(
                trace=trace,
                raw_payload={"trace_id": trace.trace_id.value},
                idempotency_key="idem_1",
                received_at=NOW,
            )
        )


def test_service_stores_raw_normalized_and_table_cell_artifacts() -> None:
    trace = _trace()
    store = FakeTraceStore()
    artifacts = FakeArtifactService()

    result = TraceIngestionService(
        store=store,
        artifact_service=artifacts,  # type: ignore[arg-type]
    ).ingest(
        TraceIngestionCommand(
            trace=trace,
            raw_payload={"trace_id": trace.trace_id.value},
            idempotency_key="idem_1",
            received_at=NOW,
        )
    )

    assert result.created is True
    assert store.validated is True
    assert store.persisted == result
    assert len(artifacts.records) == 3
    assert any(
        record.artifact.kind is ArtifactKind.NORMALIZED_TRACE
        for record in artifacts.records.values()
    )
