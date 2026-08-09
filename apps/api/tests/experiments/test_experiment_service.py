from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from docscope_api.application.experiments import (
    DatasetVersionRef,
    EvaluationRunCreateCommand,
    EvaluationRunView,
    ExperimentComparisonCommand,
    ExperimentConflictError,
    ExperimentCreateCommand,
    ExperimentReferenceBundle,
    ExperimentService,
    ExperimentValidationError,
    ExperimentView,
    FieldComparisonView,
    GroundTruthSetRef,
    MetricDefinitionRef,
    MetricRecordView,
    PipelineVersionRef,
    TableComparisonView,
)
from docscope_domain import OrganizationId, ProjectId, ProjectScope, UserId

NOW = datetime(2026, 8, 9, 17, tzinfo=UTC)
PROJECT_ID = ProjectId("project_p10_unit")
SCOPE = ProjectScope(OrganizationId("org_p10_unit"), PROJECT_ID)


def test_create_experiment_requires_locked_matching_ground_truth_and_unique_pipelines() -> None:
    store = FakeExperimentStore()
    service = ExperimentService(store)

    with pytest.raises(ExperimentValidationError, match="cannot also be a candidate"):
        service.create_experiment(
            ExperimentCreateCommand(
                project_id=PROJECT_ID,
                name="Invoice model comparison",
                hypothesis=None,
                baseline_pipeline_version_id="pipeline_baseline",
                candidate_pipeline_version_ids=("pipeline_baseline",),
                dataset_version_id="dataset_version_1",
                ground_truth_set_id="ground_truth_set_1",
                created_by_user_id=UserId("user_p10_unit"),
            ),
            now=NOW,
        )

    store.ground_truth_status = "draft"
    with pytest.raises(ExperimentValidationError, match="locked"):
        service.create_experiment(_experiment_command(), now=NOW)

    store.ground_truth_status = "locked"
    created = service.create_experiment(_experiment_command(), now=NOW)

    assert created.status == "draft"
    assert created.candidate_pipeline_version_ids == ("pipeline_candidate",)


def test_evaluation_run_shell_is_idempotent_and_rejects_manifest_drift() -> None:
    store = FakeExperimentStore()
    service = ExperimentService(store)
    experiment = service.create_experiment(_experiment_command(), now=NOW)
    command = _run_command(experiment.experiment_id)

    first = service.create_evaluation_run(command, now=NOW)
    second = service.create_evaluation_run(command, now=NOW)

    assert second.evaluation_run_id == first.evaluation_run_id
    assert first.status == "queued"

    with pytest.raises(ExperimentConflictError, match="different manifest"):
        service.create_evaluation_run(
            EvaluationRunCreateCommand(
                project_id=PROJECT_ID,
                experiment_id=experiment.experiment_id,
                run_key=command.run_key,
                name=command.name,
                pipeline_version_ids=command.pipeline_version_ids,
                metric_definition_ids=command.metric_definition_ids,
                metric_config={"threshold": 90},
                created_by_user_id=command.created_by_user_id,
            ),
            now=NOW,
        )


def test_evaluation_run_pipeline_ids_must_belong_to_experiment() -> None:
    store = FakeExperimentStore()
    service = ExperimentService(store)
    experiment = service.create_experiment(_experiment_command(), now=NOW)

    with pytest.raises(ExperimentValidationError, match="must belong"):
        service.create_evaluation_run(
            EvaluationRunCreateCommand(
                project_id=PROJECT_ID,
                experiment_id=experiment.experiment_id,
                run_key="bad",
                name="Bad run",
                pipeline_version_ids=("pipeline_outside",),
                metric_definition_ids=("metric_pass_rate_v1",),
                metric_config={},
                created_by_user_id=UserId("user_p10_unit"),
            ),
            now=NOW,
        )


