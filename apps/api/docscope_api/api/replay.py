"""P11 replay, regression, and leaderboard API."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, is_dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, cast

from fastapi import APIRouter, HTTPException, Query, Response, status
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Field

from docscope_api.application.experiments import ExperimentService
from docscope_api.application.replay import (
    LeaderboardEntryView,
    RegressionComparisonCommand,
    RegressionComparisonView,
    RegressionPolicy,
    RegressionPolicyRule,
    ReplayConflictError,
    ReplayCreateCommand,
    ReplayEligibilityView,
    ReplayError,
    ReplayExecutionView,
    ReplayItemResult,
    ReplayMetricDraft,
    ReplayMode,
    ReplayNotFoundError,
    ReplayService,
    ReplayValidationError,
)
from docscope_api.config import Settings
from docscope_api.infrastructure.database.engine import create_configured_engine
from docscope_api.infrastructure.database.experiments import SqlExperimentStore
from docscope_api.infrastructure.database.replay import SqlReplayStore
from docscope_domain import ProjectId, UserId


class ErrorEnvelope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    error: dict[str, str]


class ReplayCreatePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    replay_key: str = Field(min_length=1)
    created_by_user_id: str = Field(min_length=1)


class RegressionPolicyRulePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    metric_name: str = Field(min_length=1)
    metric_definition_id: str | None = None
    direction: str | None = None
    absolute_tolerance: Decimal = Decimal("0")
    relative_tolerance_percent: Decimal | None = None
    severity: str = Field(default="high", min_length=1)


class RegressionPolicyPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version_key: str = Field(min_length=1)
    rules: list[RegressionPolicyRulePayload] = Field(min_length=1)


class RegressionComparisonPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    baseline_evaluation_run_id: str = Field(min_length=1)
    candidate_evaluation_run_id: str = Field(min_length=1)
    policy: RegressionPolicyPayload


def build_replay_router(
    settings: Settings,
    *,
    service_factory: Callable[[], ReplayService] | None = None,
) -> APIRouter:
    resolved_factory = service_factory or (lambda: _build_service(settings))
    router = APIRouter(prefix="/api/v1", tags=["replay"])

    @router.get(
        "/evaluations/{evaluation_run_id}/replay-eligibility",
        responses={404: {"model": ErrorEnvelope}, 422: {"model": ErrorEnvelope}},
    )
    def replay_eligibility(
        evaluation_run_id: str,
        project_id: str = Query(min_length=1),
    ) -> dict[str, object]:
        return _handle(
            lambda: resolved_factory().check_replay_eligibility(
                ProjectId(project_id),
                evaluation_run_id,
                mode=ReplayMode.EXACT,
            )
        )

    @router.post(
        "/evaluations/{evaluation_run_id}/replay",
        status_code=status.HTTP_201_CREATED,
        responses={
            404: {"model": ErrorEnvelope},
            409: {"model": ErrorEnvelope},
            422: {"model": ErrorEnvelope},
        },
    )
    def create_replay(
        evaluation_run_id: str,
        payload: ReplayCreatePayload,
        response: Response,
        project_id: str = Query(min_length=1),
    ) -> dict[str, object]:
        replay = _read_or_raise(
            lambda: resolved_factory().create_replay(
                ReplayCreateCommand(
                    project_id=ProjectId(project_id),
                    source_evaluation_run_id=evaluation_run_id,
                    replay_key=payload.replay_key,
                    created_by_user_id=UserId(payload.created_by_user_id),
                )
            )
        )
        response.status_code = status.HTTP_201_CREATED
        return _to_response(replay)

    @router.get(
        "/evaluations/{evaluation_run_id}/items",
        responses={404: {"model": ErrorEnvelope}},
    )
    def evaluation_items(
        evaluation_run_id: str, project_id: str = Query(min_length=1)
    ) -> dict[str, object]:
        return _handle_items(
            lambda: resolved_factory().evaluation_run_items(
                ProjectId(project_id),
                evaluation_run_id,
            )
        )

    @router.get(
        "/evaluations/{evaluation_run_id}/metrics",
        responses={404: {"model": ErrorEnvelope}},
    )
    def evaluation_metrics(
        evaluation_run_id: str, project_id: str = Query(min_length=1)
    ) -> dict[str, object]:
        return _handle_items(
            lambda: resolved_factory().evaluation_run_metrics(
                ProjectId(project_id),
                evaluation_run_id,
            )
        )

    @router.post(
        "/projects/{project_id}/regression-comparisons",
        responses={404: {"model": ErrorEnvelope}, 422: {"model": ErrorEnvelope}},
    )
    def compare_regression(
        project_id: str,
        payload: RegressionComparisonPayload,
    ) -> dict[str, object]:
        return _handle(
            lambda: resolved_factory().compare_regression(
                RegressionComparisonCommand(
                    project_id=ProjectId(project_id),
                    baseline_evaluation_run_id=payload.baseline_evaluation_run_id,
                    candidate_evaluation_run_id=payload.candidate_evaluation_run_id,
                    policy=_policy(payload.policy),
                )
            )
        )

    @router.get(
        "/projects/{project_id}/leaderboard",
        responses={404: {"model": ErrorEnvelope}},
    )
    def leaderboard(project_id: str) -> dict[str, object]:
        return _handle_items(lambda: resolved_factory().leaderboard(ProjectId(project_id)))

    return router


def _policy(payload: RegressionPolicyPayload) -> RegressionPolicy:
    return RegressionPolicy(
        version_key=payload.version_key,
        rules=tuple(
            RegressionPolicyRule(
                metric_name=rule.metric_name,
                metric_definition_id=rule.metric_definition_id,
                direction=rule.direction,
                absolute_tolerance=rule.absolute_tolerance,
                relative_tolerance_percent=rule.relative_tolerance_percent,
                severity=rule.severity,
            )
            for rule in payload.rules
        ),
    )


def _handle(read: Callable[[], object]) -> dict[str, object]:
    return _to_response(_read_or_raise(read))


def _handle_items(read: Callable[[], object]) -> dict[str, object]:
    return {"items": jsonable_encoder(_read_or_raise(read))}


def _read_or_raise(read: Callable[[], object]) -> object:
    try:
        return read()
    except ReplayValidationError as error:
        raise _http_error(status.HTTP_422_UNPROCESSABLE_ENTITY, error.code, str(error)) from error
    except ReplayNotFoundError as error:
        raise _http_error(status.HTTP_404_NOT_FOUND, error.code, str(error)) from error
    except ReplayConflictError as error:
        raise _http_error(status.HTTP_409_CONFLICT, error.code, str(error)) from error
    except ValueError as error:
        raise _http_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "VALIDATION_FAILED",
            str(error),
        ) from error
    except ReplayError as error:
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


def _build_service(settings: Settings) -> ReplayService:
    engine = create_configured_engine(settings)
    connection = engine.connect()
    transaction = connection.begin()
    experiment_service = ExperimentService(store=SqlExperimentStore(connection))
    service = ReplayService(
        store=SqlReplayStore(connection),
        experiment_service=experiment_service,
    )
    return _TransactionalReplayService(
        service=service,
        transaction=transaction,
        connection_close=connection.close,
        dispose_engine=engine.dispose,
    )


class _TransactionalReplayService(ReplayService):
    def __init__(
        self,
        *,
        service: ReplayService,
        transaction: Any,
        connection_close: Callable[[], None],
        dispose_engine: Callable[[], None],
    ) -> None:
        self._service = service
        self._transaction = transaction
        self._connection_close = connection_close
        self._dispose_engine = dispose_engine

    def check_replay_eligibility(
        self,
        project_id: ProjectId,
        source_evaluation_run_id: str,
        *,
        mode: ReplayMode = ReplayMode.EXACT,
    ) -> ReplayEligibilityView:
        return self._close_after(
            lambda: self._service.check_replay_eligibility(
                project_id,
                source_evaluation_run_id,
                mode=mode,
            )
        )

    def create_replay(
        self,
        command: ReplayCreateCommand,
        *,
        now: datetime | None = None,
    ) -> ReplayExecutionView:
        return self._commit_after(lambda: self._service.create_replay(command, now=now))

    def evaluation_run_items(
        self, project_id: ProjectId, evaluation_run_id: str
    ) -> tuple[ReplayItemResult, ...]:
        return self._close_after(
            lambda: self._service.evaluation_run_items(project_id, evaluation_run_id)
        )

    def evaluation_run_metrics(
        self, project_id: ProjectId, evaluation_run_id: str
    ) -> tuple[ReplayMetricDraft, ...]:
        return self._close_after(
            lambda: self._service.evaluation_run_metrics(project_id, evaluation_run_id)
        )

    def compare_regression(
        self,
        command: RegressionComparisonCommand,
        *,
        compared_at: datetime | None = None,
    ) -> RegressionComparisonView:
        return self._close_after(
            lambda: self._service.compare_regression(command, compared_at=compared_at)
        )

    def leaderboard(self, project_id: ProjectId) -> tuple[LeaderboardEntryView, ...]:
        return self._close_after(lambda: self._service.leaderboard(project_id))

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
