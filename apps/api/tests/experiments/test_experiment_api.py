from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from fastapi.testclient import TestClient

from docscope_api.application.experiments import (
    EvaluationRunCreateCommand,
    EvaluationRunView,
    ExperimentComparisonCommand,
    ExperimentCreateCommand,
    ExperimentNotFoundError,
    ExperimentService,
    ExperimentValidationError,
    ExperimentView,
    MetricComparisonView,
    RunComparisonView,
)
from docscope_api.config import Settings
from docscope_api.main import create_app
from docscope_domain import ProjectId

NOW = datetime(2026, 8, 9, 18, tzinfo=UTC)


class FakeExperimentService(ExperimentService):
    def __init__(self, *, not_found: bool = False, invalid: bool = False) -> None:
        self.not_found = not_found
        self.invalid = invalid
        self.create_commands: list[ExperimentCreateCommand] = []
        self.run_commands: list[EvaluationRunCreateCommand] = []

    def create_experiment(
        self, command: ExperimentCreateCommand, *, now: datetime | None = None
    ) -> ExperimentView:
        if self.invalid:
            raise ExperimentValidationError("bad experiment")
        self.create_commands.append(command)
        return _experiment(project_id=command.project_id.value)

    def list_experiments(self, project_id: ProjectId) -> tuple[ExperimentView, ...]:
        if self.not_found:
            raise ExperimentNotFoundError("project was not found")
        return (_experiment(project_id=project_id.value),)

    def experiment(self, experiment_id: str) -> ExperimentView:
        if self.not_found:
            raise ExperimentNotFoundError("experiment was not found")
        return _experiment(experiment_id=experiment_id)

    def create_evaluation_run(
        self,
        command: EvaluationRunCreateCommand,
        *,
        now: datetime | None = None,
    ) -> EvaluationRunView:
        if self.invalid:
            raise ExperimentValidationError("bad run")
        self.run_commands.append(command)
        return _evaluation_run(
            evaluation_run_id="evaluation_run_api",
            experiment_id=command.experiment_id,
            pipeline_version_ids=command.pipeline_version_ids,
        )

    def list_evaluation_runs(
        self, project_id: ProjectId, *, experiment_id: str | None = None
    ) -> tuple[EvaluationRunView, ...]:
        return (
            _evaluation_run(
                evaluation_run_id="evaluation_run_api",
                experiment_id=experiment_id,
                pipeline_version_ids=("pipeline_baseline",),
            ),
        )

    def evaluation_run(self, evaluation_run_id: str) -> EvaluationRunView:
        if self.not_found:
            raise ExperimentNotFoundError("evaluation run was not found")
        return _evaluation_run(
            evaluation_run_id=evaluation_run_id,
            experiment_id="experiment_api",
            pipeline_version_ids=("pipeline_baseline",),
        )

    def compare_evaluation_runs(
        self,
        command: ExperimentComparisonCommand,
        *,
        compared_at: datetime | None = None,
    ) -> RunComparisonView:
        return RunComparisonView(
            project_id=command.project_id.value,
            baseline_evaluation_run_id=command.baseline_evaluation_run_id,
            candidate_evaluation_run_id=command.candidate_evaluation_run_id,
            compatibility_status="comparable",
            issues=(),
            metric_comparisons=(
                MetricComparisonView(
                    name="validator_pass_rate",
                    metric_definition_id="metric_pass_rate_v1",
                    unit="percent",
                    status="comparable",
                    baseline_metric_id="metric_baseline",
                    candidate_metric_id="metric_candidate",
                    baseline_value=Decimal("95.000000"),
                    candidate_value=Decimal("97.000000"),
                    absolute_delta=Decimal("2.000000"),
                    relative_delta_percent=Decimal("2.105263"),
                    dimensions={"document_count": 2},
                ),
            ),
            compared_at=NOW,
        )


def test_list_experiments_returns_project_scoped_items() -> None:
    client = TestClient(
        create_app(
            Settings(environment="test"),
            experiment_service_factory=lambda: FakeExperimentService(),
        )
    )

    response = client.get("/api/v1/projects/project_p10_api/experiments")

    assert response.status_code == 200
    assert response.json()["items"][0]["project_id"] == "project_p10_api"