def test_compare_succeeded_runs_returns_metric_deltas_without_declaring_winner() -> None:
    store = FakeExperimentStore()
    baseline = _evaluation_run(
        "evaluation_baseline",
        pipeline_version_ids=("pipeline_baseline",),
        status="succeeded",
    )
    candidate = _evaluation_run(
        "evaluation_candidate",
        pipeline_version_ids=("pipeline_candidate",),
        status="succeeded",
    )
    store.runs[baseline.evaluation_run_id] = baseline
    store.runs[candidate.evaluation_run_id] = candidate
    store.metrics[baseline.evaluation_run_id] = (_metric("metric_baseline", Decimal("95.000000")),)
    store.metrics[candidate.evaluation_run_id] = (
        _metric("metric_candidate", Decimal("97.500000")),
    )

    comparison = ExperimentService(store).compare_evaluation_runs(
        command=store.comparison_command(
            baseline.evaluation_run_id,
            candidate.evaluation_run_id,
        ),
        compared_at=NOW,
    )

    assert comparison.compatibility_status == "comparable"
    assert comparison.issues == ()
    assert comparison.metric_comparisons[0].absolute_delta == Decimal("2.500000")
    assert comparison.metric_comparisons[0].relative_delta_percent == Decimal("2.631579")
    assert comparison.field_comparisons[0].status == "changed"


def test_compare_runs_reports_incompatible_context() -> None:
    store = FakeExperimentStore()
    baseline = _evaluation_run(
        "evaluation_baseline",
        pipeline_version_ids=("pipeline_baseline",),
        status="queued",
    )
    candidate = _evaluation_run(
        "evaluation_candidate",
        pipeline_version_ids=("pipeline_candidate",),
        dataset_version_id="dataset_version_other",
        status="succeeded",
    )
    store.runs[baseline.evaluation_run_id] = baseline
    store.runs[candidate.evaluation_run_id] = candidate

    comparison = ExperimentService(store).compare_evaluation_runs(
        command=store.comparison_command(
            baseline.evaluation_run_id,
            candidate.evaluation_run_id,
        ),
        compared_at=NOW,
    )

    assert comparison.compatibility_status == "not_comparable"
    assert {issue.code for issue in comparison.issues} >= {
        "baseline_not_succeeded",
        "dataset_version_mismatch",
        "no_metrics",
    }


