"""P06 canonical trace ingestion API."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Header, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field

from docscope_api.application.artifacts import (
    AllowAllArtifactAccess,
    ArtifactCatalogService,
)
from docscope_api.application.traces import (
    CANONICAL_TRACE_SCHEMA_VERSION,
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
    CanonicalTraceError,
    CanonicalTraceStage,
    PersistedTrace,
    TraceConflictError,
    TraceIngestionCommand,
    TraceIngestionError,
    TraceIngestionService,
    TraceNotFoundError,
    TraceValidationError,
)
from docscope_api.config import Settings
from docscope_api.infrastructure.database.artifact_catalog import SqlArtifactCatalog
from docscope_api.infrastructure.database.engine import create_configured_engine
from docscope_api.infrastructure.database.traces import SqlTraceIngestionStore
from docscope_api.infrastructure.storage.keys import DeterministicArtifactKeyPolicy
from docscope_api.infrastructure.storage.s3 import S3ArtifactStorage
from docscope_domain import (
    ArtifactId,
    DocumentId,
    DomainError,
    OrganizationId,
    PageId,
    PipelineExecutionId,
    PipelineExecutionStatus,
    PipelineStageId,
    ProjectId,
    ProjectScope,
    TraceId,
)


class ErrorEnvelope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    error: dict[str, str]


class PipelineRefPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    version_key: str = Field(min_length=1)
    engine_name: str = Field(min_length=1)
    engine_version: str = Field(min_length=1)
    pipeline_version_id: str | None = None
    prompt_version_id: str | None = None
    schema_version_id: str | None = None
    plugin_version_id: str | None = None


class ArtifactRefPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    artifact_id: str
    role: str = Field(min_length=1)
    stage_id: str | None = None


class TraceStagePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stage_id: str
    type: CanonicalStageType
    order: int
    status: CanonicalStageStatus
    started_at: datetime
    finished_at: datetime
    input_artifact_ids: list[str] = Field(default_factory=list)
    output_artifact_ids: list[str] = Field(default_factory=list)
    parent_stage_ids: list[str] = Field(default_factory=list)
    provider: str | None = None
    provider_version: str | None = None
    metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)


class BoxPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    box_id: str
    page_id: str
    kind: CanonicalBoxKind
    x: float
    y: float
    width: float
    height: float
    label: str | None = None
    text: str | None = None
    confidence: float | None = None
    source_ref: str | None = None


class FieldPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field_id: str
    field_key: str
    field_label: str
    value_type: CanonicalFieldValueType
    value_text: str | None = None
    normalized_value: object | None = None
    confidence: float | None = None
    page_id: str | None = None
    bbox_id: str | None = None
    source: dict[str, object] | None = None


class TablePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    table_id: str
    page_id: str
    row_count: int
    column_count: int
    label: str | None = None
    bbox: dict[str, object] | None = None
    cells: list[dict[str, object]] | None = None
    confidence: float | None = None


class TraceErrorPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    category: str
    message: str
    stage_id: str | None = None
    occurred_at: datetime | None = None
    retryable: bool | None = None
    artifact_ids: list[str] = Field(default_factory=list)


class CanonicalTracePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: int
    trace_id: str
    execution_id: str
    organization_id: str
    project_id: str
    document_id: str
    pipeline: PipelineRefPayload
    status: PipelineExecutionStatus
    started_at: datetime
    finished_at: datetime
    stages: list[TraceStagePayload] = Field(default_factory=list)
    artifacts: list[ArtifactRefPayload] = Field(default_factory=list)
    fields: list[FieldPayload] = Field(default_factory=list)
    boxes: list[BoxPayload] = Field(default_factory=list)
    tables: list[TablePayload] = Field(default_factory=list)
    errors: list[TraceErrorPayload] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)


class TraceIngestionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trace_id: str
    run_id: str
    project_id: str
    document_id: str
    raw_artifact_id: str
    normalized_artifact_id: str
    idempotent_replay: bool


def build_trace_router(
    settings: Settings,
    *,
    service_factory: Callable[[], TraceIngestionService] | None = None,
) -> APIRouter:
    resolved_factory = service_factory or (lambda: _build_service(settings))
    router = APIRouter(prefix="/api/v1/projects/{project_id}", tags=["traces"])

    @router.post(
        "/traces",
        responses={
            200: {"model": TraceIngestionResponse},
            201: {"model": TraceIngestionResponse},
            404: {"model": ErrorEnvelope},
            409: {"model": ErrorEnvelope},
            422: {"model": ErrorEnvelope},
        },
    )
    def ingest_trace(
        project_id: str,
        payload: CanonicalTracePayload,
        response: Response,
        idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
    ) -> TraceIngestionResponse:
        return _ingest_trace(
            project_id=project_id,
            payload=payload,
            response=response,
            idempotency_key=idempotency_key,
            service_factory=resolved_factory,
        )

    @router.get("/trace-schema")
    def trace_schema(project_id: str) -> dict[str, object]:
        return _trace_schema(project_id)

    return router


def _ingest_trace(
    *,
    project_id: str,
    payload: CanonicalTracePayload,
    response: Response,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
    service_factory: Callable[[], TraceIngestionService],
) -> TraceIngestionResponse:
    if idempotency_key is None or not idempotency_key.strip():
        raise _http_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "VALIDATION_FAILED",
            "Idempotency-Key is required",
        )
    try:
        trace = _to_canonical_trace(payload, path_project_id=project_id)
        result = service_factory().ingest(
            TraceIngestionCommand(
                trace=trace,
                raw_payload=payload.model_dump(mode="json", exclude_none=True),
                idempotency_key=idempotency_key,
                received_at=datetime.now(tz=trace.started_at.tzinfo),
            )
        )
    except TraceConflictError as error:
        raise _http_error(status.HTTP_409_CONFLICT, error.code, str(error)) from error
    except TraceNotFoundError as error:
        raise _http_error(status.HTTP_404_NOT_FOUND, error.code, str(error)) from error
    except (TraceValidationError, DomainError, ValueError) as error:
        raise _http_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "VALIDATION_FAILED",
            str(error),
        ) from error
    except TraceIngestionError as error:
        raise _http_error(status.HTTP_500_INTERNAL_SERVER_ERROR, error.code, str(error)) from error

    response.status_code = status.HTTP_201_CREATED if result.created else status.HTTP_200_OK
    return TraceIngestionResponse(
        trace_id=result.trace_id.value,
        run_id=result.execution_id.value,
        project_id=trace.scope.project_id.value,
        document_id=trace.document_id.value,
        raw_artifact_id=result.raw_artifact_id.value,
        normalized_artifact_id=result.normalized_artifact_id.value,
        idempotent_replay=not result.created,
    )


def _trace_schema(project_id: str) -> dict[str, object]:
    ProjectId(project_id)
    return {
        "schema_version": CANONICAL_TRACE_SCHEMA_VERSION,
        "endpoint": f"/api/v1/projects/{project_id}/traces",
        "idempotency": {
            "header": "Idempotency-Key",
            "same_key_same_body": "returns existing run",
            "same_key_different_body": "409 IDEMPOTENCY_CONFLICT",
        },
        "required": [
            "trace_id",
            "execution_id",
            "organization_id",
            "project_id",
            "document_id",
            "pipeline",
            "status",
            "started_at",
            "finished_at",
        ],
        "stage_types": [item.value for item in CanonicalStageType],
        "stage_statuses": [item.value for item in CanonicalStageStatus],
        "run_statuses": [
            PipelineExecutionStatus.SUCCEEDED.value,
            PipelineExecutionStatus.FAILED.value,
            PipelineExecutionStatus.CANCELED.value,
        ],
        "artifact_reference_policy": "referenced artifacts must already exist in project scope",
    }


def _to_canonical_trace(payload: CanonicalTracePayload, *, path_project_id: str) -> CanonicalTrace:
    if payload.project_id != path_project_id:
        raise TraceValidationError("path projectId must match payload project_id")
    scope = ProjectScope(
        organization_id=OrganizationId(payload.organization_id),
        project_id=ProjectId(payload.project_id),
    )
    return CanonicalTrace(
        schema_version=payload.schema_version,
        trace_id=TraceId(payload.trace_id),
        execution_id=PipelineExecutionId(payload.execution_id),
        scope=scope,
        document_id=DocumentId(payload.document_id),
        pipeline=CanonicalPipelineRef(**payload.pipeline.model_dump()),
        status=payload.status,
        started_at=payload.started_at,
        finished_at=payload.finished_at,
        stages=tuple(_to_stage(stage) for stage in payload.stages),
        artifacts=tuple(_to_artifact_ref(artifact) for artifact in payload.artifacts),
        fields=tuple(_to_field(field) for field in payload.fields),
        boxes=tuple(_to_box(box) for box in payload.boxes),
        tables=tuple(_to_table(table) for table in payload.tables),
        errors=tuple(_to_error(error) for error in payload.errors),
        warnings=tuple(payload.warnings),
        metadata=payload.metadata,
    )


def _to_stage(payload: TraceStagePayload) -> CanonicalTraceStage:
    return CanonicalTraceStage(
        stage_id=PipelineStageId(payload.stage_id),
        stage_type=payload.type,
        order=payload.order,
        status=payload.status,
        started_at=payload.started_at,
        finished_at=payload.finished_at,
        input_artifact_ids=tuple(ArtifactId(item) for item in payload.input_artifact_ids),
        output_artifact_ids=tuple(ArtifactId(item) for item in payload.output_artifact_ids),
        parent_stage_ids=tuple(PipelineStageId(item) for item in payload.parent_stage_ids),
        provider=payload.provider,
        provider_version=payload.provider_version,
        metadata=payload.metadata,
    )


def _to_artifact_ref(payload: ArtifactRefPayload) -> CanonicalArtifactRef:
    return CanonicalArtifactRef(
        artifact_id=ArtifactId(payload.artifact_id),
        role=payload.role,
        stage_id=PipelineStageId(payload.stage_id) if payload.stage_id is not None else None,
    )


def _to_box(payload: BoxPayload) -> CanonicalBox:
    return CanonicalBox(
        box_id=payload.box_id,
        page_id=PageId(payload.page_id),
        kind=payload.kind,
        x=payload.x,
        y=payload.y,
        width=payload.width,
        height=payload.height,
        label=payload.label,
        text=payload.text,
        confidence=payload.confidence,
        source_ref=payload.source_ref,
    )


def _to_field(payload: FieldPayload) -> CanonicalField:
    return CanonicalField(
        field_id=payload.field_id,
        field_key=payload.field_key,
        field_label=payload.field_label,
        value_type=payload.value_type,
        value_text=payload.value_text,
        normalized_value=payload.normalized_value,
        confidence=payload.confidence,
        page_id=PageId(payload.page_id) if payload.page_id is not None else None,
        bbox_id=payload.bbox_id,
        source=payload.source,
    )


def _to_table(payload: TablePayload) -> CanonicalTable:
    return CanonicalTable(
        table_id=payload.table_id,
        page_id=PageId(payload.page_id),
        label=payload.label,
        row_count=payload.row_count,
        column_count=payload.column_count,
        bbox=payload.bbox,
        cells=payload.cells,
        confidence=payload.confidence,
    )


def _to_error(payload: TraceErrorPayload) -> CanonicalTraceError:
    return CanonicalTraceError(
        code=payload.code,
        category=payload.category,
        message=payload.message,
        stage_id=PipelineStageId(payload.stage_id) if payload.stage_id is not None else None,
        occurred_at=payload.occurred_at,
        retryable=payload.retryable,
        artifact_ids=tuple(ArtifactId(item) for item in payload.artifact_ids),
    )


def _build_service(settings: Settings) -> TraceIngestionService:
    engine = create_configured_engine(settings)
    connection = engine.connect()
    transaction = connection.begin()
    try:
        storage = S3ArtifactStorage.from_settings(settings)
        storage.ensure_bucket(allow_create=settings.s3_auto_create_bucket)
        service = TraceIngestionService(
            store=SqlTraceIngestionStore(connection),
            artifact_service=ArtifactCatalogService(
                storage=storage,
                key_policy=DeterministicArtifactKeyPolicy(
                    bucket=settings.s3_bucket,
                    prefix=settings.s3_key_prefix,
                ),
                catalog=SqlArtifactCatalog(connection),
                authorizer=AllowAllArtifactAccess(),
                signed_url_ttl=timedelta(seconds=settings.s3_presigned_url_ttl_seconds),
                max_content_length=settings.artifact_max_bytes,
            ),
        )
    except Exception:
        transaction.rollback()
        connection.close()
        engine.dispose()
        raise

    return _TransactionalTraceIngestionService(
        service=service,
        transaction=transaction,
        connection=connection,
        dispose_engine=engine.dispose,
    )


class _TransactionalTraceIngestionService(TraceIngestionService):
    def __init__(
        self,
        *,
        service: TraceIngestionService,
        transaction: Any,
        connection: Any,
        dispose_engine: Callable[[], None],
    ) -> None:
        self._service = service
        self._transaction = transaction
        self._connection = connection
        self._dispose_engine = dispose_engine

    def ingest(self, command: TraceIngestionCommand) -> PersistedTrace:
        try:
            result = self._service.ingest(command)
            self._transaction.commit()
            return result
        except Exception:
            self._transaction.rollback()
            raise
        finally:
            self._connection.close()
            self._dispose_engine()


def _http_error(status_code: int, code: str, message: str) -> HTTPException:
    return HTTPException(
        status_code=status_code,
        detail={"error": {"code": code, "message": message}},
    )
