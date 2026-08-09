"""P08 deterministic evaluation API."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, is_dataclass
from datetime import datetime
from typing import Any, cast

from fastapi import APIRouter, HTTPException, Response, status
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Field

from docscope_api.application.evaluation import (
    EvaluationError,
    EvaluationNotFoundError,
    EvaluationValidationError,
    MetricDefinitionView,
    ValidationExecutionService,
    ValidationExecutionSummary,
    ValidationResultView,
    ValidatorCreateCommand,
    ValidatorDefinition,
)
from docscope_api.config import Settings
from docscope_api.infrastructure.database.engine import create_configured_engine
from docscope_api.infrastructure.database.evaluation import SqlEvaluationStore
from docscope_domain import PipelineExecutionId, ProjectId


class ErrorEnvelope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    error: dict[str, str]


class ValidatorCreatePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    type: str = Field(min_length=1)
    scope: str = Field(min_length=1)
    severity: str = Field(min_length=1)
    config: dict[str, object] = Field(default_factory=dict)


def build_evaluation_router(
    settings: Settings,
    *,
    service_factory: Callable[[], ValidationExecutionService] | None = None,
) -> APIRouter:
    resolved_factory = service_factory or (lambda: _build_service(settings))
    router = APIRouter(prefix="/api/v1/projects/{project_id}", tags=["evaluation"])

    @router.get(
        "/validators",
        responses={404: {"model": ErrorEnvelope}, 422: {"model": ErrorEnvelope}},
    )
    def list_validators(project_id: str) -> dict[str, object]:
        return _handle_items(lambda: resolved_factory().list_validators(ProjectId(project_id)))

    @router.post(
        "/validators",
        status_code=status.HTTP_201_CREATED,
        responses={404: {"model": ErrorEnvelope}, 422: {"model": ErrorEnvelope}},
    )
    def create_validator(
        project_id: str,
        payload: ValidatorCreatePayload,
        response: Response,
    ) -> dict[str, object]:
        created = _read_or_raise(
            lambda: resolved_factory().create_validator(
                ValidatorCreateCommand(
                    project_id=ProjectId(project_id),
                    name=payload.name,
                    validator_type=payload.type,
                    validator_scope=payload.scope,
                    severity=payload.severity,
                    config=payload.config,
                )
            )
        )
        response.status_code = status.HTTP_201_CREATED
        return _to_response(created)

    @router.get(
        "/metric-definitions",
        responses={404: {"model": ErrorEnvelope}},
    )
    def metric_definitions(project_id: str) -> dict[str, object]:
        return _handle_items(
            lambda: resolved_factory().list_metric_definitions(ProjectId(project_id))
        )

    @router.post(
        "/runs/{run_id}/validation-runs",
        responses={404: {"model": ErrorEnvelope}, 422: {"model": ErrorEnvelope}},
    )
    def run_validation(project_id: str, run_id: str) -> dict[str, object]:
        return _handle(
            lambda: resolved_factory().run_validators(
                ProjectId(project_id),
                PipelineExecutionId(run_id),
            )
        )

    @router.get(
        "/runs/{run_id}/validation-results",
        responses={404: {"model": ErrorEnvelope}, 422: {"model": ErrorEnvelope}},
    )
    def validation_results(project_id: str, run_id: str) -> dict[str, object]:
        return _handle_items(
            lambda: resolved_factory().list_validation_results(
                ProjectId(project_id),
                PipelineExecutionId(run_id),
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
    except EvaluationValidationError as error:
        raise _http_error(status.HTTP_422_UNPROCESSABLE_ENTITY, error.code, str(error)) from error
    except EvaluationNotFoundError as error:
        raise _http_error(status.HTTP_404_NOT_FOUND, error.code, str(error)) from error
    except ValueError as error:
        raise _http_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "VALIDATION_FAILED",
            str(error),
        ) from error
    except EvaluationError as error:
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


def _build_service(settings: Settings) -> ValidationExecutionService:
    engine = create_configured_engine(settings)
    connection = engine.connect()
    transaction = connection.begin()
    service = ValidationExecutionService(store=SqlEvaluationStore(connection))
    return _TransactionalEvaluationService(
        service=service,
        transaction=transaction,
        connection_close=connection.close,
        dispose_engine=engine.dispose,
    )


class _TransactionalEvaluationService(ValidationExecutionService):
    def __init__(
        self,
        *,
        service: ValidationExecutionService,
        transaction: Any,
        connection_close: Callable[[], None],
        dispose_engine: Callable[[], None],
    ) -> None:
        self._service = service
        self._transaction = transaction
        self._connection_close = connection_close
        self._dispose_engine = dispose_engine

    def create_validator(
        self,
        command: ValidatorCreateCommand,
        *,
        created_at: datetime | None = None,
    ) -> ValidatorDefinition:
        return self._commit_after(
            lambda: self._service.create_validator(command, created_at=created_at)
        )

    def list_validators(self, project_id: ProjectId) -> tuple[ValidatorDefinition, ...]:
        return self._close_after(lambda: self._service.list_validators(project_id))

    def list_metric_definitions(self, project_id: ProjectId) -> tuple[MetricDefinitionView, ...]:
        return self._commit_after(lambda: self._service.list_metric_definitions(project_id))

    def run_validators(
        self,
        project_id: ProjectId,
        run_id: PipelineExecutionId,
        *,
        executed_at: datetime | None = None,
    ) -> ValidationExecutionSummary:
        return self._commit_after(
            lambda: self._service.run_validators(project_id, run_id, executed_at=executed_at)
        )

    def list_validation_results(
        self, project_id: ProjectId, run_id: PipelineExecutionId
    ) -> tuple[ValidationResultView, ...]:
        return self._close_after(lambda: self._service.list_validation_results(project_id, run_id))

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
