"""SQL persistence for P10 experiments and evaluation-run comparison."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy.engine import Connection, RowMapping

from docscope_api.application.experiments import (
    DatasetVersionRef,
    EvaluationRunCreateCommand,
    EvaluationRunView,
    EvidenceComparisonStatus,
    ExperimentConflictError,
    ExperimentCreateCommand,
    ExperimentNotFoundError,
    ExperimentReferenceBundle,
    ExperimentStatus,
    ExperimentValidationError,
    ExperimentView,
    FieldComparisonView,
    GroundTruthSetRef,
    MetricDefinitionRef,
    MetricRecordView,
    PipelineVersionRef,
    TableComparisonView,
    evaluation_run_id,
    evaluation_run_manifest,
    evaluation_run_manifest_hash,
)
from docscope_api.infrastructure.database.schema import (
    dataset_versions,
    evaluation_items,
    evaluation_runs,
    experiments,
    extracted_fields,
    ground_truth_sets,
    metric_definitions,
    metrics,
    ocr_runs,
    pipeline_versions,
    projects,
    tables,
)
from docscope_domain import OrganizationId, ProjectId, ProjectScope


class SqlExperimentStore:
    """Persists experiment metadata and compares aggregate evaluation metrics."""

    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def project_scope(self, project_id: ProjectId) -> ProjectScope | None:
        row = (
            self._connection.execute(
                sa.select(projects.c.organization_id, projects.c.id).where(
                    projects.c.id == project_id.value,
                    projects.c.archived_at.is_(None),
                )
            )
            .mappings()
            .first()
        )
        if row is None:
            return None
        return ProjectScope(
            organization_id=OrganizationId(str(row["organization_id"])),
            project_id=ProjectId(str(row["id"])),
        )

    def experiment_reference_bundle(
        self,
        project_id: ProjectId,
        *,
        baseline_pipeline_version_id: str,
        candidate_pipeline_version_ids: Sequence[str],
        dataset_version_id: str,
        ground_truth_set_id: str,
    ) -> ExperimentReferenceBundle:
        pipeline_rows = self._pipeline_versions(
            project_id,
            (baseline_pipeline_version_id, *candidate_pipeline_version_ids),
        )
        pipeline_by_id = {str(row["id"]): _pipeline_version(row) for row in pipeline_rows}
        missing_pipeline_ids = sorted(
            set((baseline_pipeline_version_id, *candidate_pipeline_version_ids))
            - set(pipeline_by_id)
        )
        if missing_pipeline_ids:
            raise ExperimentValidationError(
                "pipeline versions are not in project scope: " + ", ".join(missing_pipeline_ids)
            )
        dataset_version = self._dataset_version(project_id, dataset_version_id)
        if dataset_version is None:
            raise ExperimentValidationError("dataset_version_id does not exist in project scope")
        ground_truth_set = self._ground_truth_set(project_id, ground_truth_set_id)
        if ground_truth_set is None:
            raise ExperimentValidationError("ground_truth_set_id does not exist in project scope")
        if ground_truth_set.dataset_version_id != dataset_version.dataset_version_id:
            raise ExperimentValidationError(
                "ground_truth_set_id must belong to dataset_version_id"
            )
        if ground_truth_set.status != "locked":
            raise ExperimentValidationError("ground_truth_set_id must reference a locked set")
        return ExperimentReferenceBundle(
            baseline_pipeline_version=pipeline_by_id[baseline_pipeline_version_id],
            candidate_pipeline_versions=tuple(
                pipeline_by_id[pipeline_id] for pipeline_id in candidate_pipeline_version_ids
            ),
            dataset_version=dataset_version,
            ground_truth_set=ground_truth_set,
        )

    def metric_definitions_by_ids(
        self, project_id: ProjectId, metric_definition_ids: Sequence[str]
    ) -> tuple[MetricDefinitionRef, ...]:
        rows = (
            self._connection.execute(
                sa.select(metric_definitions)
                .where(
                    metric_definitions.c.id.in_(tuple(metric_definition_ids)),
                    sa.or_(
                        metric_definitions.c.project_id == project_id.value,
                        metric_definitions.c.project_id.is_(None),
                    ),
                )
                .order_by(metric_definitions.c.name.asc(), metric_definitions.c.version_key.asc())
            )
            .mappings()
            .all()
        )
        by_id = {str(row["id"]): _metric_definition(row) for row in rows}
        missing = sorted(set(metric_definition_ids) - set(by_id))
        if missing:
            raise ExperimentValidationError(
                "metric definitions are not available to project: " + ", ".join(missing)
            )
        return tuple(by_id[metric_id] for metric_id in metric_definition_ids)

    def create_experiment(
        self,
        command: ExperimentCreateCommand,
        scope: ProjectScope,
        refs: ExperimentReferenceBundle,
        *,
        now: datetime,
    ) -> ExperimentView:
        experiment_id = f"experiment_{uuid.uuid4().hex[:24]}"
        self._connection.execute(
            experiments.insert().values(
                id=experiment_id,
                organization_id=scope.organization_id.value,
                project_id=scope.project_id.value,
                name=command.name,
                hypothesis=command.hypothesis,
                baseline_pipeline_version_id=refs.baseline_pipeline_version.pipeline_version_id,
                candidate_pipeline_version_ids_json=[
                    ref.pipeline_version_id for ref in refs.candidate_pipeline_versions
                ],
                dataset_version_id=refs.dataset_version.dataset_version_id,
                ground_truth_set_id=refs.ground_truth_set.ground_truth_set_id,
                status=ExperimentStatus.DRAFT.value,
                created_by_user_id=command.created_by_user_id.value,
                created_at=now,
                updated_at=now,
            )
        )
        created = self.experiment(experiment_id)
        if created is None:
            raise ExperimentNotFoundError("created experiment was not found")
        return created

    def list_experiments(self, project_id: ProjectId) -> tuple[ExperimentView, ...]:
        rows = (
            self._connection.execute(
                sa.select(experiments)
                .where(experiments.c.project_id == project_id.value)
                .order_by(experiments.c.created_at.desc(), experiments.c.id.asc())
            )
            .mappings()
            .all()
        )
        return tuple(_experiment(row) for row in rows)

    def experiment(self, experiment_id: str) -> ExperimentView | None:
        row = (
            self._connection.execute(
                sa.select(experiments).where(experiments.c.id == experiment_id)
            )
            .mappings()
            .first()
        )
        return _experiment(row) if row is not None else None

    def create_evaluation_run(
        self,
        command: EvaluationRunCreateCommand,
        experiment: ExperimentView,
        metric_definitions: Sequence[MetricDefinitionRef],
        *,
        now: datetime,
    ) -> EvaluationRunView:
        run_id = evaluation_run_id(
            command.project_id.value,
            command.experiment_id,
            command.run_key,
        )
        manifest = evaluation_run_manifest(command, experiment, metric_definitions)
        manifest_hash = evaluation_run_manifest_hash(command, experiment, metric_definitions)
        existing = self.evaluation_run(run_id)
        if existing is not None:
            existing_hash = str(existing.metric_config.get("manifest_hash", ""))
            if existing_hash == manifest_hash:
                return existing
            raise ExperimentConflictError(
                "run_key already exists for this experiment with a different manifest"
            )
        self._connection.execute(
            evaluation_runs.insert().values(
                id=run_id,
                organization_id=experiment.organization_id,
                project_id=experiment.project_id,
                name=command.name,
                experiment_id=command.experiment_id,
                dataset_version_id=experiment.dataset_version_id,
                ground_truth_set_id=experiment.ground_truth_set_id,
                pipeline_versions_json={
                    "pipeline_version_ids": list(command.pipeline_version_ids),
                },
                metric_definition_version_ids_json=list(command.metric_definition_ids),
                metric_config_json={
                    "run_key": command.run_key,
                    "manifest_hash": manifest_hash,
                    "manifest": dict(manifest),
                    "metric_config": dict(command.metric_config),
                },
                status="queued",
                started_at=None,
                completed_at=None,
                created_by_user_id=command.created_by_user_id.value,
                created_at=now,
            )
        )
        created = self.evaluation_run(run_id)
        if created is None:
            raise ExperimentNotFoundError("created evaluation run was not found")
        return created

    def list_evaluation_runs(
        self, project_id: ProjectId, *, experiment_id: str | None = None
    ) -> tuple[EvaluationRunView, ...]:
        query = sa.select(evaluation_runs).where(evaluation_runs.c.project_id == project_id.value)
        if experiment_id is not None:
            query = query.where(evaluation_runs.c.experiment_id == experiment_id)
        rows = (
            self._connection.execute(
                query.order_by(evaluation_runs.c.created_at.desc(), evaluation_runs.c.id.asc())
            )
            .mappings()
            .all()
        )
        return tuple(_evaluation_run(row) for row in rows)

    def evaluation_run(self, evaluation_run_id: str) -> EvaluationRunView | None:
        row = (
            self._connection.execute(
                sa.select(evaluation_runs).where(evaluation_runs.c.id == evaluation_run_id)
            )
            .mappings()
            .first()
        )
        return _evaluation_run(row) if row is not None else None

    def metrics_for_evaluation_run(
        self, project_id: ProjectId, evaluation_run_id: str
    ) -> tuple[MetricRecordView, ...]:
        rows = (
            self._connection.execute(
                sa.select(metrics)
                .where(
                    metrics.c.project_id == project_id.value,
                    metrics.c.evaluation_run_id == evaluation_run_id,
                )
                .order_by(metrics.c.name.asc(), metrics.c.id.asc())
            )
            .mappings()
            .all()
        )
        return tuple(_metric(row) for row in rows)

    def evidence_comparisons_for_evaluation_runs(
        self,
        project_id: ProjectId,
        baseline_evaluation_run_id: str,
        candidate_evaluation_run_id: str,
    ) -> tuple[tuple[FieldComparisonView, ...], tuple[TableComparisonView, ...]]:
        item_pairs = self._evaluation_item_pairs(
            project_id,
            baseline_evaluation_run_id,
            candidate_evaluation_run_id,
        )
        if not item_pairs:
            return (), ()
        baseline_run_ids = tuple(pair["baseline_run_id"] for pair in item_pairs)
        candidate_run_ids = tuple(pair["candidate_run_id"] for pair in item_pairs)
        baseline_fields = self._field_rows(project_id, baseline_run_ids)
        candidate_fields = self._field_rows(project_id, candidate_run_ids)
        baseline_tables = self._table_rows(project_id, baseline_run_ids)
        candidate_tables = self._table_rows(project_id, candidate_run_ids)
        return (
            _field_comparisons(baseline_fields, candidate_fields),
            _table_comparisons(baseline_tables, candidate_tables),
        )

    def _pipeline_versions(
        self, project_id: ProjectId, pipeline_version_ids: Sequence[str]
    ) -> tuple[RowMapping, ...]:
        rows = (
            self._connection.execute(
                sa.select(pipeline_versions).where(
                    pipeline_versions.c.project_id == project_id.value,
                    pipeline_versions.c.id.in_(tuple(pipeline_version_ids)),
                )
            )
            .mappings()
            .all()
        )
        return tuple(rows)

    def _dataset_version(
        self, project_id: ProjectId, dataset_version_id: str
    ) -> DatasetVersionRef | None:
        row = (
            self._connection.execute(
                sa.select(dataset_versions).where(
                    dataset_versions.c.id == dataset_version_id,
                    dataset_versions.c.project_id == project_id.value,
                )
            )
            .mappings()
            .first()
        )
        return _dataset_version(row) if row is not None else None

    def _ground_truth_set(
        self, project_id: ProjectId, ground_truth_set_id: str
    ) -> GroundTruthSetRef | None:
        row = (
            self._connection.execute(
                sa.select(ground_truth_sets).where(
                    ground_truth_sets.c.id == ground_truth_set_id,
                    ground_truth_sets.c.project_id == project_id.value,
                )
            )
            .mappings()
            .first()
        )
        return _ground_truth_set(row) if row is not None else None

    def _evaluation_item_pairs(
        self,
        project_id: ProjectId,
        baseline_evaluation_run_id: str,
        candidate_evaluation_run_id: str,
    ) -> tuple[dict[str, str], ...]:
        baseline_rows = (
            self._connection.execute(
                sa.select(evaluation_items.c.document_id, evaluation_items.c.ocr_run_id)
                .where(
                    evaluation_items.c.project_id == project_id.value,
                    evaluation_items.c.evaluation_run_id == baseline_evaluation_run_id,
                )
                .order_by(evaluation_items.c.document_id.asc())
            )
            .mappings()
            .all()
        )
        candidate_rows = (
            self._connection.execute(
                sa.select(evaluation_items.c.document_id, evaluation_items.c.ocr_run_id)
                .where(
                    evaluation_items.c.project_id == project_id.value,
                    evaluation_items.c.evaluation_run_id == candidate_evaluation_run_id,
                )
                .order_by(evaluation_items.c.document_id.asc())
            )
            .mappings()
            .all()
        )
        baseline_by_document = {
            str(row["document_id"]): str(row["ocr_run_id"]) for row in baseline_rows
        }
        candidate_by_document = {
            str(row["document_id"]): str(row["ocr_run_id"]) for row in candidate_rows
        }
        return tuple(
            {
                "document_id": document_id,
                "baseline_run_id": baseline_by_document[document_id],
                "candidate_run_id": candidate_by_document[document_id],
            }
            for document_id in sorted(set(baseline_by_document) & set(candidate_by_document))
        )

    def _field_rows(
        self, project_id: ProjectId, run_ids: Sequence[str]
    ) -> tuple[RowMapping, ...]:
        rows = (
            self._connection.execute(
                sa.select(extracted_fields)
                .where(
                    extracted_fields.c.project_id == project_id.value,
                    extracted_fields.c.ocr_run_id.in_(tuple(run_ids)),
                )
                .order_by(
                    extracted_fields.c.document_id.asc(),
                    extracted_fields.c.field_key.asc(),
                    extracted_fields.c.id.asc(),
                )
            )
            .mappings()
            .all()
        )
        return tuple(rows)

    def _table_rows(
        self, project_id: ProjectId, run_ids: Sequence[str]
    ) -> tuple[RowMapping, ...]:
        rows = (
            self._connection.execute(
                sa.select(tables, ocr_runs.c.document_id.label("document_id"))
                .join(ocr_runs, ocr_runs.c.id == tables.c.ocr_run_id)
                .where(
                    tables.c.project_id == project_id.value,
                    tables.c.ocr_run_id.in_(tuple(run_ids)),
                )
                .order_by(
                    ocr_runs.c.document_id.asc(),
                    tables.c.page_id.asc(),
                    tables.c.label.asc(),
                    tables.c.id.asc(),
                )
            )
            .mappings()
            .all()
        )
        return tuple(rows)


def _pipeline_version(row: RowMapping) -> PipelineVersionRef:
    return PipelineVersionRef(
        pipeline_version_id=str(row["id"]),
        project_id=str(row["project_id"]),
        name=str(row["name"]),
        version_key=str(row["version_key"]),
        engine_name=str(row["engine_name"]),
        engine_version=str(row["engine_version"]),
        prompt_version_id=_optional_str(row["prompt_version_id"]),
        schema_version_id=_optional_str(row["schema_version_id"]),
        adapter_plugin_version_id=_optional_str(row["adapter_plugin_version_id"]),
        code_version=_optional_str(row["code_version"]),
        config=dict(row["config_json"]),
        created_at=_datetime(row["created_at"]),
    )


def _dataset_version(row: RowMapping) -> DatasetVersionRef:
    return DatasetVersionRef(
        dataset_version_id=str(row["id"]),
        project_id=str(row["project_id"]),
        dataset_id=str(row["dataset_id"]),
        version_key=str(row["version_key"]),
        selection_hash=str(row["selection_hash"]),
        document_count=int(row["document_count"]),
        frozen_at=_datetime(row["frozen_at"]),
    )


def _ground_truth_set(row: RowMapping) -> GroundTruthSetRef:
    return GroundTruthSetRef(
        ground_truth_set_id=str(row["id"]),
        project_id=str(row["project_id"]),
        dataset_version_id=str(row["dataset_version_id"]),
        version_key=str(row["version_key"]),
        schema_version_id=str(row["schema_version_id"]),
        status=str(row["status"]),
        locked_at=_optional_datetime(row["locked_at"]),
    )


def _metric_definition(row: RowMapping) -> MetricDefinitionRef:
    return MetricDefinitionRef(
        metric_definition_id=str(row["id"]),
        project_id=_optional_str(row["project_id"]),
        name=str(row["name"]),
        version_key=str(row["version_key"]),
        unit=str(row["unit"]),
        aggregation=str(row["aggregation"]),
        config_schema=dict(row["config_schema_json"]),
    )


def _experiment(row: RowMapping) -> ExperimentView:
    return ExperimentView(
        experiment_id=str(row["id"]),
        organization_id=str(row["organization_id"]),
        project_id=str(row["project_id"]),
        name=str(row["name"]),
        hypothesis=_optional_str(row["hypothesis"]),
        baseline_pipeline_version_id=str(row["baseline_pipeline_version_id"]),
        candidate_pipeline_version_ids=_json_id_tuple(row["candidate_pipeline_version_ids_json"]),
        dataset_version_id=str(row["dataset_version_id"]),
        ground_truth_set_id=str(row["ground_truth_set_id"]),
        status=str(row["status"]),
        created_by_user_id=str(row["created_by_user_id"]),
        created_at=_datetime(row["created_at"]),
        updated_at=_datetime(row["updated_at"]),
    )


def _evaluation_run(row: RowMapping) -> EvaluationRunView:
    return EvaluationRunView(
        evaluation_run_id=str(row["id"]),
        organization_id=str(row["organization_id"]),
        project_id=str(row["project_id"]),
        name=str(row["name"]),
        experiment_id=_optional_str(row["experiment_id"]),
        dataset_version_id=str(row["dataset_version_id"]),
        ground_truth_set_id=str(row["ground_truth_set_id"]),
        pipeline_version_ids=_pipeline_ids(row["pipeline_versions_json"]),
        metric_definition_ids=_json_id_tuple(row["metric_definition_version_ids_json"]),
        metric_config=dict(row["metric_config_json"]),
        status=str(row["status"]),
        started_at=_optional_datetime(row["started_at"]),
        completed_at=_optional_datetime(row["completed_at"]),
        created_by_user_id=str(row["created_by_user_id"]),
        created_at=_datetime(row["created_at"]),
    )


def _metric(row: RowMapping) -> MetricRecordView:
    return MetricRecordView(
        metric_id=str(row["id"]),
        name=str(row["name"]),
        metric_definition_id=_optional_str(row["metric_definition_version_id"]),
        value=_decimal(row["value"]),
        unit=str(row["unit"]),
        dimensions=dict(row["dimension_json"]) if row["dimension_json"] is not None else None,
        created_at=_datetime(row["created_at"]),
    )


def _field_comparisons(
    baseline_rows: Sequence[RowMapping],
    candidate_rows: Sequence[RowMapping],
) -> tuple[FieldComparisonView, ...]:
    baseline_index = {_field_key(row): row for row in baseline_rows}
    candidate_index = {_field_key(row): row for row in candidate_rows}
    comparisons: list[FieldComparisonView] = []
    for key in sorted(set(baseline_index) | set(candidate_index)):
        baseline = baseline_index.get(key)
        candidate = candidate_index.get(key)
        status = _evidence_status(
            baseline is not None,
            candidate is not None,
            _field_value(baseline) == _field_value(candidate),
        )
        row = baseline or candidate
        if row is None:
            continue
        comparisons.append(
            FieldComparisonView(
                document_id=str(row["document_id"]),
                field_key=str(row["field_key"]),
                status=status,
                baseline_run_id=_row_optional_str(baseline, "ocr_run_id"),
                candidate_run_id=_row_optional_str(candidate, "ocr_run_id"),
                baseline_field_id=_row_optional_str(baseline, "id"),
                candidate_field_id=_row_optional_str(candidate, "id"),
                baseline_value=_field_value(baseline),
                candidate_value=_field_value(candidate),
                baseline_confidence=_row_optional_float(baseline, "confidence"),
                candidate_confidence=_row_optional_float(candidate, "confidence"),
                baseline_page_id=_row_optional_str(baseline, "page_id"),
                candidate_page_id=_row_optional_str(candidate, "page_id"),
                baseline_bbox_id=_row_optional_str(baseline, "bbox_id"),
                candidate_bbox_id=_row_optional_str(candidate, "bbox_id"),
            )
        )
    return tuple(comparisons)


def _table_comparisons(
    baseline_rows: Sequence[RowMapping],
    candidate_rows: Sequence[RowMapping],
) -> tuple[TableComparisonView, ...]:
    baseline_index = _table_index(baseline_rows)
    candidate_index = _table_index(candidate_rows)
    comparisons: list[TableComparisonView] = []
    for key in sorted(set(baseline_index) | set(candidate_index)):
        baseline = baseline_index.get(key)
        candidate = candidate_index.get(key)
        status = _evidence_status(
            baseline is not None,
            candidate is not None,
            _table_shape(baseline) == _table_shape(candidate),
        )
        row = baseline or candidate
        if row is None:
            continue
        comparisons.append(
            TableComparisonView(
                document_id=str(row["document_id"]),
                table_key=key,
                status=status,
                baseline_run_id=_row_optional_str(baseline, "ocr_run_id"),
                candidate_run_id=_row_optional_str(candidate, "ocr_run_id"),
                baseline_table_id=_row_optional_str(baseline, "id"),
                candidate_table_id=_row_optional_str(candidate, "id"),
                baseline_row_count=_row_optional_int(baseline, "row_count"),
                candidate_row_count=_row_optional_int(candidate, "row_count"),
                baseline_column_count=_row_optional_int(baseline, "column_count"),
                candidate_column_count=_row_optional_int(candidate, "column_count"),
                baseline_cells_artifact_id=_row_optional_str(baseline, "cells_artifact_id"),
                candidate_cells_artifact_id=_row_optional_str(candidate, "cells_artifact_id"),
            )
        )
    return tuple(comparisons)


def _field_key(row: RowMapping) -> str:
    return f'{row["document_id"]}|{row["field_key"]}'


def _field_value(row: RowMapping | None) -> str | None:
    if row is None:
        return None
    value = row["normalized_value"]
    if value is None:
        return _optional_str(row["value_text"])
    return str(value)


def _table_index(rows: Sequence[RowMapping]) -> dict[str, RowMapping]:
    index: dict[str, RowMapping] = {}
    counters: dict[str, int] = {}
    for row in rows:
        base_key = "|".join(
            (
                str(row["document_id"]),
                _optional_str(row["page_id"]) or "",
                _optional_str(row["label"]) or "",
            )
        )
        counters[base_key] = counters.get(base_key, 0) + 1
        index[f"{base_key}|{counters[base_key]}"] = row
    return index


def _table_shape(row: RowMapping | None) -> tuple[int | None, int | None] | None:
    if row is None:
        return None
    return _row_optional_int(row, "row_count"), _row_optional_int(row, "column_count")


def _evidence_status(
    has_baseline: bool,
    has_candidate: bool,
    unchanged: bool,
) -> str:
    if not has_baseline:
        return EvidenceComparisonStatus.MISSING_BASELINE.value
    if not has_candidate:
        return EvidenceComparisonStatus.MISSING_CANDIDATE.value
    if unchanged:
        return EvidenceComparisonStatus.UNCHANGED.value
    return EvidenceComparisonStatus.CHANGED.value


def _pipeline_ids(value: object) -> tuple[str, ...]:
    if isinstance(value, dict):
        return _json_id_tuple(value.get("pipeline_version_ids"))
    return _json_id_tuple(value)


def _json_id_tuple(value: object) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, list | tuple):
        return tuple(str(item) for item in value)
    raise ExperimentValidationError("database returned invalid id list JSON")


def _optional_str(value: object) -> str | None:
    return None if value is None else str(value)


def _row_optional_str(row: RowMapping | None, key: str) -> str | None:
    if row is None:
        return None
    return _optional_str(row[key])


def _row_optional_int(row: RowMapping | None, key: str) -> int | None:
    if row is None or row[key] is None:
        return None
    return int(row[key])


def _row_optional_float(row: RowMapping | None, key: str) -> float | None:
    if row is None or row[key] is None:
        return None
    return float(str(row[key]))


def _datetime(value: object) -> datetime:
    if not isinstance(value, datetime):
        raise ExperimentNotFoundError("database returned an invalid timestamp")
    return value


def _optional_datetime(value: object) -> datetime | None:
    if value is None:
        return None
    return _datetime(value)


def _decimal(value: object) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))
