from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from docscope_api.application.evaluation import MetricDefinitionView
from docscope_api.application.experiments import (
    CompatibilityIssue,
    MetricComparisonView,
    RunComparisonView,
)
from docscope_api.application.replay import (
    RegressionPolicy,
    RegressionPolicyRule,
    _regression_findings,
)

NOW = datetime(2026, 8, 9, 22, tzinfo=UTC)


def test_regression_uses_metric_direction_and_absolute_tolerance() -> None:
    comparison = _comparison(
        baseline=Decimal("99.000000"),
        candidate=Decimal("97.500000"),
        absolute_delta=Decimal("-1.500000"),
    )

    findings = _regression_findings(
        comparison,
        RegressionPolicy(
            version_key="p11-default",
            rules=(
                RegressionPolicyRule(
                    metric_name="validator_pass_rate",
                    metric_definition_id="metric_pass_rate_v1",
                    direction="higher_is_better",
                    absolute_tolerance=Decimal("1.000000"),
                    relative_tolerance_percent=None,
                    severity="high",
                ),
            ),
        ),
        {},
    )

    assert findings[0].status == "failed"
    assert findings[0].reason == "deterioration exceeded policy tolerance"


def test_regression_does_not_guess_missing_directionality() -> None:
    comparison = _comparison(
        baseline=Decimal("10.000000"),
        candidate=Decimal("12.000000"),
        absolute_delta=Decimal("2.000000"),
        metric_name="latency_p95",
        metric_definition_id="metric_latency_v1",
    )

    findings = _regression_findings(
        comparison,
        RegressionPolicy(
            version_key="p11-default",
            rules=(
                RegressionPolicyRule(
                    metric_name="latency_p95",
                    metric_definition_id="metric_latency_v1",
                    direction=None,
                    absolute_tolerance=Decimal("0"),
                    relative_tolerance_percent=None,
                    severity="medium",
                ),
            ),
        ),
        {},
    )

    assert findings[0].status == "not_evaluated"
    assert findings[0].reason == "metric directionality is unavailable"


def test_regression_can_use_metric_definition_direction_when_policy_omits_it() -> None:
    comparison = _comparison(
        baseline=Decimal("10.000000"),
        candidate=Decimal("12.000000"),
        absolute_delta=Decimal("2.000000"),
        metric_name="critical_failure_rate",
        metric_definition_id="metric_failure_rate_v1",
    )

    findings = _regression_findings(
        comparison,
        RegressionPolicy(
            version_key="p11-default",
            rules=(
                RegressionPolicyRule(
                    metric_name="critical_failure_rate",
                    metric_definition_id="metric_failure_rate_v1",
                    direction=None,
                    absolute_tolerance=Decimal("0"),
                    relative_tolerance_percent=None,
                    severity="critical",
                ),
            ),
        ),
        {
            "metric_failure_rate_v1": MetricDefinitionView(
                metric_definition_id="metric_failure_rate_v1",
                project_id="project_p11",
                name="critical_failure_rate",
                version_key="v1",
                unit="percent",
                aggregation="document_weighted",
                config_schema={"direction": "lower_is_better"},
                created_at=NOW,
            )
        },
    )

    assert findings[0].status == "failed"
    assert findings[0].direction == "lower_is_better"


def test_incompatible_comparison_produces_no_regression_delta() -> None:
    comparison = _comparison(
        baseline=Decimal("99.000000"),
        candidate=Decimal("100.000000"),
        absolute_delta=Decimal("1.000000"),
        compatibility_status="not_comparable",
        issues=(
            CompatibilityIssue(
                code="dataset_version_mismatch",
                message="different dataset",
            ),
        ),
    )

    findings = _regression_findings(
        comparison,
        RegressionPolicy(
            version_key="p11-default",
            rules=(
                RegressionPolicyRule(
                    metric_name="validator_pass_rate",
                    metric_definition_id="metric_pass_rate_v1",
                    direction="higher_is_better",
                    absolute_tolerance=Decimal("0"),
                    relative_tolerance_percent=None,
                    severity="high",
                ),
            ),
        ),
        {},
    )

    assert findings[0].status == "not_comparable"


def _comparison(
    *,
    baseline: Decimal,
    candidate: Decimal,
    absolute_delta: Decimal,
    metric_name: str = "validator_pass_rate",
    metric_definition_id: str = "metric_pass_rate_v1",
    compatibility_status: str = "comparable",
    issues: tuple[CompatibilityIssue, ...] = (),
) -> RunComparisonView:
    return RunComparisonView(
        project_id="project_p11",
        baseline_evaluation_run_id="evaluation_baseline",
        candidate_evaluation_run_id="evaluation_candidate",
        compatibility_status=compatibility_status,
        issues=issues,
        metric_comparisons=(
            MetricComparisonView(
                name=metric_name,
                metric_definition_id=metric_definition_id,
                unit="percent",
                status="comparable",
                baseline_metric_id="metric_baseline",
                candidate_metric_id="metric_candidate",
                baseline_value=baseline,
                candidate_value=candidate,
                absolute_delta=absolute_delta,
                relative_delta_percent=None,
                dimensions={"document_count": 1},
            ),
        ),
        compared_at=NOW,
    )
