"""P10 experiments and comparison API."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, is_dataclass
from datetime import datetime
from typing import Any, cast

from fastapi import APIRouter, HTTPException, Query, Response, status
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Field

from docscope_api.application.experiments import (
    EvaluationRunCreateCommand,
    EvaluationRunView,
    ExperimentComparisonCommand,
    ExperimentConflictError,
    ExperimentCreateCommand,
    ExperimentError,
    ExperimentImmutableError,
    ExperimentNotFoundError,
    ExperimentService,
    ExperimentValidationError,
    ExperimentView,
    RunComparisonView,
)
from docscope_api.config import Settings
from docscope_api.infrastructure.database.engine import create_configured_engine
from docscope_api.infrastructure.database.experiments import SqlExperimentStore
from docscope_domain import ProjectId, UserId


class ErrorEnvelope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    error: dict[str, str]


class ExperimentCreatePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    hypothesis: str | None = None
    baseline_pipeline_version_id: str = Field(min_length=1)
    candidate_pipeline_version_ids: list[str] = Field(min_length=1)
    dataset_version_id: str = Field(min_length=1)
    ground_truth_set_id: str = Field(min_length=1)
    created_by_user_id: str = Field(min_length=1)


class EvaluationRunCreatePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_key: str = Field(min_length=1)
    name: str = Field(min_length=1)
    pipeline_version_ids: list[str] = Field(min_length=1)
    metric_definition_ids: list[str] = Field(min_length=1)
    metric_config: dict[str, object] = Field(default_factory=dict)
    created_by_user_id: str = Field(min_length=1)


class ComparisonPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    baseline_evaluation_run_id: str = Field(min_length=1)
    candidate_evaluation_run_id: str = Field(min_length=1)


def build_experiment_router(
    settings: Settings,
    *,
    service_factory: Callable[[], ExperimentService] | None = None,
) -> APIRouter:
    resolved_factory = service_factory or (lambda: _build_service(settings))
    router = APIRouter(prefix="/api/v1", tags=["experiments"])

    @router.get(
        "/projects/{project_id}/experiments",
        responses={404: {"model": ErrorEnvelope}},
    )
    def list_experiments(project_id: str) -> dict[str, object]:
        return _handle_items(lambda: resolved_factory().list_experiments(ProjectId(project_id)))

    @router.post(
        "/projects/{project_id}/experiments",
        status_code=status.HTTP_201_CREATED,
        responses={
            404: {"model": ErrorEnvelope},
            409: {"model": ErrorEnvelope},
            422: {"model": ErrorEnvelope},
        },
    )
    def create_experiment(
        project_id: str,
        payload: ExperimentCreatePayload,
        response: Response,
    ) -> dict[str, object]:
        created = _read_or_raise(
            lambda: resolved_factory().create_experiment(
                ExperimentCreateCommand(
                    project_id=ProjectId(project_id),
                    name=payload.name,
                    hypothesis=payload.hypothesis,
                    baseline_pipeline_version_id=payload.baseline_pipeline_version_id,
                    candidate_pipeline_version_ids=tuple(payload.candidate_pipeline_version_ids),
                    dataset_version_id=payload.dataset_version_id,
                    ground_truth_set_id=payload.ground_truth_set_id,
                    created_by_user_id=UserId(payload.created_by_user_id),
                )
            )
        )
        response.status_code = status.HTTP_201_CREATED
        return _to_response(created)

    @router.get(
        "/experiments/{experiment_id}",
        responses={404: {"model": ErrorEnvelope}},
    )
    def get_experiment(experiment_id: str) -> dict[str, object]:
        return _handle(lambda: resolved_factory().experiment(experiment_id))

    @router.get(
        "/experiments/{experiment_id}/runs",
        responses={404: {"model": ErrorEnvelope}},
    )
    def list_experiment_runs(
        experiment_id: str, project_id: str = Query(min_length=1)
    ) -> dict[str, object]:
        return _handle_items(
            lambda: resolved_factory().list_evaluation_runs(
                ProjectId(project_id),
                experiment_id=experiment_id,
            )
        )

    @router.post(
        "/experiments/{experiment_id}/runs",
        status_code=status.HTTP_201_CREATED,
        responses={
            404: {"model": ErrorEnvelope},
            409: {"model": ErrorEnvelope},
            422: {"model": ErrorEnvelope},
        },
    )
    def create_evaluation_run(
        experiment_id: str,
        payload: EvaluationRunCreatePayload,
        response: Response,
        project_id: str = Query(min_length=1),
    ) -> dict[str, object]:
        created = _read_or_raise(
            lambda: resolved_factory().create_evaluation_run(
                EvaluationRunCreateCommand(
                    project_id=ProjectId(project_id),
                    experiment_id=experiment_id,
                    run_key=payload.run_key,
                    name=payload.name,
                    pipeline_version_ids=tuple(payload.pipeline_version_ids),
                    metric_definition_ids=tuple(payload.metric_definition_ids),
                    metric_config=payload.metric_config,
                    created_by_user_id=UserId(payload.created_by_user_id),
                )
            )
        )
        response.status_code = status.HTTP_201_CREATED
        return _to_response(created)

    @router.get(
        "/projects/{project_id}/evaluations",
        responses={404: {"model": ErrorEnvelope}},
    )
    def list_evaluation_runs(
        project_id: str,
        experiment_id: str | None = None,
    ) -> dict[str, object]:
        return _handle_items(
            lambda: resolved_factory().list_evaluation_runs(
                ProjectId(project_id),
                experiment_id=experiment_id,
            )
        )

    @router.get(
        "/evaluations/{evaluation_run_id}",
        responses={404: {"model": ErrorEnvelope}},
    )
    def get_evaluation_run(evaluation_run_id: str) -> dict[str, object]:
        return _handle(lambda: resolved_factory().evaluation_run(evaluation_run_id))

    @router.post(
        "/projects/{project_id}/experiment-comparisons",
        responses={404: {"model": ErrorEnvelope}, 422: {"model": ErrorEnvelope}},
    )
    def compare_evaluation_runs(project_id: str, payload: ComparisonPayload) -> dict[str, object]:
        return _handle(
            lambda: resolved_factory().compare_evaluation_runs(
                ExperimentComparisonCommand(
                    project_id=ProjectId(project_id),
                    baseline_evaluation_run_id=payload.baseline_evaluation_run_id,
                    candidate_evaluation_run_id=payload.candidate_evaluation_run_id,
                )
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
    except ExperimentValidationError as error:
        raise _http_error(status.HTTP_422_UNPROCESSABLE_ENTITY, error.code, str(error)) from error
    except ExperimentNotFoundError as error:
        raise _http_error(status.HTTP_404_NOT_FOUND, error.code, str(error)) from error
    except (ExperimentConflictError, ExperimentImmutableError) as error:
        raise _http_error(status.HTTP_409_CONFLICT, error.code, str(error)) from error
    except ValueError as error:
        raise _http_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "VALIDATION_FAILED",
            str(error),
        ) from error
    except ExperimentError as error:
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


def _build_service(settings: Settings) -> ExperimentService:
    engine = create_configured_engine(settings)
    connection = engine.connect()
    transaction = connection.begin()
    service = ExperimentService(store=SqlExperimentStore(connection))
    return _TransactionalExperimentService(
        service=service,
        transaction=transaction,
        connection_close=connection.close,
        dispose_engine=engine.dispose,
    )


class _TransactionalExperimentService(ExperimentService):
    def __init__(
        self,
        *,
        service: ExperimentService,
        transaction: Any,
        connection_close: Callable[[], None],
        dispose_engine: Callable[[], None],
    ) -> None:
        self._service = service
        self._transaction = transaction
        self._connection_close = connection_close
        self._dispose_engine = dispose_engine

    def create_experiment(
        self,
        command: ExperimentCreateCommand,
        *,
        now: datetime | None = None,
    ) -> ExperimentView:
        return self._commit_after(lambda: self._service.create_experiment(command, now=now))

    def list_experiments(self, project_id: ProjectId) -> tuple[ExperimentView, ...]:
        return self._close_after(lambda: self._service.list_experiments(project_id))

    def experiment(self, experiment_id: str) -> ExperimentView:
        return self._close_after(lambda: self._service.experiment(experiment_id))

    def create_evaluation_run(
        self,
        command: EvaluationRunCreateCommand,
        *,
        now: datetime | None = None,
    ) -> EvaluationRunView:
        return self._commit_after(lambda: self._service.create_evaluation_run(command, now=now))

    def list_evaluation_runs(
        self, project_id: ProjectId, *, experiment_id: str | None = None
    ) -> tuple[EvaluationRunView, ...]:
        return self._close_after(
            lambda: self._service.list_evaluation_runs(project_id, experiment_id=experiment_id)
        )

    def evaluation_run(self, evaluation_run_id: str) -> EvaluationRunView:
        return self._close_after(lambda: self._service.evaluation_run(evaluation_run_id))

    def compare_evaluation_runs(
        self,
        command: ExperimentComparisonCommand,
        *,
        compared_at: datetime | None = None,
    ) -> RunComparisonView:
        return self._close_after(
            lambda: self._service.compare_evaluation_runs(command, compared_at=compared_at)
        )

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