class FakeExperimentStore:
    def __init__(self) -> None:
        self.ground_truth_status = "locked"
        self.experiments: dict[str, ExperimentView] = {}
        self.runs: dict[str, EvaluationRunView] = {}
        self.metrics: dict[str, tuple[MetricRecordView, ...]] = {}
        self.field_comparisons: tuple[FieldComparisonView, ...] = (
            FieldComparisonView(
                document_id="document_1",
                field_key="invoice_number",
                status="changed",
                baseline_run_id="run_baseline",
                candidate_run_id="run_candidate",
                baseline_field_id="field_baseline",
                candidate_field_id="field_candidate",
                baseline_value="INV-001",
                candidate_value="INV-002",
                baseline_confidence=0.90,
                candidate_confidence=0.95,
                baseline_page_id="page_1",
                candidate_page_id="page_1",
                baseline_bbox_id=None,
                candidate_bbox_id=None,
            ),
        )
        self.table_comparisons: tuple[TableComparisonView, ...] = ()
        self._run_hashes: dict[str, str] = {}

    def project_scope(self, project_id: ProjectId) -> ProjectScope | None:
        return SCOPE if project_id == PROJECT_ID else None

    def experiment_reference_bundle(
        self,
        project_id: ProjectId,
        *,
        baseline_pipeline_version_id: str,
        candidate_pipeline_version_ids: Sequence[str],
        dataset_version_id: str,
        ground_truth_set_id: str,
    ) -> ExperimentReferenceBundle:
        if self.ground_truth_status != "locked":
            raise ExperimentValidationError("ground_truth_set_id must reference a locked set")
        return ExperimentReferenceBundle(
            baseline_pipeline_version=_pipeline_version(baseline_pipeline_version_id),
            candidate_pipeline_versions=tuple(
                _pipeline_version(pipeline_id) for pipeline_id in candidate_pipeline_version_ids
            ),
            dataset_version=DatasetVersionRef(
                dataset_version_id=dataset_version_id,
                project_id=project_id.value,
                dataset_id="dataset_1",
                version_key="v1",
                selection_hash="sha256:selection",
                document_count=2,
                frozen_at=NOW,
            ),
            ground_truth_set=GroundTruthSetRef(
                ground_truth_set_id=ground_truth_set_id,
                project_id=project_id.value,
                dataset_version_id=dataset_version_id,
                version_key="labels-v1",
                schema_version_id="schema_version_1",
                status="locked",
                locked_at=NOW,
            ),
        )

    def metric_definitions_by_ids(
        self, project_id: ProjectId, metric_definition_ids: Sequence[str]
    ) -> tuple[MetricDefinitionRef, ...]:
        if any(metric_id != "metric_pass_rate_v1" for metric_id in metric_definition_ids):
            raise ExperimentValidationError("metric definitions are not available to project")
        return tuple(_metric_definition(metric_id) for metric_id in metric_definition_ids)

    def create_experiment(
        self,
        command: ExperimentCreateCommand,
        scope: ProjectScope,
        refs: ExperimentReferenceBundle,
        *,
        now: datetime,
    ) -> ExperimentView:
        experiment = ExperimentView(
            experiment_id="experiment_p10_unit",
            organization_id=scope.organization_id.value,
            project_id=scope.project_id.value,
            name=command.name,
            hypothesis=command.hypothesis,
            baseline_pipeline_version_id=refs.baseline_pipeline_version.pipeline_version_id,
            candidate_pipeline_version_ids=tuple(
                ref.pipeline_version_id for ref in refs.candidate_pipeline_versions
            ),
            dataset_version_id=refs.dataset_version.dataset_version_id,
            ground_truth_set_id=refs.ground_truth_set.ground_truth_set_id,
            status="draft",
            created_by_user_id=command.created_by_user_id.value,
            created_at=now,
            updated_at=now,
        )
        self.experiments[experiment.experiment_id] = experiment
        return experiment

    def list_experiments(self, project_id: ProjectId) -> tuple[ExperimentView, ...]:
        return tuple(self.experiments.values())

    def experiment(self, experiment_id: str) -> ExperimentView | None:
        return self.experiments.get(experiment_id)

    def create_evaluation_run(
        self,
        command: EvaluationRunCreateCommand,
        experiment: ExperimentView,
        metric_definitions: Sequence[MetricDefinitionRef],
        *,
        now: datetime,
    ) -> EvaluationRunView:
        from docscope_api.application.experiments import (
            evaluation_run_id,
            evaluation_run_manifest_hash,
        )

        run_id = evaluation_run_id(command.project_id.value, command.experiment_id, command.run_key)
        manifest_hash = evaluation_run_manifest_hash(command, experiment, metric_definitions)
        if run_id in self.runs:
            if self._run_hashes[run_id] != manifest_hash:
                raise ExperimentConflictError(
                    "run_key already exists for this experiment with a different manifest"
                )
            return self.runs[run_id]
        run = _evaluation_run(
            run_id,
            pipeline_version_ids=command.pipeline_version_ids,
            metric_config={"manifest_hash": manifest_hash, "metric_config": command.metric_config},
            status="queued",
            experiment_id=experiment.experiment_id,
        )
        self.runs[run_id] = run
        self._run_hashes[run_id] = manifest_hash
        return run

    def list_evaluation_runs(
        self, project_id: ProjectId, *, experiment_id: str | None = None
    ) -> tuple[EvaluationRunView, ...]:
        return tuple(
            run
            for run in self.runs.values()
            if experiment_id is None or run.experiment_id == experiment_id
        )

    def evaluation_run(self, evaluation_run_id: str) -> EvaluationRunView | None:
        return self.runs.get(evaluation_run_id)

    def metrics_for_evaluation_run(
        self, project_id: ProjectId, evaluation_run_id: str
    ) -> tuple[MetricRecordView, ...]:
        return self.metrics.get(evaluation_run_id, ())

    def evidence_comparisons_for_evaluation_runs(
        self,
        project_id: ProjectId,
        baseline_evaluation_run_id: str,
        candidate_evaluation_run_id: str,
    ) -> tuple[tuple[FieldComparisonView, ...], tuple[TableComparisonView, ...]]:
        return self.field_comparisons, self.table_comparisons

    def comparison_command(
        self, baseline_id: str, candidate_id: str
    ) -> ExperimentComparisonCommand:
        return ExperimentComparisonCommand(
            project_id=PROJECT_ID,
            baseline_evaluation_run_id=baseline_id,
            candidate_evaluation_run_id=candidate_id,
        )


