"""SQL persistence for P06 canonical trace ingestion."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy import Table
from sqlalchemy.engine import Connection, RowMapping
from sqlalchemy.exc import IntegrityError

from docscope_api.application.traces import (
    CanonicalTrace,
    ExistingTrace,
    PersistedTrace,
    TraceConflictError,
    TraceNotFoundError,
    TraceValidationError,
    trace_ingested_event,
)
from docscope_api.infrastructure.database.outbox import SqlOutboxStore
from docscope_api.infrastructure.database.schema import (
    artifacts,
    bounding_boxes,
    documents,
    extracted_fields,
    ocr_runs,
    pages,
    pipeline_versions,
    plugin_versions,
    projects,
    prompt_versions,
    schema_versions,
    tables,
)
from docscope_domain import (
    ArtifactId,
    DocumentId,
    OrganizationId,
    PageId,
    PipelineExecutionId,
    ProjectId,
    ProjectScope,
)


class SqlTraceIngestionStore:
    """Persists P06 trace projections using the P03 relational schema."""

    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def project_scope(self, organization_id: str, project_id: str) -> ProjectScope | None:
        row = (
            self._connection.execute(
                sa.select(projects.c.organization_id, projects.c.id).where(
                    projects.c.id == project_id,
                    projects.c.organization_id == organization_id,
                    projects.c.archived_at.is_(None),
                )
            )
            .mappings()
            .first()
        )
        if row is None:
            return None
        return ProjectScope(
            organization_id=OrganizationId(str(row["organization_id"])),
            project_id=ProjectId(str(row["id"])),
        )

    def validate_references(self, trace: CanonicalTrace) -> None:
        self._require_document(trace.scope, trace.document_id)
        page_ids = {page_id for page_id in self._document_page_ids(trace.scope, trace.document_id)}
        referenced_page_ids = {box.page_id for box in trace.boxes} | {
            table.page_id for table in trace.tables
        }
        for page_id in referenced_page_ids:
            if page_id not in page_ids:
                raise TraceValidationError(f"page {page_id.value} does not belong to document")
        for field in trace.fields:
            if field.page_id is not None and field.page_id not in page_ids:
                raise TraceValidationError(f"field page {field.page_id.value} does not exist")

        for artifact_id in _referenced_artifact_ids(trace):
            self._require_artifact(trace.scope, trace.document_id, artifact_id)

        self._require_project_version(
            pipeline_versions,
            trace.scope,
            trace.pipeline.pipeline_version_id,
            "pipeline_version_id",
        )
        self._require_project_version(
            prompt_versions,
            trace.scope,
            trace.pipeline.prompt_version_id,
            "prompt_version_id",
        )
        self._require_project_version(
            schema_versions,
            trace.scope,
            trace.pipeline.schema_version_id,
            "schema_version_id",
        )
        if trace.pipeline.plugin_version_id is not None:
            self._require_plugin_version(trace.pipeline.plugin_version_id)

    def find_existing(
        self,
        trace: CanonicalTrace,
        *,
        idempotency_key: str,
    ) -> ExistingTrace | None:
        rows = (
            self._connection.execute(
                sa.select(ocr_runs).where(
                    ocr_runs.c.project_id == trace.scope.project_id.value,
                    sa.or_(
                        ocr_runs.c.id == trace.execution_id.value,
                        ocr_runs.c.external_run_id == idempotency_key,
                    ),
                )
            )
            .mappings()
            .all()
        )
        if not rows:
            return None
        run_ids = {str(row["id"]) for row in rows}
        if len(run_ids) > 1:
            raise TraceConflictError(
                "trace execution id and idempotency key resolve to different runs"
            )
        row = rows[0]
        raw_artifact_id = row["raw_output_artifact_id"]
        normalized_artifact_id = row["normalized_output_artifact_id"]
        if raw_artifact_id is None or normalized_artifact_id is None:
            raise TraceConflictError("existing trace is missing required retained artifacts")
        raw_artifact = self._artifact_row(trace.scope, ArtifactId(str(raw_artifact_id)))
        if raw_artifact is None:
            raise TraceConflictError("existing trace raw artifact is unavailable")
        return ExistingTrace(
            execution_id=PipelineExecutionId(str(row["id"])),
            trace_id=trace.trace_id,
            raw_artifact_id=ArtifactId(str(raw_artifact_id)),
            normalized_artifact_id=ArtifactId(str(normalized_artifact_id)),
            raw_checksum=_checksum_value(str(raw_artifact["checksum"])),
        )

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
        try:
            self._connection.execute(
                ocr_runs.insert().values(
                    id=trace.execution_id.value,
                    organization_id=trace.scope.organization_id.value,
                    project_id=trace.scope.project_id.value,
                    document_id=trace.document_id.value,
                    pipeline_version_id=trace.pipeline.pipeline_version_id,
                    external_run_id=idempotency_key,
                    engine_name=trace.pipeline.engine_name,
                    engine_version=trace.pipeline.engine_version,
                    adapter_plugin_version_id=trace.pipeline.plugin_version_id,
                    status=trace.status.value,
                    started_at=trace.started_at,
                    completed_at=trace.finished_at,
                    raw_output_artifact_id=None,
                    normalized_output_artifact_id=None,
                    cost_cents=None,
                    latency_ms=int((trace.finished_at - trace.started_at).total_seconds() * 1000),
                    error_code=trace.errors[0].code if trace.errors else None,
                    error_message=trace.errors[0].message if trace.errors else None,
                    created_at=received_at,
                )
            )
        except IntegrityError as error:
            raise TraceConflictError("trace execution or idempotency key already exists") from error

        self._connection.execute(
            ocr_runs.update()
            .where(ocr_runs.c.id == trace.execution_id.value)
            .values(
                raw_output_artifact_id=raw_artifact_id.value,
                normalized_output_artifact_id=normalized_artifact_id.value,
            )
        )
        self._connection.execute(
            artifacts.update()
            .where(
                artifacts.c.id.in_(
                    [
                        raw_artifact_id.value,
                        normalized_artifact_id.value,
                        *(artifact_id.value for artifact_id in table_cell_artifact_ids.values()),
                    ]
                )
            )
            .values(ocr_run_id=trace.execution_id.value)
        )
        self._insert_boxes(trace, received_at=received_at)
        self._insert_fields(trace, received_at=received_at)
        self._insert_tables(
            trace,
            table_cell_artifact_ids=table_cell_artifact_ids,
            received_at=received_at,
        )
        SqlOutboxStore(self._connection).add(
            trace_ingested_event(
                trace,
                raw_artifact_id=raw_artifact_id,
                normalized_artifact_id=normalized_artifact_id,
                created_at=received_at,
            )
        )
        return _persisted_trace(
            trace,
            raw_artifact_id=raw_artifact_id,
            normalized_artifact_id=normalized_artifact_id,
        )

    def _insert_boxes(self, trace: CanonicalTrace, *, received_at: datetime) -> None:
        if not trace.boxes:
            return
        self._connection.execute(
            bounding_boxes.insert(),
            [
                {
                    "id": box.box_id,
                    "organization_id": trace.scope.organization_id.value,
                    "project_id": trace.scope.project_id.value,
                    "ocr_run_id": trace.execution_id.value,
                    "page_id": box.page_id.value,
                    "kind": box.kind.value,
                    "label": box.label,
                    "text": box.text,
                    "confidence": _decimal(box.confidence),
                    "x": Decimal(str(box.x)),
                    "y": Decimal(str(box.y)),
                    "width": Decimal(str(box.width)),
                    "height": Decimal(str(box.height)),
                    "source_ref": box.source_ref,
                    "created_at": received_at,
                }
                for box in trace.boxes
            ],
        )

    def _insert_fields(self, trace: CanonicalTrace, *, received_at: datetime) -> None:
        if not trace.fields:
            return
        self._connection.execute(
            extracted_fields.insert(),
            [
                {
                    "id": field.field_id,
                    "organization_id": trace.scope.organization_id.value,
                    "project_id": trace.scope.project_id.value,
                    "document_id": trace.document_id.value,
                    "ocr_run_id": trace.execution_id.value,
                    "page_id": field.page_id.value if field.page_id is not None else None,
                    "field_key": field.field_key,
                    "field_label": field.field_label,
                    "value_text": field.value_text,
                    "normalized_value": field.normalized_value,
                    "value_type": field.value_type.value,
                    "confidence": _decimal(field.confidence),
                    "bbox_id": field.bbox_id,
                    "source_json": field.source,
                    "created_at": received_at,
                }
                for field in trace.fields
            ],
        )

    def _insert_tables(
        self,
        trace: CanonicalTrace,
        *,
        table_cell_artifact_ids: Mapping[str, ArtifactId],
        received_at: datetime,
    ) -> None:
        if not trace.tables:
            return
        self._connection.execute(
            tables.insert(),
            [
                {
                    "id": table.table_id,
                    "organization_id": trace.scope.organization_id.value,
                    "project_id": trace.scope.project_id.value,
                    "ocr_run_id": trace.execution_id.value,
                    "page_id": table.page_id.value,
                    "label": table.label,
                    "row_count": table.row_count,
                    "column_count": table.column_count,
                    "bbox_json": table.bbox,
                    "cells_artifact_id": _artifact_value(
                        table_cell_artifact_ids.get(table.table_id)
                    ),
                    "confidence": _decimal(table.confidence),
                    "created_at": received_at,
                }
                for table in trace.tables
            ],
        )

    def _require_document(self, scope: ProjectScope, document_id: DocumentId) -> None:
        row = (
            self._connection.execute(
                sa.select(documents.c.id).where(
                    documents.c.id == document_id.value,
                    documents.c.organization_id == scope.organization_id.value,
                    documents.c.project_id == scope.project_id.value,
                )
            )
            .mappings()
            .first()
        )
        if row is None:
            raise TraceNotFoundError(f"document {document_id.value} was not found")

    def _document_page_ids(
        self, scope: ProjectScope, document_id: DocumentId
    ) -> tuple[PageId, ...]:
        rows = (
            self._connection.execute(
                sa.select(pages.c.id).where(
                    pages.c.organization_id == scope.organization_id.value,
                    pages.c.project_id == scope.project_id.value,
                    pages.c.document_id == document_id.value,
                )
            )
            .mappings()
            .all()
        )
        return tuple(PageId(str(row["id"])) for row in rows)

    def _require_artifact(
        self,
        scope: ProjectScope,
        document_id: DocumentId,
        artifact_id: ArtifactId,
    ) -> None:
        row = self._artifact_row(scope, artifact_id)
        if row is None:
            raise TraceValidationError(f"artifact {artifact_id.value} was not found")
        row_document_id = row["document_id"]
        if row_document_id is not None and str(row_document_id) != document_id.value:
            raise TraceValidationError(f"artifact {artifact_id.value} belongs to another document")

    def _artifact_row(self, scope: ProjectScope, artifact_id: ArtifactId) -> RowMapping | None:
        return (
            self._connection.execute(
                sa.select(artifacts).where(
                    artifacts.c.id == artifact_id.value,
                    artifacts.c.organization_id == scope.organization_id.value,
                    artifacts.c.project_id == scope.project_id.value,
                )
            )
            .mappings()
            .first()
        )

    def _require_project_version(
        self,
        table: Table,
        scope: ProjectScope,
        version_id: str | None,
        field_name: str,
    ) -> None:
        if version_id is None:
            return
        row = (
            self._connection.execute(
                sa.select(table.c.id).where(
                    table.c.id == version_id,
                    table.c.organization_id == scope.organization_id.value,
                    table.c.project_id == scope.project_id.value,
                )
            )
            .mappings()
            .first()
        )
        if row is None:
            raise TraceValidationError(f"{field_name} does not exist in project scope")

    def _require_plugin_version(self, plugin_version_id: str) -> None:
        row = (
            self._connection.execute(
                sa.select(plugin_versions.c.id).where(plugin_versions.c.id == plugin_version_id)
            )
            .mappings()
            .first()
        )
        if row is None:
            raise TraceValidationError("plugin_version_id does not exist")


def _referenced_artifact_ids(trace: CanonicalTrace) -> set[ArtifactId]:
    artifact_ids = {artifact.artifact_id for artifact in trace.artifacts}
    for stage in trace.stages:
        artifact_ids.update(stage.input_artifact_ids)
        artifact_ids.update(stage.output_artifact_ids)
    for error in trace.errors:
        artifact_ids.update(error.artifact_ids)
    return artifact_ids


def _checksum_value(stable_key: str) -> str:
    return stable_key.split(":", 1)[1] if ":" in stable_key else stable_key


def _decimal(value: float | None) -> Decimal | None:
    return Decimal(str(value)) if value is not None else None


def _artifact_value(artifact_id: ArtifactId | None) -> str | None:
    return artifact_id.value if artifact_id is not None else None


def _persisted_trace(
    trace: CanonicalTrace,
    *,
    raw_artifact_id: ArtifactId,
    normalized_artifact_id: ArtifactId,
) -> PersistedTrace:
    return PersistedTrace(
        execution_id=trace.execution_id,
        trace_id=trace.trace_id,
        raw_artifact_id=raw_artifact_id,
        normalized_artifact_id=normalized_artifact_id,
        created=True,
    )