def test_create_experiment_parses_immutable_reference_payload() -> None:
    fake = FakeExperimentService()
    client = TestClient(
        create_app(Settings(environment="test"), experiment_service_factory=lambda: fake)
    )

    response = client.post(
        "/api/v1/projects/project_p10_api/experiments",
        json={
            "name": "Invoice OCR comparison",
            "hypothesis": "Candidate improves pass rate",
            "baseline_pipeline_version_id": "pipeline_baseline",
            "candidate_pipeline_version_ids": ["pipeline_candidate"],
            "dataset_version_id": "dataset_version_1",
            "ground_truth_set_id": "ground_truth_set_1",
            "created_by_user_id": "user_p10_api",
        },
    )

    assert response.status_code == 201
    assert response.json()["experiment_id"] == "experiment_api"
    assert fake.create_commands[0].candidate_pipeline_version_ids == ("pipeline_candidate",)


def test_create_evaluation_run_returns_queued_shell() -> None:
    fake = FakeExperimentService()
    client = TestClient(
        create_app(Settings(environment="test"), experiment_service_factory=lambda: fake)
    )

    response = client.post(
        "/api/v1/experiments/experiment_api/runs?project_id=project_p10_api",
        json={
            "run_key": "candidate-vs-baseline",
            "name": "Candidate vs baseline",
            "pipeline_version_ids": ["pipeline_baseline", "pipeline_candidate"],
            "metric_definition_ids": ["metric_pass_rate_v1"],
            "metric_config": {"threshold": 95},
            "created_by_user_id": "user_p10_api",
        },
    )

    assert response.status_code == 201
    assert response.json()["status"] == "queued"
    assert fake.run_commands[0].metric_config == {"threshold": 95}


def test_compare_evaluation_runs_returns_metric_deltas() -> None:
    client = TestClient(
        create_app(
            Settings(environment="test"),
            experiment_service_factory=lambda: FakeExperimentService(),
        )
    )

    response = client.post(
        "/api/v1/projects/project_p10_api/experiment-comparisons",
        json={
            "baseline_evaluation_run_id": "evaluation_baseline",
            "candidate_evaluation_run_id": "evaluation_candidate",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["compatibility_status"] == "comparable"
    assert body["metric_comparisons"][0]["absolute_delta"] == 2


def test_invalid_experiment_payload_returns_standard_error_envelope() -> None:
    client = TestClient(
        create_app(
            Settings(environment="test"),
            experiment_service_factory=lambda: FakeExperimentService(invalid=True),
        )
    )

    response = client.post(
        "/api/v1/projects/project_p10_api/experiments",
        json={
            "name": "Bad",
            "baseline_pipeline_version_id": "pipeline_baseline",
            "candidate_pipeline_version_ids": ["pipeline_baseline"],
            "dataset_version_id": "dataset_version_1",
            "ground_truth_set_id": "ground_truth_set_1",
            "created_by_user_id": "user_p10_api",
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_FAILED"


def test_missing_evaluation_run_returns_not_found_envelope() -> None:
    client = TestClient(
        create_app(
            Settings(environment="test"),
            experiment_service_factory=lambda: FakeExperimentService(not_found=True),
        )
    )

    response = client.get("/api/v1/evaluations/missing")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def _experiment(
    *,
    experiment_id: str = "experiment_api",
    project_id: str = "project_p10_api",
) -> ExperimentView:
    return ExperimentView(
        experiment_id=experiment_id,
        organization_id="org_p10_api",
        project_id=project_id,
        name="Invoice OCR comparison",
        hypothesis="Candidate improves pass rate",
        baseline_pipeline_version_id="pipeline_baseline",
        candidate_pipeline_version_ids=("pipeline_candidate",),
        dataset_version_id="dataset_version_1",
        ground_truth_set_id="ground_truth_set_1",
        status="draft",
        created_by_user_id="user_p10_api",
        created_at=NOW,
        updated_at=NOW,
    )


def _evaluation_run(
    *,
    evaluation_run_id: str,
    experiment_id: str | None,
    pipeline_version_ids: tuple[str, ...],
) -> EvaluationRunView:
    return EvaluationRunView(
        evaluation_run_id=evaluation_run_id,
        organization_id="org_p10_api",
        project_id="project_p10_api",
        name="Evaluation run",
        experiment_id=experiment_id,
        dataset_version_id="dataset_version_1",
        ground_truth_set_id="ground_truth_set_1",
        pipeline_version_ids=pipeline_version_ids,
        metric_definition_ids=("metric_pass_rate_v1",),
        metric_config={"metric_config": {"threshold": 95}},
        status="queued",
        started_at=None,
        completed_at=None,
        created_by_user_id="user_p10_api",
        created_at=NOW,
    )