def _experiment_command() -> ExperimentCreateCommand:
    return ExperimentCreateCommand(
        project_id=PROJECT_ID,
        name="Invoice model comparison",
        hypothesis="Candidate OCR should improve pass rate.",
        baseline_pipeline_version_id="pipeline_baseline",
        candidate_pipeline_version_ids=("pipeline_candidate",),
        dataset_version_id="dataset_version_1",
        ground_truth_set_id="ground_truth_set_1",
        created_by_user_id=UserId("user_p10_unit"),
    )


def _run_command(experiment_id: str) -> EvaluationRunCreateCommand:
    return EvaluationRunCreateCommand(
        project_id=PROJECT_ID,
        experiment_id=experiment_id,
        run_key="baseline-vs-candidate",
        name="Baseline comparison shell",
        pipeline_version_ids=("pipeline_baseline", "pipeline_candidate"),
        metric_definition_ids=("metric_pass_rate_v1",),
        metric_config={"threshold": 95},
        created_by_user_id=UserId("user_p10_unit"),
    )


def _pipeline_version(pipeline_version_id: str) -> PipelineVersionRef:
    return PipelineVersionRef(
        pipeline_version_id=pipeline_version_id,
        project_id=PROJECT_ID.value,
        name=pipeline_version_id,
        version_key="v1",
        engine_name="external",
        engine_version="2026.08",
        prompt_version_id=None,
        schema_version_id=None,
        adapter_plugin_version_id=None,
        code_version="commit_sha",
        config={},
        created_at=NOW,
    )


def _metric_definition(metric_definition_id: str) -> MetricDefinitionRef:
    return MetricDefinitionRef(
        metric_definition_id=metric_definition_id,
        project_id=PROJECT_ID.value,
        name="validator_pass_rate",
        version_key="v1",
        unit="percent",
        aggregation="document_weighted",
        config_schema={},
    )


def _evaluation_run(
    evaluation_run_id: str,
    *,
    pipeline_version_ids: tuple[str, ...],
    metric_config: dict[str, object] | None = None,
    dataset_version_id: str = "dataset_version_1",
    status: str = "succeeded",
    experiment_id: str | None = "experiment_p10_unit",
) -> EvaluationRunView:
    return EvaluationRunView(
        evaluation_run_id=evaluation_run_id,
        organization_id=SCOPE.organization_id.value,
        project_id=PROJECT_ID.value,
        name=evaluation_run_id,
        experiment_id=experiment_id,
        dataset_version_id=dataset_version_id,
        ground_truth_set_id="ground_truth_set_1",
        pipeline_version_ids=pipeline_version_ids,
        metric_definition_ids=("metric_pass_rate_v1",),
        metric_config=metric_config or {"metric_config": {"threshold": 95}},
        status=status,
        started_at=NOW,
        completed_at=NOW,
        created_by_user_id="user_p10_unit",
        created_at=NOW,
    )


def _metric(metric_id: str, value: Decimal) -> MetricRecordView:
    return MetricRecordView(
        metric_id=metric_id,
        name="validator_pass_rate",
        metric_definition_id="metric_pass_rate_v1",
        value=value,
        unit="percent",
        dimensions={"document_count": 2},
        created_at=NOW,
    )
