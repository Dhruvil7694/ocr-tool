from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from fastapi.testclient import TestClient

from docscope_api.application.experiments import EvaluationRunView
from docscope_api.application.replay import (
    LeaderboardEntryView,
    RegressionComparisonCommand,
    RegressionComparisonView,
    RegressionFindingView,
    ReplayCreateCommand,
    ReplayEligibilityView,
    ReplayExecutionView,
    ReplayIssue,
    ReplayItemResult,
    ReplayMetricDraft,
    ReplayMode,
    ReplayNotFoundError,
    ReplayService,
)
from docscope_api.config import Settings
from docscope_api.main import create_app
from docscope_domain import ProjectId

NOW = datetime(2026, 8, 9, 22, tzinfo=UTC)


class FakeReplayService(ReplayService):
    def __init__(self, *, not_found: bool = False) -> None:
        self.not_found = not_found
        self.replay_commands: list[ReplayCreateCommand] = []
        self.regression_commands: list[RegressionComparisonCommand] = []

    def check_replay_eligibility(
        self,
        project_id: ProjectId,
        source_evaluation_run_id: str,
        *,
        mode: ReplayMode = ReplayMode.EXACT,
    ) -> ReplayEligibilityView:
        if self.not_found:
            raise ReplayNotFoundError("evaluation run was not found")
        return _eligibility(project_id.value, source_evaluation_run_id)

    def create_replay(
        self,
        command: ReplayCreateCommand,
        *,
        now: datetime | None = None,
    ) -> ReplayExecutionView:
        self.replay_commands.append(command)
        return ReplayExecutionView(
            replay_evaluation_run=_evaluation_run("evaluation_replay", command.project_id.value),
            source_evaluation_run_id=command.source_evaluation_run_id,
            mode="exact_replay",
            manifest_hash="hash_replay",
            completeness=_eligibility(
                command.project_id.value,
                command.source_evaluation_run_id,
            ),
            item_results=(
                ReplayItemResult(
                    document_id="document_api",
                    ocr_run_id="run_api",
                    status="succeeded",
                    error_message=None,
                    validation_status_counts={"passed": 2},
                ),
            ),
            metrics=(
                ReplayMetricDraft(
                    metric_id="metric_replay",
                    name="validator_pass_rate",
                    metric_definition_id="metric_pass_rate_v1",
                    value=Decimal("100.000000"),
                    unit="percent",
                    dimensions={"replay": True},
                ),
            ),
        )

    def evaluation_run_items(
        self, project_id: ProjectId, evaluation_run_id: str
    ) -> tuple[ReplayItemResult, ...]:
        return (
            ReplayItemResult(
                document_id="document_api",
                ocr_run_id="run_api",
                status="succeeded",
                error_message=None,
                validation_status_counts={},
            ),
        )

    def evaluation_run_metrics(
        self, project_id: ProjectId, evaluation_run_id: str
    ) -> tuple[ReplayMetricDraft, ...]:
        return (
            ReplayMetricDraft(
                metric_id="metric_api",
                name="validator_pass_rate",
                metric_definition_id="metric_pass_rate_v1",
                value=Decimal("99.000000"),
                unit="percent",
                dimensions={},
            ),
        )

    def compare_regression(
        self,
        command: RegressionComparisonCommand,
        *,
        compared_at: datetime | None = None,
    ) -> RegressionComparisonView:
        self.regression_commands.append(command)
        return RegressionComparisonView(
            project_id=command.project_id.value,
            baseline_evaluation_run_id=command.baseline_evaluation_run_id,
            candidate_evaluation_run_id=command.candidate_evaluation_run_id,
            compatibility_status="comparable",
            issues=(),
            policy_version_key=command.policy.version_key,
            findings=(
                RegressionFindingView(
                    metric_name="validator_pass_rate",
                    metric_definition_id="metric_pass_rate_v1",
                    status="failed",
                    severity="high",
                    direction="higher_is_better",
                    baseline_value=Decimal("99.000000"),
                    candidate_value=Decimal("97.000000"),
                    absolute_delta=Decimal("-2.000000"),
                    relative_delta_percent=Decimal("-2.020202"),
                    absolute_tolerance=Decimal("1"),
                    relative_tolerance_percent=None,
                    reason="deterioration exceeded policy tolerance",
                    evidence={"baseline_metric_id": "metric_a"},
                ),
            ),
            compared_at=NOW,
        )

    def leaderboard(self, project_id: ProjectId) -> tuple[LeaderboardEntryView, ...]:
        return (
            LeaderboardEntryView(
                evaluation_run_id="evaluation_api",
                project_id=project_id.value,
                experiment_id="experiment_api",
                pipeline_version_ids=("pipeline_api",),
                dataset_version_id="dataset_version_api",
                ground_truth_set_id="ground_truth_api",
                metric_definition_ids=("metric_pass_rate_v1",),
                replay_completeness_status="replayable",
                metrics=({"name": "validator_pass_rate", "value": Decimal("99.000000")},),
                eligible=True,
                ineligibility_reasons=(),
                created_at=NOW,
            ),
        )


