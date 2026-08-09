"""P11 captured-artifact replay and regression foundation."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Protocol

from docscope_api.application.evaluation import (
    MetricDefinitionView,
    RunEvidenceBundle,
    ValidationResultDraft,
    ValidationSeverity,
    ValidationStatus,
    ValidatorDefinition,
    execute_validator,
)
from docscope_api.application.experiments import (
    ComparisonStatus,
    CompatibilityIssue,
    EvaluationRunStatus,
    EvaluationRunView,
    ExperimentComparisonCommand,
    ExperimentService,
    MetricComparisonView,
    RunComparisonView,
)
from docscope_domain import ProjectId, ProjectScope, UserId

REPLAY_IMPLEMENTATION_VERSION = "p11.replay.v1"
SUPPORTED_METRIC_NAMES = {"validator_pass_rate", "critical_failure_rate"}


class ReplayMode(StrEnum):
    EXACT = "exact_replay"


class ReplayCompletenessStatus(StrEnum):
    REPLAYABLE = "replayable"
    PARTIALLY_REPLAYABLE = "partially_replayable"
    NOT_REPLAYABLE = "not_replayable"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"


class ReplayItemStatus(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    SKIPPED = "skipped"


class RegressionFindingStatus(StrEnum):
    PASSED = "passed"
    FAILED = "failed"
    NOT_COMPARABLE = "not_comparable"
    NOT_EVALUATED = "not_evaluated"


class MetricDirection(StrEnum):
    HIGHER_IS_BETTER = "higher_is_better"
    LOWER_IS_BETTER = "lower_is_better"


class ReplayError(Exception):
    code = "REPLAY_ERROR"


class ReplayValidationError(ReplayError):
    code = "VALIDATION_FAILED"


class ReplayNotFoundError(ReplayError):
    code = "NOT_FOUND"


class ReplayConflictError(ReplayError):
    code = "CONFLICT"


@dataclass(frozen=True, slots=True)
class ReplayIssue:
    code: str
    message: str
    reference_type: str | None = None
    reference_id: str | None = None


@dataclass(frozen=True, slots=True)
class ArtifactReplayRef:
    artifact_id: str
    ocr_run_id: str
    kind: str
    checksum: str
    artifact_version: int
    logical_role: str | None
    retained: bool


@dataclass(frozen=True, slots=True)
class ReplayItemSource:
    evaluation_item_id: str
    document_id: str
    ocr_run_id: str
    status: str
    evidence: RunEvidenceBundle
    source_validator_results: tuple[ValidationResultDraft, ...]
    artifacts: tuple[ArtifactReplayRef, ...]


@dataclass(frozen=True, slots=True)
class ValidatorReplayRef:
    validator: ValidatorDefinition
    source_version: int


@dataclass(frozen=True, slots=True)
class ReplaySourceBundle:
    scope: ProjectScope
    source_run: EvaluationRunView
    source_manifest_hash: str | None
    items: tuple[ReplayItemSource, ...]
    validators: tuple[ValidatorReplayRef, ...]
    metric_definitions: tuple[MetricDefinitionView, ...]
    available_pipeline_version_ids: tuple[str, ...]
    dataset_version_status: str
    ground_truth_status: str


@dataclass(frozen=True, slots=True)
class ReplayEligibilityView:
    project_id: str
    source_evaluation_run_id: str
    status: str
    mode: str
    issues: tuple[ReplayIssue, ...]
    replayable_item_count: int
    skipped_item_count: int
    validator_versions: tuple[Mapping[str, object], ...]
    metric_versions: tuple[Mapping[str, object], ...]
    artifact_refs: tuple[Mapping[str, object], ...]


@dataclass(frozen=True, slots=True)
class ReplayCreateCommand:
    project_id: ProjectId
    source_evaluation_run_id: str
    replay_key: str
    created_by_user_id: UserId
    mode: ReplayMode = ReplayMode.EXACT


@dataclass(frozen=True, slots=True)
class ReplayItemResult:
    document_id: str
    ocr_run_id: str
    status: str
    error_message: str | None
    validation_status_counts: Mapping[str, int]


@dataclass(frozen=True, slots=True)
class ReplayMetricDraft:
    metric_id: str
    name: str
    metric_definition_id: str
    value: Decimal
    unit: str
    dimensions: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class ReplayExecutionView:
    replay_evaluation_run: EvaluationRunView
    source_evaluation_run_id: str
    mode: str
    manifest_hash: str
    completeness: ReplayEligibilityView
    item_results: tuple[ReplayItemResult, ...]
    metrics: tuple[ReplayMetricDraft, ...]


@dataclass(frozen=True, slots=True)
class RegressionPolicyRule:
    metric_name: str
    metric_definition_id: str | None
    direction: str | None
    absolute_tolerance: Decimal
    relative_tolerance_percent: Decimal | None
    severity: str


@dataclass(frozen=True, slots=True)
class RegressionPolicy:
    version_key: str
    rules: tuple[RegressionPolicyRule, ...]


@dataclass(frozen=True, slots=True)
class RegressionComparisonCommand:
    project_id: ProjectId
    baseline_evaluation_run_id: str
    candidate_evaluation_run_id: str
    policy: RegressionPolicy


@dataclass(frozen=True, slots=True)
class RegressionFindingView:
    metric_name: str
    metric_definition_id: str | None
    status: str
    severity: str | None
    direction: str | None
    baseline_value: Decimal | None
    candidate_value: Decimal | None
    absolute_delta: Decimal | None
    relative_delta_percent: Decimal | None
    absolute_tolerance: Decimal | None
    relative_tolerance_percent: Decimal | None
    reason: str | None
    evidence: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class RegressionComparisonView:
    project_id: str
    baseline_evaluation_run_id: str
    candidate_evaluation_run_id: str
    compatibility_status: str
    issues: tuple[Mapping[str, object], ...]
    policy_version_key: str
    findings: tuple[RegressionFindingView, ...]
    compared_at: datetime


@dataclass(frozen=True, slots=True)
class LeaderboardEntryView:
    evaluation_run_id: str
    project_id: str
    experiment_id: str | None
    pipeline_version_ids: tuple[str, ...]
    dataset_version_id: str
    ground_truth_set_id: str
    metric_definition_ids: tuple[str, ...]
    replay_completeness_status: str | None
    metrics: tuple[Mapping[str, object], ...]
    eligible: bool
    ineligibility_reasons: tuple[str, ...]
    created_at: datetime


class ReplayStore(Protocol):
    def project_scope(self, project_id: ProjectId) -> ProjectScope | None:
        """Return active project scope."""

    def replay_source_bundle(
        self, project_id: ProjectId, source_evaluation_run_id: str
    ) -> ReplaySourceBundle | None:
        """Load exact replay references for an evaluation run."""

    def create_replay_run(
        self,
        command: ReplayCreateCommand,
        source: ReplaySourceBundle,
        *,
        manifest: Mapping[str, object],
        manifest_hash: str,
        now: datetime,
    ) -> tuple[EvaluationRunView, bool]:
        """Create or return the deterministic replay evaluation run."""

    def complete_replay_run(
        self,
        replay_run_id: str,
        source: ReplaySourceBundle,
        *,
        final_metric_config: Mapping[str, object],
        item_results: Sequence[ReplayItemResult],
        metrics: Sequence[ReplayMetricDraft],
        started_at: datetime,
        completed_at: datetime,
    ) -> EvaluationRunView:
        """Persist replay item and metric outputs idempotently."""

    def evaluation_run(self, project_id: ProjectId, evaluation_run_id: str) -> EvaluationRunView:
        """Load an evaluation run in project scope."""

    def replay_items(
        self, project_id: ProjectId, evaluation_run_id: str
    ) -> tuple[ReplayItemResult, ...]:
        """List replay/evaluation items."""

    def replay_metrics(
        self, project_id: ProjectId, evaluation_run_id: str
    ) -> tuple[ReplayMetricDraft, ...]:
        """List aggregate evaluation metrics."""

    def metric_definition_map(
        self, project_id: ProjectId, metric_definition_ids: Sequence[str]
    ) -> Mapping[str, MetricDefinitionView]:
        """Load metric definition versions available to a project."""

    def leaderboard_entries(self, project_id: ProjectId) -> tuple[LeaderboardEntryView, ...]:
        """Return leaderboard-ready rows from evaluation runs."""


class ReplayService:
    def __init__(self, store: ReplayStore, experiment_service: ExperimentService) -> None:
        self._store = store
        self._experiment_service = experiment_service

    def check_replay_eligibility(
        self,
        project_id: ProjectId,
        source_evaluation_run_id: str,
        *,
        mode: ReplayMode = ReplayMode.EXACT,
    ) -> ReplayEligibilityView:
        self._require_scope(project_id)
        source = self._source(project_id, source_evaluation_run_id)
        return replay_eligibility(source, mode=mode)

    def create_replay(
        self,
        command: ReplayCreateCommand,
        *,
        now: datetime | None = None,
    ) -> ReplayExecutionView:
        if command.mode is not ReplayMode.EXACT:
            raise ReplayValidationError("P11 implements exact captured-artifact replay only")
        _require_non_empty("source_evaluation_run_id", command.source_evaluation_run_id)
        _require_non_empty("replay_key", command.replay_key)
        self._require_scope(command.project_id)
        source = self._source(command.project_id, command.source_evaluation_run_id)
        eligibility = replay_eligibility(source, mode=command.mode)
        if eligibility.status in {
            ReplayCompletenessStatus.NOT_REPLAYABLE.value,
            ReplayCompletenessStatus.INSUFFICIENT_EVIDENCE.value,
        }:
            raise ReplayValidationError(
                f"source evaluation is {eligibility.status}; replay cannot be created"
            )
        started_at = now or datetime.now(tz=UTC)
        manifest = replay_manifest(command, source, eligibility)
        manifest_hash = _hash_json(manifest)
        replay_run, created = self._store.create_replay_run(
            command,
            source,
            manifest=manifest,
            manifest_hash=manifest_hash,
            now=started_at,
        )
        if not created and replay_run.status == EvaluationRunStatus.SUCCEEDED.value:
            return ReplayExecutionView(
                replay_evaluation_run=replay_run,
                source_evaluation_run_id=command.source_evaluation_run_id,
                mode=command.mode.value,
                manifest_hash=manifest_hash,
                completeness=eligibility,
                item_results=self._store.replay_items(
                    command.project_id,
                    replay_run.evaluation_run_id,
                ),
                metrics=self._store.replay_metrics(
                    command.project_id,
                    replay_run.evaluation_run_id,
                ),
            )

        item_results, validation_results = _execute_replay_items(source)
        metric_drafts = _aggregate_replay_metrics(
            source=source,
            validation_results=validation_results,
            replay_run_id=replay_run.evaluation_run_id,
            created_at=started_at,
        )
        final_config = {
            **dict(replay_run.metric_config),
            "completed_at": started_at.isoformat(),
            "completeness": _eligibility_json(eligibility),
            "metric_count": len(metric_drafts),
        }
        completed = self._store.complete_replay_run(
            replay_run.evaluation_run_id,
            source,
            final_metric_config=final_config,
            item_results=item_results,
            metrics=metric_drafts,
            started_at=started_at,
            completed_at=started_at,
        )
        return ReplayExecutionView(
            replay_evaluation_run=completed,
            source_evaluation_run_id=command.source_evaluation_run_id,
            mode=command.mode.value,
            manifest_hash=manifest_hash,
            completeness=eligibility,
            item_results=item_results,
            metrics=metric_drafts,
        )

    def evaluation_run_items(
        self, project_id: ProjectId, evaluation_run_id: str
    ) -> tuple[ReplayItemResult, ...]:
        self._require_scope(project_id)
        self._store.evaluation_run(project_id, evaluation_run_id)
        return self._store.replay_items(project_id, evaluation_run_id)

    def evaluation_run_metrics(
        self, project_id: ProjectId, evaluation_run_id: str
    ) -> tuple[ReplayMetricDraft, ...]:
        self._require_scope(project_id)
        self._store.evaluation_run(project_id, evaluation_run_id)
        return self._store.replay_metrics(project_id, evaluation_run_id)

    def compare_regression(
        self,
        command: RegressionComparisonCommand,
        *,
        compared_at: datetime | None = None,
    ) -> RegressionComparisonView:
        self._require_scope(command.project_id)
        if not command.policy.rules:
            raise ReplayValidationError("regression policy must contain at least one rule")
        comparison = self._experiment_service.compare_evaluation_runs(
            ExperimentComparisonCommand(
                project_id=command.project_id,
                baseline_evaluation_run_id=command.baseline_evaluation_run_id,
                candidate_evaluation_run_id=command.candidate_evaluation_run_id,
            ),
            compared_at=compared_at,
        )
        metric_definition_ids = tuple(
            metric.metric_definition_id
            for metric in comparison.metric_comparisons
            if metric.metric_definition_id is not None
        )
        definitions = self._store.metric_definition_map(command.project_id, metric_definition_ids)
        findings = _regression_findings(comparison, command.policy, definitions)
        return RegressionComparisonView(
            project_id=command.project_id.value,
            baseline_evaluation_run_id=command.baseline_evaluation_run_id,
            candidate_evaluation_run_id=command.candidate_evaluation_run_id,
            compatibility_status=comparison.compatibility_status,
            issues=tuple(_issue_json(issue) for issue in comparison.issues),
            policy_version_key=command.policy.version_key,
            findings=findings,
            compared_at=compared_at or datetime.now(tz=UTC),
        )

    def leaderboard(self, project_id: ProjectId) -> tuple[LeaderboardEntryView, ...]:
        self._require_scope(project_id)
        return self._store.leaderboard_entries(project_id)

    def _source(self, project_id: ProjectId, source_evaluation_run_id: str) -> ReplaySourceBundle:
        source = self._store.replay_source_bundle(project_id, source_evaluation_run_id)
        if source is None:
            raise ReplayNotFoundError(f"evaluation run {source_evaluation_run_id} was not found")
        return source

    def _require_scope(self, project_id: ProjectId) -> ProjectScope:
        scope = self._store.project_scope(project_id)
        if scope is None:
            raise ReplayNotFoundError(f"project {project_id.value} was not found")
        return scope


def replay_eligibility(
    source: ReplaySourceBundle, *, mode: ReplayMode = ReplayMode.EXACT
) -> ReplayEligibilityView:
    issues: list[ReplayIssue] = []
    if mode is not ReplayMode.EXACT:
        issues.append(
            ReplayIssue(
                code="unsupported_replay_mode",
                message="P11 only supports exact captured-artifact replay",
            )
        )
    if source.source_run.status != EvaluationRunStatus.SUCCEEDED.value:
        issues.append(
            ReplayIssue(
                code="source_not_succeeded",
                message="source evaluation run has not succeeded",
                reference_type="evaluation_run",
                reference_id=source.source_run.evaluation_run_id,
            )
        )
    if source.source_manifest_hash is None:
        issues.append(
            ReplayIssue(
                code="missing_source_manifest",
                message="source evaluation run does not contain an immutable manifest hash",
                reference_type="evaluation_run",
                reference_id=source.source_run.evaluation_run_id,
            )
        )
    if source.dataset_version_status != "frozen":
        issues.append(
            ReplayIssue(
                code="dataset_version_not_frozen",
                message="dataset version is not frozen",
                reference_type="dataset_version",
                reference_id=source.source_run.dataset_version_id,
            )
        )
    if source.ground_truth_status != "locked":
        issues.append(
            ReplayIssue(
                code="ground_truth_not_locked",
                message="ground-truth set is not locked",
                reference_type="ground_truth_set",
                reference_id=source.source_run.ground_truth_set_id,
            )
        )
    missing_pipeline_ids = sorted(
        set(source.source_run.pipeline_version_ids) - set(source.available_pipeline_version_ids)
    )
    for pipeline_version_id in missing_pipeline_ids:
        issues.append(
            ReplayIssue(
                code="missing_pipeline_version",
                message="pipeline version is unavailable in project scope",
                reference_type="pipeline_version",
                reference_id=pipeline_version_id,
            )
        )
    if not source.items:
        issues.append(
            ReplayIssue(
                code="missing_evaluation_items",
                message="source evaluation has no item-to-run evidence links",
                reference_type="evaluation_run",
                reference_id=source.source_run.evaluation_run_id,
            )
        )
    if not source.validators:
        issues.append(
            ReplayIssue(
                code="missing_validator_versions",
                message="source evaluation has no validator version evidence",
                reference_type="evaluation_run",
                reference_id=source.source_run.evaluation_run_id,
            )
        )
    for validator_ref in source.validators:
        actual = validator_ref.validator.version
        if actual != validator_ref.source_version:
            issues.append(
                ReplayIssue(
                    code="validator_version_mismatch",
                    message=("validator version no longer matches the source validation evidence"),
                    reference_type="validator",
                    reference_id=validator_ref.validator.validator_id,
                )
            )
    metric_ids = {definition.metric_definition_id for definition in source.metric_definitions}
    missing_metric_ids = sorted(set(source.source_run.metric_definition_ids) - metric_ids)
    for metric_id in missing_metric_ids:
        issues.append(
            ReplayIssue(
                code="missing_metric_definition",
                message="metric definition version is unavailable in project scope",
                reference_type="metric_definition",
                reference_id=metric_id,
            )
        )
    unsupported_metrics = sorted(
        definition.name
        for definition in source.metric_definitions
        if definition.metric_definition_id in set(source.source_run.metric_definition_ids)
        and definition.name not in SUPPORTED_METRIC_NAMES
    )
    for metric_name in unsupported_metrics:
        issues.append(
            ReplayIssue(
                code="unsupported_metric_formula",
                message=f"metric formula is not implemented for replay: {metric_name}",
                reference_type="metric",
                reference_id=metric_name,
            )
        )
    skipped_items = 0
    for item in source.items:
        item_issues = _item_replay_issues(item)
        issues.extend(item_issues)
        if item_issues:
            skipped_items += 1
    status = _completeness_status(issues, replayable_items=len(source.items) - skipped_items)
    return ReplayEligibilityView(
        project_id=source.scope.project_id.value,
        source_evaluation_run_id=source.source_run.evaluation_run_id,
        status=status.value,
        mode=mode.value,
        issues=tuple(issues),
        replayable_item_count=len(source.items) - skipped_items,
        skipped_item_count=skipped_items,
        validator_versions=tuple(
            {
                "validator_id": ref.validator.validator_id,
                "version": ref.source_version,
                "plugin_version_id": ref.validator.plugin_version_id,
                "type": ref.validator.validator_type,
                "scope": ref.validator.validator_scope,
            }
            for ref in source.validators
        ),
        metric_versions=tuple(
            {
                "metric_definition_id": definition.metric_definition_id,
                "name": definition.name,
                "version_key": definition.version_key,
                "unit": definition.unit,
                "aggregation": definition.aggregation,
            }
            for definition in source.metric_definitions
        ),
        artifact_refs=tuple(
            {
                "artifact_id": artifact.artifact_id,
                "ocr_run_id": artifact.ocr_run_id,
                "kind": artifact.kind,
                "checksum": artifact.checksum,
                "artifact_version": artifact.artifact_version,
                "logical_role": artifact.logical_role,
                "retained": artifact.retained,
            }
            for item in source.items
            for artifact in item.artifacts
        ),
    )


def replay_manifest(
    command: ReplayCreateCommand,
    source: ReplaySourceBundle,
    eligibility: ReplayEligibilityView,
) -> Mapping[str, object]:
    return {
        "kind": "replay",
        "mode": command.mode.value,
        "implementation_version": REPLAY_IMPLEMENTATION_VERSION,
        "project_id": command.project_id.value,
        "source_evaluation_run_id": command.source_evaluation_run_id,
        "source_manifest_hash": source.source_manifest_hash,
        "replay_key": command.replay_key,
        "dataset_version_id": source.source_run.dataset_version_id,
        "ground_truth_set_id": source.source_run.ground_truth_set_id,
        "pipeline_version_ids": list(source.source_run.pipeline_version_ids),
        "metric_definition_ids": list(source.source_run.metric_definition_ids),
        "metric_config": _comparison_metric_config(source.source_run.metric_config),
        "validator_versions": list(eligibility.validator_versions),
        "metric_versions": list(eligibility.metric_versions),
        "artifact_refs": list(eligibility.artifact_refs),
        "completeness": _eligibility_json(eligibility),
    }


def replay_run_id(project_id: str, source_evaluation_run_id: str, replay_key: str) -> str:
    digest = hashlib.sha256(f"{project_id}|{source_evaluation_run_id}|{replay_key}".encode())
    return f"evaluation_run_{digest.hexdigest()[:24]}"


def _execute_replay_items(
    source: ReplaySourceBundle,
) -> tuple[tuple[ReplayItemResult, ...], tuple[ValidationResultDraft, ...]]:
    validators = tuple(ref.validator for ref in source.validators)
    item_results: list[ReplayItemResult] = []
    validation_results: list[ValidationResultDraft] = []
    now = datetime.now(tz=UTC)
    for item in source.items:
        item_issues = _item_replay_issues(item)
        if item_issues:
            item_results.append(
                ReplayItemResult(
                    document_id=item.document_id,
                    ocr_run_id=item.ocr_run_id,
                    status=ReplayItemStatus.SKIPPED.value,
                    error_message="; ".join(issue.code for issue in item_issues),
                    validation_status_counts={},
                )
            )
            continue
        results = tuple(
            execute_validator(validator, item.evidence, executed_at=now) for validator in validators
        )
        validation_results.extend(results)
        status_counts = Counter(result.status.value for result in results)
        item_status = (
            ReplayItemStatus.FAILED.value
            if ValidationStatus.ERROR.value in status_counts
            else ReplayItemStatus.SUCCEEDED.value
        )
        item_results.append(
            ReplayItemResult(
                document_id=item.document_id,
                ocr_run_id=item.ocr_run_id,
                status=item_status,
                error_message=(
                    "validator execution produced errors"
                    if item_status == ReplayItemStatus.FAILED.value
                    else None
                ),
                validation_status_counts=dict(status_counts),
            )
        )
    return tuple(item_results), tuple(validation_results)


def _aggregate_replay_metrics(
    *,
    source: ReplaySourceBundle,
    validation_results: Sequence[ValidationResultDraft],
    replay_run_id: str,
    created_at: datetime,
) -> tuple[ReplayMetricDraft, ...]:
    definitions = {
        definition.name: definition
        for definition in source.metric_definitions
        if definition.metric_definition_id in set(source.source_run.metric_definition_ids)
    }
    status_counts = Counter(result.status.value for result in validation_results)
    severity_counts = Counter(result.severity.value for result in validation_results)
    non_error_total = len(
        [result for result in validation_results if result.status is not ValidationStatus.ERROR]
    )
    passed = len(
        [result for result in validation_results if result.status is ValidationStatus.PASSED]
    )
    critical_total = len(
        [result for result in validation_results if result.severity is ValidationSeverity.CRITICAL]
    )
    critical_failed = len(
        [
            result
            for result in validation_results
            if result.severity is ValidationSeverity.CRITICAL
            and result.status in {ValidationStatus.FAILED, ValidationStatus.ERROR}
        ]
    )
    metrics: list[ReplayMetricDraft] = []
    values = {
        "validator_pass_rate": _percent(passed, non_error_total),
        "critical_failure_rate": _percent(critical_failed, critical_total),
    }
    for name, value in values.items():
        definition = definitions.get(name)
        if definition is None:
            continue
        metrics.append(
            ReplayMetricDraft(
                metric_id=_stable_id("metric", replay_run_id, definition.metric_definition_id),
                name=name,
                metric_definition_id=definition.metric_definition_id,
                value=value,
                unit=definition.unit,
                dimensions={
                    "replay": True,
                    "source_evaluation_run_id": source.source_run.evaluation_run_id,
                    "implementation_version": REPLAY_IMPLEMENTATION_VERSION,
                    "validator_count": len(validation_results),
                    "passed_count": passed,
                    "non_error_validator_count": non_error_total,
                    "critical_validator_count": critical_total,
                    "critical_failed_count": critical_failed,
                    "status_counts": dict(status_counts),
                    "severity_counts": dict(severity_counts),
                    "created_at": created_at.isoformat(),
                },
            )
        )
    return tuple(metrics)


def _regression_findings(
    comparison: RunComparisonView,
    policy: RegressionPolicy,
    definitions: Mapping[str, MetricDefinitionView],
) -> tuple[RegressionFindingView, ...]:
    rule_index = {
        _rule_key(rule.metric_name, rule.metric_definition_id): rule for rule in policy.rules
    }
    if comparison.compatibility_status != ComparisonStatus.COMPARABLE.value:
        return tuple(
            _not_comparable_finding(metric, "comparison is not compatible")
            for metric in comparison.metric_comparisons
        )
    findings: list[RegressionFindingView] = []
    for metric in comparison.metric_comparisons:
        rule = rule_index.get(_metric_key(metric))
        if rule is None:
            findings.append(_not_evaluated_finding(metric, "no policy rule for metric"))
            continue
        definition = (
            definitions.get(metric.metric_definition_id)
            if metric.metric_definition_id is not None
            else None
        )
        direction = _policy_direction(rule, definition)
        if direction is None:
            findings.append(_not_evaluated_finding(metric, "metric directionality is unavailable"))
            continue
        findings.append(_apply_regression_rule(metric, rule, direction))
    return tuple(findings)


def _apply_regression_rule(
    metric: MetricComparisonView,
    rule: RegressionPolicyRule,
    direction: MetricDirection,
) -> RegressionFindingView:
    if (
        metric.baseline_value is None
        or metric.candidate_value is None
        or metric.absolute_delta is None
    ):
        return _not_comparable_finding(metric, "metric value is missing")
    deterioration = (
        metric.baseline_value - metric.candidate_value
        if direction is MetricDirection.HIGHER_IS_BETTER
        else metric.candidate_value - metric.baseline_value
    )
    absolute_failed = deterioration > rule.absolute_tolerance
    relative_failed = False
    if rule.relative_tolerance_percent is not None and metric.relative_delta_percent is not None:
        relative_deterioration = (
            -metric.relative_delta_percent
            if direction is MetricDirection.HIGHER_IS_BETTER
            else metric.relative_delta_percent
        )
        relative_failed = relative_deterioration > rule.relative_tolerance_percent
    failed = absolute_failed or relative_failed
    return RegressionFindingView(
        metric_name=metric.name,
        metric_definition_id=metric.metric_definition_id,
        status=RegressionFindingStatus.FAILED.value
        if failed
        else RegressionFindingStatus.PASSED.value,
        severity=rule.severity,
        direction=direction.value,
        baseline_value=metric.baseline_value,
        candidate_value=metric.candidate_value,
        absolute_delta=metric.absolute_delta,
        relative_delta_percent=metric.relative_delta_percent,
        absolute_tolerance=rule.absolute_tolerance,
        relative_tolerance_percent=rule.relative_tolerance_percent,
        reason="deterioration exceeded policy tolerance" if failed else None,
        evidence=_metric_evidence(metric),
    )


def _item_replay_issues(item: ReplayItemSource) -> tuple[ReplayIssue, ...]:
    issues: list[ReplayIssue] = []
    if item.status not in {"succeeded", "skipped"}:
        issues.append(
            ReplayIssue(
                code="source_item_not_terminal_success",
                message="source evaluation item is not replayable",
                reference_type="evaluation_item",
                reference_id=item.evaluation_item_id,
            )
        )
    required_artifacts = {
        "raw_trace": item.evidence.raw_output_artifact_id,
        "normalized_trace": item.evidence.normalized_output_artifact_id,
    }
    artifacts_by_id = {artifact.artifact_id: artifact for artifact in item.artifacts}
    for role, artifact_id in required_artifacts.items():
        if artifact_id is None:
            issues.append(
                ReplayIssue(
                    code=f"missing_{role}_artifact_ref",
                    message=f"run is missing required {role} artifact reference",
                    reference_type="ocr_run",
                    reference_id=item.ocr_run_id,
                )
            )
            continue
        artifact = artifacts_by_id.get(artifact_id)
        if artifact is None:
            issues.append(
                ReplayIssue(
                    code=f"missing_{role}_artifact",
                    message=f"required {role} artifact is unavailable in the catalog",
                    reference_type="artifact",
                    reference_id=artifact_id,
                )
            )
            continue
        if artifact.kind != role:
            issues.append(
                ReplayIssue(
                    code="artifact_identity_mismatch",
                    message="artifact kind does not match the run reference",
                    reference_type="artifact",
                    reference_id=artifact.artifact_id,
                )
            )
        if not artifact.retained:
            issues.append(
                ReplayIssue(
                    code="artifact_retention_expired",
                    message="required artifact has expired under retention policy",
                    reference_type="artifact",
                    reference_id=artifact.artifact_id,
                )
            )
        if not _valid_sha256_ref(artifact.checksum):
            issues.append(
                ReplayIssue(
                    code="artifact_checksum_invalid",
                    message="artifact checksum is unavailable or malformed",
                    reference_type="artifact",
                    reference_id=artifact.artifact_id,
                )
            )
        if artifact.artifact_version <= 0:
            issues.append(
                ReplayIssue(
                    code="artifact_version_invalid",
                    message="artifact version is unavailable or invalid",
                    reference_type="artifact",
                    reference_id=artifact.artifact_id,
                )
            )
    return tuple(issues)


def _completeness_status(
    issues: Sequence[ReplayIssue], *, replayable_items: int
) -> ReplayCompletenessStatus:
    codes = {issue.code for issue in issues}
    if "missing_evaluation_items" in codes or "missing_validator_versions" in codes:
        return ReplayCompletenessStatus.INSUFFICIENT_EVIDENCE
    fatal_prefixes = (
        "unsupported_replay_mode",
        "source_not_succeeded",
        "missing_source_manifest",
        "dataset_version_not_frozen",
        "ground_truth_not_locked",
        "missing_metric_definition",
        "missing_pipeline_version",
        "unsupported_metric_formula",
        "validator_version_mismatch",
    )
    if any(code.startswith(fatal_prefixes) for code in codes):
        return ReplayCompletenessStatus.NOT_REPLAYABLE
    if issues:
        return ReplayCompletenessStatus.PARTIALLY_REPLAYABLE
    if replayable_items <= 0:
        return ReplayCompletenessStatus.INSUFFICIENT_EVIDENCE
    return ReplayCompletenessStatus.REPLAYABLE


def _not_comparable_finding(metric: MetricComparisonView, reason: str) -> RegressionFindingView:
    return RegressionFindingView(
        metric_name=metric.name,
        metric_definition_id=metric.metric_definition_id,
        status=RegressionFindingStatus.NOT_COMPARABLE.value,
        severity=None,
        direction=None,
        baseline_value=metric.baseline_value,
        candidate_value=metric.candidate_value,
        absolute_delta=metric.absolute_delta,
        relative_delta_percent=metric.relative_delta_percent,
        absolute_tolerance=None,
        relative_tolerance_percent=None,
        reason=reason,
        evidence=_metric_evidence(metric),
    )


def _not_evaluated_finding(metric: MetricComparisonView, reason: str) -> RegressionFindingView:
    return RegressionFindingView(
        metric_name=metric.name,
        metric_definition_id=metric.metric_definition_id,
        status=RegressionFindingStatus.NOT_EVALUATED.value,
        severity=None,
        direction=None,
        baseline_value=metric.baseline_value,
        candidate_value=metric.candidate_value,
        absolute_delta=metric.absolute_delta,
        relative_delta_percent=metric.relative_delta_percent,
        absolute_tolerance=None,
        relative_tolerance_percent=None,
        reason=reason,
        evidence=_metric_evidence(metric),
    )


def _metric_evidence(metric: MetricComparisonView) -> Mapping[str, object]:
    return {
        "baseline_metric_id": metric.baseline_metric_id,
        "candidate_metric_id": metric.candidate_metric_id,
        "dimensions": dict(metric.dimensions) if metric.dimensions is not None else None,
    }


def _policy_direction(
    rule: RegressionPolicyRule,
    definition: MetricDefinitionView | None,
) -> MetricDirection | None:
    direction = rule.direction
    if direction is None and definition is not None:
        configured = definition.config_schema.get("direction")
        direction = str(configured) if configured is not None else None
    if direction in {MetricDirection.HIGHER_IS_BETTER.value, MetricDirection.LOWER_IS_BETTER.value}:
        return MetricDirection(direction)
    return None


def _rule_key(metric_name: str, metric_definition_id: str | None) -> str:
    return f"{metric_definition_id or ''}|{metric_name}"


def _metric_key(metric: MetricComparisonView) -> str:
    return _rule_key(metric.name, metric.metric_definition_id)


def _issue_json(issue: object) -> Mapping[str, object]:
    if isinstance(issue, CompatibilityIssue):
        return {
            "code": issue.code,
            "message": issue.message,
            "baseline_value": issue.baseline_value,
            "candidate_value": issue.candidate_value,
        }
    return {"code": "unknown", "message": str(issue)}


def _eligibility_json(eligibility: ReplayEligibilityView) -> Mapping[str, object]:
    return {
        "status": eligibility.status,
        "mode": eligibility.mode,
        "replayable_item_count": eligibility.replayable_item_count,
        "skipped_item_count": eligibility.skipped_item_count,
        "issues": [
            {
                "code": issue.code,
                "message": issue.message,
                "reference_type": issue.reference_type,
                "reference_id": issue.reference_id,
            }
            for issue in eligibility.issues
        ],
    }


def _comparison_metric_config(config: Mapping[str, object]) -> object:
    if "metric_config" in config:
        return config["metric_config"]
    return dict(config)


def _percent(numerator: int, denominator: int) -> Decimal:
    if denominator == 0:
        return Decimal("0")
    return (Decimal(numerator) / Decimal(denominator) * Decimal("100")).quantize(
        Decimal("0.000001")
    )


def _valid_sha256_ref(value: str) -> bool:
    prefix = "sha256:"
    digest = value.removeprefix(prefix)
    return (
        value.startswith(prefix)
        and len(digest) == 64
        and all(char in "0123456789abcdefABCDEF" for char in digest)
    )


def _stable_id(prefix: str, *parts: str) -> str:
    digest = hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:32]
    return f"{prefix}_{digest}"


def _hash_json(value: object) -> str:
    return hashlib.sha256(_canonical_json(value).encode("utf-8")).hexdigest()


def _canonical_json(value: object) -> str:
    return json.dumps(_json_safe(value), sort_keys=True, separators=(",", ":"))


def _json_safe(value: object) -> object:
    if isinstance(value, Mapping):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, tuple | list):
        return [_json_safe(item) for item in value]
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if value is None or isinstance(value, str | int | float | bool):
        return value
    raise ReplayValidationError(f"value is not JSON serializable: {type(value).__name__}")


def _require_non_empty(field_name: str, value: str) -> None:
    if not value.strip():
        raise ReplayValidationError(f"{field_name} must not be empty")
