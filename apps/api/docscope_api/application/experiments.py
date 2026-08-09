"""P10 experiment and evaluation-run comparison foundation."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Protocol

from docscope_domain import ProjectId, ProjectScope, UserId


class ExperimentStatus(StrEnum):
    DRAFT = "draft"
    RUNNING = "running"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class EvaluationRunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELED = "canceled"


class ComparisonStatus(StrEnum):
    COMPARABLE = "comparable"
    NOT_COMPARABLE = "not_comparable"


class MetricComparisonStatus(StrEnum):
    COMPARABLE = "comparable"
    MISSING_BASELINE = "missing_baseline"
    MISSING_CANDIDATE = "missing_candidate"
    DUPLICATE_METRIC = "duplicate_metric"


class EvidenceComparisonStatus(StrEnum):
    UNCHANGED = "unchanged"
    CHANGED = "changed"
    MISSING_BASELINE = "missing_baseline"
    MISSING_CANDIDATE = "missing_candidate"


class ExperimentError(Exception):
    code = "EXPERIMENT_ERROR"


class ExperimentValidationError(ExperimentError):
    code = "VALIDATION_FAILED"


class ExperimentNotFoundError(ExperimentError):
    code = "NOT_FOUND"


class ExperimentConflictError(ExperimentError):
    code = "CONFLICT"


class ExperimentImmutableError(ExperimentError):
    code = "IMMUTABLE_RESOURCE"


@dataclass(frozen=True, slots=True)
class PipelineVersionRef:
    pipeline_version_id: str
    project_id: str
    name: str
    version_key: str
    engine_name: str
    engine_version: str
    prompt_version_id: str | None
    schema_version_id: str | None
    adapter_plugin_version_id: str | None
    code_version: str | None
    config: Mapping[str, object]
    created_at: datetime


@dataclass(frozen=True, slots=True)
class DatasetVersionRef:
    dataset_version_id: str
    project_id: str
    dataset_id: str
    version_key: str
    selection_hash: str
    document_count: int
    frozen_at: datetime


@dataclass(frozen=True, slots=True)
class GroundTruthSetRef:
    ground_truth_set_id: str
    project_id: str
    dataset_version_id: str
    version_key: str
    schema_version_id: str
    status: str
    locked_at: datetime | None


@dataclass(frozen=True, slots=True)
class MetricDefinitionRef:
    metric_definition_id: str
    project_id: str | None
    name: str
    version_key: str
    unit: str
    aggregation: str
    config_schema: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class ExperimentReferenceBundle:
    baseline_pipeline_version: PipelineVersionRef
    candidate_pipeline_versions: tuple[PipelineVersionRef, ...]
    dataset_version: DatasetVersionRef
    ground_truth_set: GroundTruthSetRef


@dataclass(frozen=True, slots=True)
class ExperimentCreateCommand:
    project_id: ProjectId
    name: str
    hypothesis: str | None
    baseline_pipeline_version_id: str
    candidate_pipeline_version_ids: tuple[str, ...]
    dataset_version_id: str
    ground_truth_set_id: str
    created_by_user_id: UserId


@dataclass(frozen=True, slots=True)
class EvaluationRunCreateCommand:
    project_id: ProjectId
    experiment_id: str
    run_key: str
    name: str
    pipeline_version_ids: tuple[str, ...]
    metric_definition_ids: tuple[str, ...]
    metric_config: Mapping[str, object]
    created_by_user_id: UserId


@dataclass(frozen=True, slots=True)
class ExperimentComparisonCommand:
    project_id: ProjectId
    baseline_evaluation_run_id: str
    candidate_evaluation_run_id: str


@dataclass(frozen=True, slots=True)
class ExperimentView:
    experiment_id: str
    organization_id: str
    project_id: str
    name: str
    hypothesis: str | None
    baseline_pipeline_version_id: str
    candidate_pipeline_version_ids: tuple[str, ...]
    dataset_version_id: str
    ground_truth_set_id: str
    status: str
    created_by_user_id: str
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class EvaluationRunView:
    evaluation_run_id: str
    organization_id: str
    project_id: str
    name: str
    experiment_id: str | None
    dataset_version_id: str
    ground_truth_set_id: str
    pipeline_version_ids: tuple[str, ...]
    metric_definition_ids: tuple[str, ...]
    metric_config: Mapping[str, object]
    status: str
    started_at: datetime | None
    completed_at: datetime | None
    created_by_user_id: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class MetricRecordView:
    metric_id: str
    name: str
    metric_definition_id: str | None
    value: Decimal
    unit: str
    dimensions: Mapping[str, object] | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class CompatibilityIssue:
    code: str
    message: str
    baseline_value: object | None = None
    candidate_value: object | None = None


@dataclass(frozen=True, slots=True)
class MetricComparisonView:
    name: str
    metric_definition_id: str | None
    unit: str
    status: str
    baseline_metric_id: str | None
    candidate_metric_id: str | None
    baseline_value: Decimal | None
    candidate_value: Decimal | None
    absolute_delta: Decimal | None
    relative_delta_percent: Decimal | None
    dimensions: Mapping[str, object] | None


@dataclass(frozen=True, slots=True)
class FieldComparisonView:
    document_id: str
    field_key: str
    status: str
    baseline_run_id: str | None
    candidate_run_id: str | None
    baseline_field_id: str | None
    candidate_field_id: str | None
    baseline_value: str | None
    candidate_value: str | None
    baseline_confidence: float | None
    candidate_confidence: float | None
    baseline_page_id: str | None
    candidate_page_id: str | None
    baseline_bbox_id: str | None
    candidate_bbox_id: str | None


@dataclass(frozen=True, slots=True)
class TableComparisonView:
    document_id: str
    table_key: str
    status: str
    baseline_run_id: str | None
    candidate_run_id: str | None
    baseline_table_id: str | None
    candidate_table_id: str | None
    baseline_row_count: int | None
    candidate_row_count: int | None
    baseline_column_count: int | None
    candidate_column_count: int | None
    baseline_cells_artifact_id: str | None
    candidate_cells_artifact_id: str | None


@dataclass(frozen=True, slots=True)
class RunComparisonView:
    project_id: str
    baseline_evaluation_run_id: str
    candidate_evaluation_run_id: str
    compatibility_status: str
    issues: tuple[CompatibilityIssue, ...]
    metric_comparisons: tuple[MetricComparisonView, ...]
    compared_at: datetime
    field_comparisons: tuple[FieldComparisonView, ...] = ()
    table_comparisons: tuple[TableComparisonView, ...] = ()


class ExperimentStore(Protocol):
    def project_scope(self, project_id: ProjectId) -> ProjectScope | None:
        """Return active project scope."""

    def experiment_reference_bundle(
        self,
        project_id: ProjectId,
        *,
        baseline_pipeline_version_id: str,
        candidate_pipeline_version_ids: Sequence[str],
        dataset_version_id: str,
        ground_truth_set_id: str,
    ) -> ExperimentReferenceBundle:
        """Validate and load immutable experiment references."""

    def metric_definitions_by_ids(
        self, project_id: ProjectId, metric_definition_ids: Sequence[str]
    ) -> tuple[MetricDefinitionRef, ...]:
        """Load metric definition versions available to a project."""

    def create_experiment(
        self,
        command: ExperimentCreateCommand,
        scope: ProjectScope,
        refs: ExperimentReferenceBundle,
        *,
        now: datetime,
    ) -> ExperimentView:
        """Persist an experiment."""

    def list_experiments(self, project_id: ProjectId) -> tuple[ExperimentView, ...]:
        """List experiments for a project."""

    def experiment(self, experiment_id: str) -> ExperimentView | None:
        """Load an experiment."""

    def create_evaluation_run(
        self,
        command: EvaluationRunCreateCommand,
        experiment: ExperimentView,
        metric_definitions: Sequence[MetricDefinitionRef],
        *,
        now: datetime,
    ) -> EvaluationRunView:
        """Persist or return an idempotent queued evaluation run shell."""

    def list_evaluation_runs(
        self, project_id: ProjectId, *, experiment_id: str | None = None
    ) -> tuple[EvaluationRunView, ...]:
        """List evaluation runs."""

    def evaluation_run(self, evaluation_run_id: str) -> EvaluationRunView | None:
        """Load an evaluation run."""

    def metrics_for_evaluation_run(
        self, project_id: ProjectId, evaluation_run_id: str
    ) -> tuple[MetricRecordView, ...]:
        """Load aggregate metrics associated with an evaluation run."""

    def evidence_comparisons_for_evaluation_runs(
        self,
        project_id: ProjectId,
        baseline_evaluation_run_id: str,
        candidate_evaluation_run_id: str,
    ) -> tuple[tuple[FieldComparisonView, ...], tuple[TableComparisonView, ...]]:
        """Load deterministic field and table comparison inputs when item links exist."""


class ExperimentService:
    def __init__(self, store: ExperimentStore) -> None:
        self._store = store

    def create_experiment(
        self, command: ExperimentCreateCommand, *, now: datetime | None = None
    ) -> ExperimentView:
        scope = self._require_scope(command.project_id)
        _require_non_empty("name", command.name)
        _require_non_empty("baseline_pipeline_version_id", command.baseline_pipeline_version_id)
        _require_non_empty("dataset_version_id", command.dataset_version_id)
        _require_non_empty("ground_truth_set_id", command.ground_truth_set_id)
        candidates = _unique_non_empty(
            "candidate_pipeline_version_ids", command.candidate_pipeline_version_ids
        )
        if command.baseline_pipeline_version_id in candidates:
            raise ExperimentValidationError(
                "baseline_pipeline_version_id cannot also be a candidate"
            )
        refs = self._store.experiment_reference_bundle(
            command.project_id,
            baseline_pipeline_version_id=command.baseline_pipeline_version_id,
            candidate_pipeline_version_ids=candidates,
            dataset_version_id=command.dataset_version_id,
            ground_truth_set_id=command.ground_truth_set_id,
        )
        return self._store.create_experiment(
            ExperimentCreateCommand(
                project_id=command.project_id,
                name=command.name.strip(),
                hypothesis=command.hypothesis.strip() if command.hypothesis else None,
                baseline_pipeline_version_id=command.baseline_pipeline_version_id,
                candidate_pipeline_version_ids=candidates,
                dataset_version_id=command.dataset_version_id,
                ground_truth_set_id=command.ground_truth_set_id,
                created_by_user_id=command.created_by_user_id,
            ),
            scope,
            refs,
            now=now or datetime.now(tz=UTC),
        )

    def list_experiments(self, project_id: ProjectId) -> tuple[ExperimentView, ...]:
        self._require_scope(project_id)
        return self._store.list_experiments(project_id)

    def experiment(self, experiment_id: str) -> ExperimentView:
        experiment = self._store.experiment(experiment_id)
        if experiment is None:
            raise ExperimentNotFoundError(f"experiment {experiment_id} was not found")
        return experiment

    def create_evaluation_run(
        self, command: EvaluationRunCreateCommand, *, now: datetime | None = None
    ) -> EvaluationRunView:
        self._require_scope(command.project_id)
        _require_non_empty("run_key", command.run_key)
        _require_non_empty("name", command.name)
        pipeline_version_ids = _unique_non_empty(
            "pipeline_version_ids", command.pipeline_version_ids
        )
        metric_definition_ids = _unique_non_empty(
            "metric_definition_ids", command.metric_definition_ids
        )
        experiment = self.experiment(command.experiment_id)
        if experiment.project_id != command.project_id.value:
            raise ExperimentNotFoundError(f"experiment {command.experiment_id} was not found")
        if experiment.status == ExperimentStatus.ARCHIVED.value:
            raise ExperimentImmutableError("archived experiments cannot create evaluation runs")
        allowed_pipeline_ids = {
            experiment.baseline_pipeline_version_id,
            *experiment.candidate_pipeline_version_ids,
        }
        invalid_pipeline_ids = sorted(set(pipeline_version_ids) - allowed_pipeline_ids)
        if invalid_pipeline_ids:
            raise ExperimentValidationError(
                "pipeline_version_ids must belong to the experiment: "
                + ", ".join(invalid_pipeline_ids)
            )
        metric_definitions = self._store.metric_definitions_by_ids(
            command.project_id,
            metric_definition_ids,
        )
        return self._store.create_evaluation_run(
            EvaluationRunCreateCommand(
                project_id=command.project_id,
                experiment_id=command.experiment_id,
                run_key=command.run_key.strip(),
                name=command.name.strip(),
                pipeline_version_ids=pipeline_version_ids,
                metric_definition_ids=metric_definition_ids,
                metric_config=_json_mapping(command.metric_config),
                created_by_user_id=command.created_by_user_id,
            ),
            experiment,
            metric_definitions,
            now=now or datetime.now(tz=UTC),
        )

    def list_evaluation_runs(
        self, project_id: ProjectId, *, experiment_id: str | None = None
    ) -> tuple[EvaluationRunView, ...]:
        self._require_scope(project_id)
        return self._store.list_evaluation_runs(project_id, experiment_id=experiment_id)

    def evaluation_run(self, evaluation_run_id: str) -> EvaluationRunView:
        run = self._store.evaluation_run(evaluation_run_id)
        if run is None:
            raise ExperimentNotFoundError(f"evaluation run {evaluation_run_id} was not found")
        return run

    def compare_evaluation_runs(
        self,
        command: ExperimentComparisonCommand,
        *,
        compared_at: datetime | None = None,
    ) -> RunComparisonView:
        self._require_scope(command.project_id)
        baseline_run = self.evaluation_run(command.baseline_evaluation_run_id)
        candidate_run = self.evaluation_run(command.candidate_evaluation_run_id)
        if (
            baseline_run.project_id != command.project_id.value
            or candidate_run.project_id != command.project_id.value
        ):
            raise ExperimentNotFoundError("evaluation run was not found in project scope")
        baseline_metrics = self._store.metrics_for_evaluation_run(
            command.project_id,
            command.baseline_evaluation_run_id,
        )
        candidate_metrics = self._store.metrics_for_evaluation_run(
            command.project_id,
            command.candidate_evaluation_run_id,
        )
        field_comparisons, table_comparisons = (
            self._store.evidence_comparisons_for_evaluation_runs(
                command.project_id,
                command.baseline_evaluation_run_id,
                command.candidate_evaluation_run_id,
            )
        )
        issues = _run_compatibility_issues(baseline_run, candidate_run)
        metric_comparisons, metric_issues = _compare_metrics(baseline_metrics, candidate_metrics)
        all_issues = (*issues, *metric_issues)
        status = (
            ComparisonStatus.COMPARABLE.value
            if not all_issues
            else ComparisonStatus.NOT_COMPARABLE.value
        )
        return RunComparisonView(
            project_id=command.project_id.value,
            baseline_evaluation_run_id=command.baseline_evaluation_run_id,
            candidate_evaluation_run_id=command.candidate_evaluation_run_id,
            compatibility_status=status,
            issues=all_issues,
            metric_comparisons=metric_comparisons,
            compared_at=compared_at or datetime.now(tz=UTC),
            field_comparisons=field_comparisons,
            table_comparisons=table_comparisons,
        )

    def _require_scope(self, project_id: ProjectId) -> ProjectScope:
        scope = self._store.project_scope(project_id)
        if scope is None:
            raise ExperimentNotFoundError(f"project {project_id.value} was not found")
        return scope


def evaluation_run_id(project_id: str, experiment_id: str, run_key: str) -> str:
    digest = hashlib.sha256(f"{project_id}|{experiment_id}|{run_key}".encode()).hexdigest()
    return f"evaluation_run_{digest[:24]}"


def evaluation_run_manifest_hash(
    command: EvaluationRunCreateCommand,
    experiment: ExperimentView,
    metric_definitions: Sequence[MetricDefinitionRef],
) -> str:
    return hashlib.sha256(
        _canonical_json(
            evaluation_run_manifest(command, experiment, metric_definitions)
        ).encode("utf-8")
    ).hexdigest()


def evaluation_run_manifest(
    command: EvaluationRunCreateCommand,
    experiment: ExperimentView,
    metric_definitions: Sequence[MetricDefinitionRef],
) -> Mapping[str, object]:
    return {
        "experiment_id": experiment.experiment_id,
        "project_id": command.project_id.value,
        "run_key": command.run_key,
        "dataset_version_id": experiment.dataset_version_id,
        "ground_truth_set_id": experiment.ground_truth_set_id,
        "pipeline_version_ids": list(command.pipeline_version_ids),
        "metric_definitions": [
            {
                "metric_definition_id": definition.metric_definition_id,
                "name": definition.name,
                "version_key": definition.version_key,
                "unit": definition.unit,
                "aggregation": definition.aggregation,
            }
            for definition in metric_definitions
        ],
        "metric_config": dict(command.metric_config),
    }


def _run_compatibility_issues(
    baseline_run: EvaluationRunView,
    candidate_run: EvaluationRunView,
) -> tuple[CompatibilityIssue, ...]:
    issues: list[CompatibilityIssue] = []
    if baseline_run.status != EvaluationRunStatus.SUCCEEDED.value:
        issues.append(
            CompatibilityIssue(
                code="baseline_not_succeeded",
                message="baseline evaluation run has not succeeded",
                baseline_value=baseline_run.status,
            )
        )
    if candidate_run.status != EvaluationRunStatus.SUCCEEDED.value:
        issues.append(
            CompatibilityIssue(
                code="candidate_not_succeeded",
                message="candidate evaluation run has not succeeded",
                candidate_value=candidate_run.status,
            )
        )
    _append_mismatch(
        issues,
        "dataset_version_mismatch",
        "evaluation runs use different dataset versions",
        baseline_run.dataset_version_id,
        candidate_run.dataset_version_id,
    )
    _append_mismatch(
        issues,
        "ground_truth_set_mismatch",
        "evaluation runs use different ground-truth sets",
        baseline_run.ground_truth_set_id,
        candidate_run.ground_truth_set_id,
    )
    _append_mismatch(
        issues,
        "metric_definition_mismatch",
        "evaluation runs use different metric definition versions",
        tuple(sorted(baseline_run.metric_definition_ids)),
        tuple(sorted(candidate_run.metric_definition_ids)),
    )
    _append_mismatch(
        issues,
        "metric_config_mismatch",
        "evaluation runs use different metric configuration",
        _comparison_metric_config(baseline_run.metric_config),
        _comparison_metric_config(candidate_run.metric_config),
    )
    return tuple(issues)


def _compare_metrics(
    baseline_metrics: Sequence[MetricRecordView],
    candidate_metrics: Sequence[MetricRecordView],
) -> tuple[tuple[MetricComparisonView, ...], tuple[CompatibilityIssue, ...]]:
    baseline_index, baseline_duplicate_keys = _metric_index(baseline_metrics)
    candidate_index, candidate_duplicate_keys = _metric_index(candidate_metrics)
    if not baseline_index and not candidate_index:
        return (
            (),
            (
                CompatibilityIssue(
                    code="no_metrics",
                    message="evaluation runs do not have aggregate metrics to compare",
                ),
            ),
        )
    issues = [
        CompatibilityIssue(
            code="duplicate_metric",
            message=f"metric appears more than once in an evaluation run: {key}",
        )
        for key in sorted(baseline_duplicate_keys | candidate_duplicate_keys)
    ]
    comparisons: list[MetricComparisonView] = []
    for key in sorted(set(baseline_index) | set(candidate_index)):
        baseline = baseline_index.get(key)
        candidate = candidate_index.get(key)
        if baseline is None:
            comparisons.append(_missing_metric_comparison(key, candidate, missing_baseline=True))
            issues.append(
                CompatibilityIssue(
                    code="missing_baseline_metric",
                    message=f"baseline evaluation run is missing metric {key}",
                )
            )
            continue
        if candidate is None:
            comparisons.append(_missing_metric_comparison(key, baseline, missing_baseline=False))
            issues.append(
                CompatibilityIssue(
                    code="missing_candidate_metric",
                    message=f"candidate evaluation run is missing metric {key}",
                )
            )
            continue
        absolute_delta = candidate.value - baseline.value
        relative_delta_percent = (
            (absolute_delta / baseline.value * Decimal("100")).quantize(Decimal("0.000001"))
            if baseline.value != Decimal("0")
            else None
        )
        comparisons.append(
            MetricComparisonView(
                name=baseline.name,
                metric_definition_id=baseline.metric_definition_id,
                unit=baseline.unit,
                status=MetricComparisonStatus.COMPARABLE.value,
                baseline_metric_id=baseline.metric_id,
                candidate_metric_id=candidate.metric_id,
                baseline_value=baseline.value,
                candidate_value=candidate.value,
                absolute_delta=absolute_delta,
                relative_delta_percent=relative_delta_percent,
                dimensions=baseline.dimensions,
            )
        )
    return tuple(comparisons), tuple(issues)


def _metric_index(
    metrics: Sequence[MetricRecordView],
) -> tuple[dict[str, MetricRecordView], set[str]]:
    index: dict[str, MetricRecordView] = {}
    duplicates: set[str] = set()
    for metric in metrics:
        key = _metric_key(metric.name, metric.metric_definition_id, metric.unit)
        if key in index:
            duplicates.add(key)
            continue
        index[key] = metric
    return index, duplicates


def _metric_key(name: str, metric_definition_id: str | None, unit: str) -> str:
    return f"{metric_definition_id or name}|{name}|{unit}"


def _missing_metric_comparison(
    key: str,
    metric: MetricRecordView | None,
    *,
    missing_baseline: bool,
) -> MetricComparisonView:
    name = metric.name if metric is not None else key
    metric_definition_id = metric.metric_definition_id if metric is not None else None
    unit = metric.unit if metric is not None else ""
    return MetricComparisonView(
        name=name,
        metric_definition_id=metric_definition_id,
        unit=unit,
        status=(
            MetricComparisonStatus.MISSING_BASELINE.value
            if missing_baseline
            else MetricComparisonStatus.MISSING_CANDIDATE.value
        ),
        baseline_metric_id=None if missing_baseline else metric.metric_id if metric else None,
        candidate_metric_id=metric.metric_id if missing_baseline and metric else None,
        baseline_value=None if missing_baseline else metric.value if metric else None,
        candidate_value=metric.value if missing_baseline and metric else None,
        absolute_delta=None,
        relative_delta_percent=None,
        dimensions=metric.dimensions if metric is not None else None,
    )


def _append_mismatch(
    issues: list[CompatibilityIssue],
    code: str,
    message: str,
    baseline_value: object,
    candidate_value: object,
) -> None:
    if baseline_value != candidate_value:
        issues.append(
            CompatibilityIssue(
                code=code,
                message=message,
                baseline_value=baseline_value,
                candidate_value=candidate_value,
            )
        )


def _comparison_metric_config(config: Mapping[str, object]) -> object:
    if "metric_config" in config:
        return config["metric_config"]
    return dict(config)


def _unique_non_empty(field_name: str, values: Sequence[str]) -> tuple[str, ...]:
    cleaned = tuple(value.strip() for value in values if value.strip())
    if not cleaned:
        raise ExperimentValidationError(f"{field_name} must not be empty")
    if len(set(cleaned)) != len(cleaned):
        raise ExperimentValidationError(f"{field_name} must not contain duplicates")
    return cleaned


def _require_non_empty(field_name: str, value: str) -> None:
    if not value.strip():
        raise ExperimentValidationError(f"{field_name} must not be empty")


def _json_mapping(value: Mapping[str, object]) -> Mapping[str, object]:
    encoded = _json_safe(value)
    if not isinstance(encoded, dict):
        raise ExperimentValidationError("metric_config must be a JSON object")
    return encoded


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
    raise ExperimentValidationError(f"value is not JSON serializable: {type(value).__name__}")
