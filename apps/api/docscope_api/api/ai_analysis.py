"""P12 AI failure analysis API."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, is_dataclass
from datetime import datetime
from typing import Annotated, Any, cast

from fastapi import APIRouter, Header, HTTPException, Query, Response, status
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Field

from docscope_api.application.ai_analysis import (
    AiAnalysisConflictError,
    AiAnalysisCreateCommand,
    AiAnalysisError,
    AiAnalysisNotFoundError,
    AiAnalysisValidationError,
    AiAnalysisView,
    AiFailureAnalysisService,
    AnalysisType,
)
from docscope_api.config import Settings
from docscope_api.infrastructure.database.ai_analysis import SqlAiAnalysisStore
from docscope_api.infrastructure.database.engine import create_configured_engine
from docscope_domain import ProjectId, UserId


class ErrorEnvelope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    error: dict[str, str]


class AiAnalysisCreatePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    analysis_type: AnalysisType = AnalysisType.TRACE_FAILURE
    validation_result_id: str | None = Field(default=None, min_length=1)
    created_by_user_id: str = Field(min_length=1)
    user_request: str | None = Field(default=None, min_length=1)


def build_ai_analysis_router(
    settings: Settings,
    *,
    service_factory: Callable[[], AiFailureAnalysisService] | None = None,
) -> APIRouter:
    resolved_factory = service_factory or (lambda: _build_service(settings))
    router = APIRouter(prefix="/api/v1", tags=["ai-analysis"])

    @router.post(
        "/runs/{run_id}/ai-analyses",
        status_code=status.HTTP_201_CREATED,
        responses={
            400: {"model": ErrorEnvelope},
            404: {"model": ErrorEnvelope},
            409: {"model": ErrorEnvelope},
            422: {"model": ErrorEnvelope},
        },
    )
    def create_analysis(
        run_id: str,
        payload: AiAnalysisCreatePayload,
        response: Response,
        project_id: str = Query(min_length=1),
        idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
    ) -> dict[str, object]:
        if idempotency_key is None or not idempotency_key.strip():
            raise _http_error(
                status.HTTP_400_BAD_REQUEST,
                "IDEMPOTENCY_KEY_REQUIRED",
                "Idempotency-Key is required",
            )
        created = _read_or_raise(
            lambda: resolved_factory().create_analysis(
                AiAnalysisCreateCommand(
                    project_id=ProjectId(project_id),
                    run_id=run_id,
                    analysis_type=payload.analysis_type,
                    validation_result_id=payload.validation_result_id,
                    created_by_user_id=UserId(payload.created_by_user_id),
                    user_request=payload.user_request,
                    idempotency_key=idempotency_key,
                )
            )
        )
        response.status_code = status.HTTP_201_CREATED
        return _to_response(created)

    @router.get(
        "/runs/{run_id}/ai-analyses",
        responses={404: {"model": ErrorEnvelope}, 422: {"model": ErrorEnvelope}},
    )
    def list_analyses(run_id: str, project_id: str = Query(min_length=1)) -> dict[str, object]:
        return _handle_items(
            lambda: resolved_factory().list_analyses(ProjectId(project_id), run_id)
        )

    @router.get(
        "/ai-analyses/{analysis_id}",
        responses={404: {"model": ErrorEnvelope}, 422: {"model": ErrorEnvelope}},
    )
    def analysis_detail(
        analysis_id: str,
        project_id: str = Query(min_length=1),
    ) -> dict[str, object]:
        return _handle(
            lambda: resolved_factory().analysis_detail(ProjectId(project_id), analysis_id)
        )

    return router


def _handle(read: Callable[[], object]) -> dict[str, object]:
    return _to_response(_read_or_raise(read))


def _handle_items(read: Callable[[], object]) -> dict[str, object]:
    return {"items": jsonable_encoder(_read_or_raise(read))}


def _read_or_raise(read: Callable[[], object]) -> object:
    try:
        return read()
    except AiAnalysisValidationError as error:
        raise _http_error(status.HTTP_422_UNPROCESSABLE_ENTITY, error.code, str(error)) from error
    except AiAnalysisNotFoundError as error:
        raise _http_error(status.HTTP_404_NOT_FOUND, error.code, str(error)) from error
    except AiAnalysisConflictError as error:
        raise _http_error(status.HTTP_409_CONFLICT, error.code, str(error)) from error
    except ValueError as error:
        raise _http_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "VALIDATION_FAILED",
            str(error),
        ) from error
    except AiAnalysisError as error:
        raise _http_error(status.HTTP_500_INTERNAL_SERVER_ERROR, error.code, str(error)) from error


def _to_response(value: object) -> dict[str, object]:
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


def _build_service(settings: Settings) -> AiFailureAnalysisService:
    engine = create_configured_engine(settings)
    connection = engine.connect()
    transaction = connection.begin()
    service = AiFailureAnalysisService(store=SqlAiAnalysisStore(connection))
    return _TransactionalAiAnalysisService(
        service=service,
        transaction=transaction,
        connection_close=connection.close,
        dispose_engine=engine.dispose,
    )


class _TransactionalAiAnalysisService(AiFailureAnalysisService):
    def __init__(
        self,
        *,
        service: AiFailureAnalysisService,
        transaction: Any,
        connection_close: Callable[[], None],
        dispose_engine: Callable[[], None],
    ) -> None:
        self._service = service
        self._transaction = transaction
        self._connection_close = connection_close
        self._dispose_engine = dispose_engine

    def create_analysis(
        self,
        command: AiAnalysisCreateCommand,
        *,
        created_at: datetime | None = None,
    ) -> AiAnalysisView:
        return self._commit_after(
            lambda: self._service.create_analysis(command, created_at=created_at)
        )

    def list_analyses(self, project_id: ProjectId, run_id: str) -> tuple[AiAnalysisView, ...]:
        return self._close_after(lambda: self._service.list_analyses(project_id, run_id))

    def analysis_detail(self, project_id: ProjectId, analysis_id: str) -> AiAnalysisView:
        return self._close_after(lambda: self._service.analysis_detail(project_id, analysis_id))

    def _commit_after[ResultT](self, read: Callable[[], ResultT]) -> ResultT:
        try:
            result = read()
            self._transaction.commit()
            return result
        except Exception:
            self._transaction.rollback()
            raise
        finally:
            self._connection_close()
            self._dispose_engine()

    def _close_after[ResultT](self, read: Callable[[], ResultT]) -> ResultT:
        try:
            return read()
        finally:
            self._transaction.rollback()
            self._connection_close()
            self._dispose_engine()
