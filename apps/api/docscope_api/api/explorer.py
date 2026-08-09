"""P07 trace and artifact explorer API."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, is_dataclass
from datetime import datetime, timedelta
from typing import Any, cast

from fastapi import APIRouter, HTTPException, Query, status
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict

from docscope_api.application.artifacts import AllowAllArtifactAccess, ArtifactCatalogService
from docscope_api.application.explorer import (
    ArtifactAccessView,
    ArtifactDetailView,
    StageView,
    TraceDetailView,
    TraceExplorerAccessDeniedError,
    TraceExplorerError,
    TraceExplorerNotFoundError,
    TraceExplorerService,
    TraceExplorerStorageError,
    TraceExplorerValidationError,
    TraceListFilters,
    TraceListPage,
    TraceListRequest,
    decode_cursor,
)
from docscope_api.config import Settings
from docscope_api.infrastructure.database.artifact_catalog import SqlArtifactCatalog
from docscope_api.infrastructure.database.audit import SqlAuditRecorder
from docscope_api.infrastructure.database.engine import create_configured_engine
from docscope_api.infrastructure.database.explorer import SqlTraceExplorerStore
from docscope_api.infrastructure.storage.keys import DeterministicArtifactKeyPolicy
from docscope_api.infrastructure.storage.s3 import S3ArtifactStorage
from docscope_domain import ArtifactId, PipelineExecutionId, ProjectId


class ErrorEnvelope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    error: dict[str, str]


def build_explorer_router(
    settings: Settings,
    *,
    service_factory: Callable[[], TraceExplorerService] | None = None,
) -> APIRouter:
    resolved_factory = service_factory or (lambda: _build_service(settings))
    router = APIRouter(prefix="/api/v1/projects/{project_id}", tags=["trace-explorer"])

    @router.get(
        "/traces",
        responses={400: {"model": ErrorEnvelope}, 404: {"model": ErrorEnvelope}},
    )
    def list_traces(
        project_id: str,
        limit: int = Query(default=25, ge=1, le=100),
        cursor: str | None = None,
        status_filter: str | None = Query(default=None, alias="status"),
        document_id: str | None = None,
        pipeline_version_id: str | None = None,
        provider: str | None = None,
        execution_id: str | None = None,
        started_from: datetime | None = None,
        started_to: datetime | None = None,
    ) -> dict[str, object]:
        return _handle(
            lambda: resolved_factory().list_traces(
                TraceListRequest(
                    project_id=ProjectId(project_id),
                    filters=TraceListFilters(
                        status=status_filter,
                        document_id=document_id,
                        pipeline_version_id=pipeline_version_id,
                        provider=provider,
                        execution_id=execution_id,
                        started_from=started_from,
                        started_to=started_to,
                    ),
                    limit=limit,
                    cursor=decode_cursor(cursor),
                )
            )
        )

    @router.get(
        "/runs/{run_id}",
        responses={404: {"model": ErrorEnvelope}, 503: {"model": ErrorEnvelope}},
    )
    def trace_detail(project_id: str, run_id: str) -> dict[str, object]:
        return _handle(
            lambda: resolved_factory().trace_detail(
                ProjectId(project_id),
                PipelineExecutionId(run_id),
            )
        )

    @router.get(
        "/runs/{run_id}/stages",
        responses={404: {"model": ErrorEnvelope}, 503: {"model": ErrorEnvelope}},
    )
    def stage_list(project_id: str, run_id: str) -> dict[str, object]:
        return _handle_items(
            lambda: (
                resolved_factory()
                .trace_detail(ProjectId(project_id), PipelineExecutionId(run_id))
                .stages
            )
        )

    @router.get(
        "/runs/{run_id}/stages/{stage_id}",
        responses={404: {"model": ErrorEnvelope}, 503: {"model": ErrorEnvelope}},
    )
    def stage_detail(project_id: str, run_id: str, stage_id: str) -> dict[str, object]:
        return _handle(
            lambda: resolved_factory().stage_detail(
                ProjectId(project_id),
                PipelineExecutionId(run_id),
                stage_id,
            )
        )

    @router.get(
        "/runs/{run_id}/fields",
        responses={404: {"model": ErrorEnvelope}, 503: {"model": ErrorEnvelope}},
    )
    def field_list(project_id: str, run_id: str) -> dict[str, object]:
        return _handle_items(
            lambda: (
                resolved_factory()
                .trace_detail(ProjectId(project_id), PipelineExecutionId(run_id))
                .fields
            )
        )

    @router.get(
        "/runs/{run_id}/boxes",
        responses={404: {"model": ErrorEnvelope}, 503: {"model": ErrorEnvelope}},
    )
    def box_list(project_id: str, run_id: str) -> dict[str, object]:
        return _handle_items(
            lambda: (
                resolved_factory()
                .trace_detail(ProjectId(project_id), PipelineExecutionId(run_id))
                .boxes
            )
        )

    @router.get(
        "/runs/{run_id}/tables",
        responses={404: {"model": ErrorEnvelope}, 503: {"model": ErrorEnvelope}},
    )
    def table_list(project_id: str, run_id: str) -> dict[str, object]:
        return _handle_items(
            lambda: (
                resolved_factory()
                .trace_detail(ProjectId(project_id), PipelineExecutionId(run_id))
                .tables
            )
        )

    @router.get(
        "/runs/{run_id}/artifacts",
        responses={404: {"model": ErrorEnvelope}, 503: {"model": ErrorEnvelope}},
    )
    def artifact_list(project_id: str, run_id: str) -> dict[str, object]:
        return _handle_items(
            lambda: (
                resolved_factory()
                .trace_detail(ProjectId(project_id), PipelineExecutionId(run_id))
                .artifacts
            )
        )

    @router.get(
        "/runs/{run_id}/lineage",
        responses={404: {"model": ErrorEnvelope}, 503: {"model": ErrorEnvelope}},
    )
    def run_lineage(project_id: str, run_id: str) -> dict[str, object]:
        return _handle(
            lambda: (
                resolved_factory()
                .trace_detail(ProjectId(project_id), PipelineExecutionId(run_id))
                .lineage
            )
        )

    @router.get(
        "/artifacts/{artifact_id}",
        responses={404: {"model": ErrorEnvelope}},
    )
    def artifact_detail(project_id: str, artifact_id: str) -> dict[str, object]:
        return _handle(
            lambda: resolved_factory().artifact_detail(
                ProjectId(project_id),
                ArtifactId(artifact_id),
            )
        )

    @router.get(
        "/artifacts/{artifact_id}/lineage",
        responses={404: {"model": ErrorEnvelope}},
    )
    def artifact_lineage(project_id: str, artifact_id: str) -> dict[str, object]:
        return _handle(
            lambda: (
                resolved_factory()
                .artifact_detail(ProjectId(project_id), ArtifactId(artifact_id))
                .lineage
            )
        )

    @router.get(
        "/artifacts/{artifact_id}/download-url",
        responses={
            403: {"model": ErrorEnvelope},
            404: {"model": ErrorEnvelope},
            503: {"model": ErrorEnvelope},
        },
    )
    def artifact_download_url(project_id: str, artifact_id: str) -> dict[str, object]:
        return _handle(
            lambda: resolved_factory().artifact_access(
                ProjectId(project_id),
                ArtifactId(artifact_id),
            )
        )

    return router


def _handle(read: Callable[[], object]) -> dict[str, object]:
    return _to_response(_read_or_raise(read))


def _handle_items(read: Callable[[], object]) -> dict[str, object]:
    return {"items": jsonable_encoder(_read_or_raise(read))}


def _read_or_raise(read: Callable[[], object]) -> object:
    try:
        return read()
    except TraceExplorerValidationError as error:
        raise _http_error(status.HTTP_400_BAD_REQUEST, error.code, str(error)) from error
    except TraceExplorerAccessDeniedError as error:
        raise _http_error(status.HTTP_403_FORBIDDEN, error.code, str(error)) from error
    except TraceExplorerNotFoundError as error:
        raise _http_error(status.HTTP_404_NOT_FOUND, error.code, str(error)) from error
    except TraceExplorerStorageError as error:
        raise _http_error(status.HTTP_503_SERVICE_UNAVAILABLE, error.code, str(error)) from error
    except TraceExplorerError as error:
        raise _http_error(status.HTTP_500_INTERNAL_SERVER_ERROR, error.code, str(error)) from error


def _to_response(value: object) -> dict[str, object]:
    if isinstance(value, TraceListPage):
        return {
            "items": jsonable_encoder(value.items),
            "nextCursor": value.next_cursor,
            "hasMore": value.has_more,
        }
    data: object = asdict(cast(Any, value)) if is_dataclass(value) else value
    encoded = jsonable_encoder(data)
    if not isinstance(encoded, dict):
        return {"value": encoded}
    return encoded


def _http_error(status_code: int, code: str, message: str) -> HTTPException:
    return HTTPException(
        status_code=status_code,
        detail={"error": {"code": code, "message": message}},
    )


def _build_service(settings: Settings) -> TraceExplorerService:
    engine = create_configured_engine(settings)
    connection = engine.connect()
    transaction = connection.begin()
    try:
        storage = S3ArtifactStorage.from_settings(settings)
        service = TraceExplorerService(
            store=SqlTraceExplorerStore(connection),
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
            audit_recorder=SqlAuditRecorder(connection),
        )
    except Exception:
        transaction.rollback()
        connection.close()
        engine.dispose()
        raise
    return _ClosingTraceExplorerService(
        service=service,
        transaction=transaction,
        connection_close=connection.close,
        dispose_engine=engine.dispose,
    )


class _ClosingTraceExplorerService(TraceExplorerService):
    def __init__(
        self,
        *,
        service: TraceExplorerService,
        transaction: Any,
        connection_close: Callable[[], None],
        dispose_engine: Callable[[], None],
    ) -> None:
        self._service = service
        self._transaction = transaction
        self._connection_close = connection_close
        self._dispose_engine = dispose_engine

    def list_traces(self, request: TraceListRequest) -> TraceListPage:
        return self._close_after(lambda: self._service.list_traces(request))

    def trace_detail(self, project_id: ProjectId, run_id: PipelineExecutionId) -> TraceDetailView:
        return self._close_after(lambda: self._service.trace_detail(project_id, run_id))

    def stage_detail(
        self,
        project_id: ProjectId,
        run_id: PipelineExecutionId,
        stage_id: str,
    ) -> StageView:
        return self._close_after(lambda: self._service.stage_detail(project_id, run_id, stage_id))

    def artifact_detail(self, project_id: ProjectId, artifact_id: ArtifactId) -> ArtifactDetailView:
        return self._close_after(lambda: self._service.artifact_detail(project_id, artifact_id))

    def artifact_access(self, project_id: ProjectId, artifact_id: ArtifactId) -> ArtifactAccessView:
        return self._close_after(
            lambda: self._service.artifact_access(project_id, artifact_id),
            commit=True,
        )

    def _close_after[ResultT](
        self, read: Callable[[], ResultT], *, commit: bool = False
    ) -> ResultT:
        try:
            result = read()
            if commit:
                self._transaction.commit()
            else:
                self._transaction.rollback()
            return result
        except Exception:
            self._transaction.rollback()
            raise
        finally:
            self._connection_close()
            self._dispose_engine()