def test_replay_api_exposes_eligibility_create_items_metrics_regression_and_leaderboard() -> None:
    fake = FakeReplayService()
    client = TestClient(
        create_app(Settings(environment="test"), replay_service_factory=lambda: fake)
    )

    eligibility = client.get(
        "/api/v1/evaluations/evaluation_source/replay-eligibility?project_id=project_api"
    )
    replay = client.post(
        "/api/v1/evaluations/evaluation_source/replay?project_id=project_api",
        json={"replay_key": "nightly", "created_by_user_id": "user_api"},
    )
    items = client.get("/api/v1/evaluations/evaluation_replay/items?project_id=project_api")
    metrics = client.get("/api/v1/evaluations/evaluation_replay/metrics?project_id=project_api")
    regression = client.post(
        "/api/v1/projects/project_api/regression-comparisons",
        json={
            "baseline_evaluation_run_id": "evaluation_source",
            "candidate_evaluation_run_id": "evaluation_replay",
            "policy": {
                "version_key": "p11-default",
                "rules": [
                    {
                        "metric_name": "validator_pass_rate",
                        "metric_definition_id": "metric_pass_rate_v1",
                        "direction": "higher_is_better",
                        "absolute_tolerance": "1",
                        "severity": "high",
                    }
                ],
            },
        },
    )
    leaderboard = client.get("/api/v1/projects/project_api/leaderboard")

    assert eligibility.status_code == 200
    assert eligibility.json()["status"] == "replayable"
    assert replay.status_code == 201
    assert replay.json()["mode"] == "exact_replay"
    assert fake.replay_commands[0].replay_key == "nightly"
    assert items.status_code == 200
    assert items.json()["items"][0]["status"] == "succeeded"
    assert metrics.status_code == 200
    assert metrics.json()["items"][0]["name"] == "validator_pass_rate"
    assert regression.status_code == 200
    assert regression.json()["findings"][0]["status"] == "failed"
    assert fake.regression_commands[0].policy.rules[0].absolute_tolerance == Decimal("1")
    assert leaderboard.status_code == 200
    assert leaderboard.json()["items"][0]["eligible"] is True


def test_replay_api_returns_standard_not_found_envelope() -> None:
    client = TestClient(
        create_app(
            Settings(environment="test"),
            replay_service_factory=lambda: FakeReplayService(not_found=True),
        )
    )

    response = client.get("/api/v1/evaluations/missing/replay-eligibility?project_id=project_api")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def _eligibility(project_id: str, source_evaluation_run_id: str) -> ReplayEligibilityView:
    return ReplayEligibilityView(
        project_id=project_id,
        source_evaluation_run_id=source_evaluation_run_id,
        status="replayable",
        mode="exact_replay",
        issues=(
            ReplayIssue(
                code="none",
                message="complete retained evidence",
            ),
        ),
        replayable_item_count=1,
        skipped_item_count=0,
        validator_versions=({"validator_id": "validator_required", "version": 1},),
        metric_versions=({"metric_definition_id": "metric_pass_rate_v1", "version_key": "v1"},),
        artifact_refs=({"artifact_id": "artifact_normalized", "checksum": "sha256:" + "a" * 64},),
    )


def _evaluation_run(evaluation_run_id: str, project_id: str) -> EvaluationRunView:
    return EvaluationRunView(
        evaluation_run_id=evaluation_run_id,
        organization_id="org_api",
        project_id=project_id,
        name="Replay",
        experiment_id="experiment_api",
        dataset_version_id="dataset_version_api",
        ground_truth_set_id="ground_truth_api",
        pipeline_version_ids=("pipeline_api",),
        metric_definition_ids=("metric_pass_rate_v1",),
        metric_config={"kind": "replay", "manifest_hash": "hash_replay"},
        status="succeeded",
        started_at=NOW,
        completed_at=NOW,
        created_by_user_id="user_api",
        created_at=NOW,
    )
