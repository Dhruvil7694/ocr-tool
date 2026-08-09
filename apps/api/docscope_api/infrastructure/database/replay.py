"""SQL persistence for P11 captured-artifact replay and regression."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from datetime import datetime
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy.engine import Connection, RowMapping

from docscope_api.application.evaluation import (
    MetricDefinitionView,
    ValidationResultDraft,
    ValidationSeverity,
    ValidationStatus,
    ValidatorDefinition,
)
from docscope_api.application.experiments import EvaluationRunView
from docscope_api.application.replay import (
    ArtifactReplayRef,
    LeaderboardEntryView,
    ReplayConflictError,
    ReplayCreateCommand,
    ReplayItemResult,
    ReplayItemSource,
    ReplayMetricDraft,
    ReplayNotFoundError,
    ReplaySourceBundle,
    ValidatorReplayRef,
    replay_run_id,
)
from docscope_api.infrastructure.database.evaluation import SqlEvaluationStore
from docscope_api.infrastructure.database.schema import (
    artifacts,
    dataset_versions,
    evaluation_items,
    evaluation_runs,
    ground_truth_sets,
    metric_definitions,
    metrics,
    pipeline_versions,
    projects,
    validation_results,
    validators,
)
from docscope_domain import DocumentId, OrganizationId, PipelineExecutionId, ProjectId, ProjectScope


class SqlReplayStore:
    """Persists replay runs in the existing P03 evaluation tables."""

    def __init__(self, connection: Connection) -> None:
        self._connection = connection
        self._evaluation_store = SqlEvaluationStore(connection)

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

    def replay_source_bundle(
        self, project_id: ProjectId, source_evaluation_run_id: str
    ) -> ReplaySourceBundle | None:
        source_run = self.evaluation_run(project_id, source_evaluation_run_id)
        if source_run.project_id != project_id.value:
            return None
        scope = ProjectScope(
            organization_id=OrganizationId(source_run.organization_id),
            project_id=ProjectId(source_run.project_id),
        )
        item_rows = (
            self._connection.execute(
                sa.select(evaluation_items)
                .where(
                    evaluation_items.c.project_id == project_id.value,
                    evaluation_items.c.evaluation_run_id == source_evaluation_run_id,
                )
                .order_by(evaluation_items.c.document_id.asc(), evaluation_items.c.id.asc())
            )
            .mappings()
            .all()
        )
        item_list: list[ReplayItemSource] = []
        for row in item_rows:
            item = self._replay_item_source(project_id, row)
            if item is not None:
                item_list.append(item)
        items = tuple(item_list)
        validator_refs = self._validator_refs(project_id, tuple(item.ocr_run_id for item in items))
        metric_defs = self.metric_definition_map(
            project_id,
            source_run.metric_definition_ids,
        )
        return ReplaySourceBundle(
            scope=scope,
            source_run=source_run,
            source_manifest_hash=_optional_str(source_run.metric_config.get("manifest_hash")),
            items=items,
            validators=validator_refs,
            metric_definitions=tuple(metric_defs.values()),
            available_pipeline_version_ids=self._available_pipeline_ids(
                project_id,
                source_run.pipeline_version_ids,
            ),
            dataset_version_status=self._dataset_status(project_id, source_run.dataset_version_id),
            ground_truth_status=self._ground_truth_status(
                project_id, source_run.ground_truth_set_id
            ),
        )

    def create_replay_run(
        self,
        command: ReplayCreateCommand,
        source: ReplaySourceBundle,
        *,
        manifest: Mapping[str, object],
        manifest_hash: str,
        now: datetime,
    ) -> tuple[EvaluationRunView, bool]:
        new_id = replay_run_id(
            command.project_id.value,
            command.source_evaluation_run_id,
            command.replay_key,
        )
        existing = self._evaluation_run_by_id(new_id, lock=True)
        if existing is not None:
            existing_hash = str(existing.metric_config.get("manifest_hash", ""))
            if existing_hash == manifest_hash:
                return existing, False
            raise ReplayConflictError(
                "replay_key already exists for this source with a different manifest"
            )
        self._connection.execute(
            evaluation_runs.insert().values(
                id=new_id,
                organization_id=source.scope.organization_id.value,
                project_id=source.scope.project_id.value,
                name=f"Replay of {source.source_run.name}",
                experiment_id=source.source_run.experiment_id,
                dataset_version_id=source.source_run.dataset_version_id,
                ground_truth_set_id=source.source_run.ground_truth_set_id,
                pipeline_versions_json={
                    "pipeline_version_ids": list(source.source_run.pipeline_version_ids)
                },
                metric_definition_version_ids_json=list(source.source_run.metric_definition_ids),
                metric_config_json={
                    "kind": "replay",
                    "mode": command.mode.value,
                    "run_key": command.replay_key,
                    "source_evaluation_run_id": command.source_evaluation_run_id,
                    "manifest_hash": manifest_hash,
                    "source_manifest_hash": source.source_manifest_hash,
                    "manifest": dict(manifest),
                    "metric_config": _nested_json_mapping(
                        source.source_run.metric_config,
                        "metric_config",
                    ),
                },
                status="running",
                started_at=now,
                completed_at=None,
                created_by_user_id=command.created_by_user_id.value,
                created_at=now,
            )
        )
        return self.evaluation_run(command.project_id, new_id), True

    def complete_replay_run(
        self,
        replay_run_id_value: str,
        source: ReplaySourceBundle,
        *,
        final_metric_config: Mapping[str, object],
        item_results: Sequence[ReplayItemResult],
        metrics: Sequence[ReplayMetricDraft],
        started_at: datetime,
        completed_at: datetime,
    ) -> EvaluationRunView:
        self._connection.execute(metrics_table_delete(replay_run_id_value))
        self._connection.execute(
            evaluation_items.delete().where(
                evaluation_items.c.evaluation_run_id == replay_run_id_value
            )
        )
        if item_results:
            self._connection.execute(
                evaluation_items.insert(),
                [
                    {
                        "id": _stable_id(
                            "evaluation_item",
                            replay_run_id_value,
                            item.document_id,
                            item.ocr_run_id,
                        ),
                        "organization_id": source.scope.organization_id.value,
                        "project_id": source.scope.project_id.value,
                        "evaluation_run_id": replay_run_id_value,
                        "document_id": item.document_id,
                        "ocr_run_id": item.ocr_run_id,
                        "status": item.status,
                        "error_message": item.error_message,
                        "created_at": started_at,
                        "completed_at": completed_at,
                    }
                    for item in item_results
                ],
            )
        if metrics:
            self._connection.execute(
                metrics_table_insert(),
                [
                    {
                        "id": metric.metric_id,
                        "organization_id": source.scope.organization_id.value,
                        "project_id": source.scope.project_id.value,
                        "document_id": None,
                        "ocr_run_id": None,
                        "evaluation_run_id": replay_run_id_value,
                        "name": metric.name,
                        "metric_definition_version_id": metric.metric_definition_id,
                        "value": metric.value,
                        "unit": metric.unit,
                        "dimension_json": dict(metric.dimensions),
                        "created_at": completed_at,
                    }
                    for metric in metrics
                ],
            )
        self._connection.execute(
            evaluation_runs.update()
            .where(evaluation_runs.c.id == replay_run_id_value)
            .values(
                status="succeeded",
                started_at=started_at,
                completed_at=completed_at,
                metric_config_json=dict(final_metric_config),
            )
        )
        return self.evaluation_run(source.scope.project_id, replay_run_id_value)

    def evaluation_run(self, project_id: ProjectId, evaluation_run_id: str) -> EvaluationRunView:
        row = (
            self._connection.execute(
                sa.select(evaluation_runs).where(
                    evaluation_runs.c.id == evaluation_run_id,
                    evaluation_runs.c.project_id == project_id.value,
                )
            )
            .mappings()
            .first()
        )
        if row is None:
            raise ReplayNotFoundError(f"evaluation run {evaluation_run_id} was not found")
        return _evaluation_run(row)

    def replay_items(
        self, project_id: ProjectId, evaluation_run_id: str
    ) -> tuple[ReplayItemResult, ...]:
        rows = (
            self._connection.execute(
                sa.select(evaluation_items)
                .where(
                    evaluation_items.c.project_id == project_id.value,
                    evaluation_items.c.evaluation_run_id == evaluation_run_id,
                )
                .order_by(evaluation_items.c.document_id.asc(), evaluation_items.c.id.asc())
            )
            .mappings()
            .all()
        )
        return tuple(_replay_item_result(row) for row in rows)

    def replay_metrics(
        self, project_id: ProjectId, evaluation_run_id: str
    ) -> tuple[ReplayMetricDraft, ...]:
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

    def metric_definition_map(
        self, project_id: ProjectId, metric_definition_ids: Sequence[str]
    ) -> Mapping[str, MetricDefinitionView]:
        if not metric_definition_ids:
            return {}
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
                .order_by(metric_definitions.c.name.asc(), metric_definitions.c.id.asc())
            )
            .mappings()
            .all()
        )
        return {str(row["id"]): _metric_definition(row) for row in rows}

    def leaderboard_entries(self, project_id: ProjectId) -> tuple[LeaderboardEntryView, ...]:
        rows = (
            self._connection.execute(
                sa.select(evaluation_runs)
                .where(
                    evaluation_runs.c.project_id == project_id.value,
                    evaluation_runs.c.status == "succeeded",
                )
                .order_by(evaluation_runs.c.created_at.desc(), evaluation_runs.c.id.asc())
            )
            .mappings()
            .all()
        )
        entries: list[LeaderboardEntryView] = []
        for row in rows:
            run = _evaluation_run(row)
            run_metrics = self.replay_metrics(project_id, run.evaluation_run_id)
            reasons = _leaderboard_ineligibility_reasons(run, run_metrics)
            entries.append(
                LeaderboardEntryView(
                    evaluation_run_id=run.evaluation_run_id,
                    project_id=run.project_id,
                    experiment_id=run.experiment_id,
                    pipeline_version_ids=run.pipeline_version_ids,
                    dataset_version_id=run.dataset_version_id,
                    ground_truth_set_id=run.ground_truth_set_id,
                    metric_definition_ids=run.metric_definition_ids,
                    replay_completeness_status=_replay_completeness(run.metric_config),
                    metrics=tuple(
                        {
                            "metric_id": metric.metric_id,
                            "name": metric.name,
                            "metric_definition_id": metric.metric_definition_id,
                            "value": metric.value,
                            "unit": metric.unit,
                            "dimensions": dict(metric.dimensions),
                        }
                        for metric in run_metrics
                    ),
                    eligible=not reasons,
                    ineligibility_reasons=reasons,
                    created_at=run.created_at,
                )
            )
        return tuple(entries)

    def _evaluation_run_by_id(
        self, evaluation_run_id: str, *, lock: bool
    ) -> EvaluationRunView | None:
        query = sa.select(evaluation_runs).where(evaluation_runs.c.id == evaluation_run_id)
        if lock:
            query = query.with_for_update()
        row = self._connection.execute(query).mappings().first()
        return _evaluation_run(row) if row is not None else None

    def _replay_item_source(
        self, project_id: ProjectId, row: RowMapping
    ) -> ReplayItemSource | None:
        run_id = str(row["ocr_run_id"])
        evidence = self._evaluation_store.run_evidence(project_id, _run_id(run_id))
        if evidence is None:
            return None
        return ReplayItemSource(
            evaluation_item_id=str(row["id"]),
            document_id=str(row["document_id"]),
            ocr_run_id=run_id,
            status=str(row["status"]),
            evidence=evidence,
            source_validator_results=self._source_validation_drafts(project_id, run_id),
            artifacts=self._artifact_refs(project_id, run_id),
        )

    def _source_validation_drafts(
        self, project_id: ProjectId, run_id: str
    ) -> tuple[ValidationResultDraft, ...]:
        rows = (
            self._connection.execute(
                sa.select(validation_results)
                .where(
                    validation_results.c.project_id == project_id.value,
                    validation_results.c.ocr_run_id == run_id,
                )
                .order_by(validation_results.c.validator_id.asc(), validation_results.c.id.asc())
            )
            .mappings()
            .all()
        )
        return tuple(_validation_result_draft(row) for row in rows)

    def _validator_refs(
        self, project_id: ProjectId, run_ids: Sequence[str]
    ) -> tuple[ValidatorReplayRef, ...]:
        if not run_ids:
            return ()
        result_rows = (
            self._connection.execute(
                sa.select(
                    validation_results.c.validator_id,
                    validation_results.c.evidence_json,
                )
                .where(
                    validation_results.c.project_id == project_id.value,
                    validation_results.c.ocr_run_id.in_(tuple(run_ids)),
                    validation_results.c.validator_id.is_not(None),
                )
                .order_by(validation_results.c.validator_id.asc())
            )
            .mappings()
            .all()
        )
        source_versions: dict[str, int] = {}
        for row in result_rows:
            validator_id = str(row["validator_id"])
            version = _source_validator_version(row["evidence_json"])
            if version is not None:
                source_versions.setdefault(validator_id, version)
        if not source_versions:
            return ()
        validator_rows = (
            self._connection.execute(
                sa.select(validators)
                .where(
                    validators.c.project_id == project_id.value,
                    validators.c.id.in_(tuple(source_versions)),
                )
                .order_by(validators.c.created_at.asc(), validators.c.id.asc())
            )
            .mappings()
            .all()
        )
        return tuple(
            ValidatorReplayRef(
                validator=_validator(row),
                source_version=source_versions[str(row["id"])],
            )
            for row in validator_rows
        )

    def _artifact_refs(self, project_id: ProjectId, run_id: str) -> tuple[ArtifactReplayRef, ...]:
        rows = (
            self._connection.execute(
                sa.select(artifacts)
                .where(
                    artifacts.c.project_id == project_id.value,
                    artifacts.c.ocr_run_id == run_id,
                )
                .order_by(artifacts.c.kind.asc(), artifacts.c.id.asc())
            )
            .mappings()
            .all()
        )
        return tuple(_artifact(row) for row in rows)

    def _available_pipeline_ids(
        self, project_id: ProjectId, pipeline_version_ids: Sequence[str]
    ) -> tuple[str, ...]:
        if not pipeline_version_ids:
            return ()
        rows = (
            self._connection.execute(
                sa.select(pipeline_versions.c.id).where(
                    pipeline_versions.c.project_id == project_id.value,
                    pipeline_versions.c.id.in_(tuple(pipeline_version_ids)),
                )
            )
            .mappings()
            .all()
        )
        return tuple(str(row["id"]) for row in rows)

    def _dataset_status(self, project_id: ProjectId, dataset_version_id: str) -> str:
        row = (
            self._connection.execute(
                sa.select(dataset_versions.c.id).where(
                    dataset_versions.c.id == dataset_version_id,
                    dataset_versions.c.project_id == project_id.value,
                )
            )
            .mappings()
            .first()
        )
        return "frozen" if row is not None else "missing"

    def _ground_truth_status(self, project_id: ProjectId, ground_truth_set_id: str) -> str:
        row = (
            self._connection.execute(
                sa.select(ground_truth_sets.c.status).where(
                    ground_truth_sets.c.id == ground_truth_set_id,
                    ground_truth_sets.c.project_id == project_id.value,
                )
            )
            .mappings()
            .first()
        )
        return str(row["status"]) if row is not None else "missing"


def metrics_table_delete(evaluation_run_id: str) -> sa.Delete:
    return metrics.delete().where(metrics.c.evaluation_run_id == evaluation_run_id)


def metrics_table_insert() -> sa.Insert:
    return metrics.insert()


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


def _metric_definition(row: RowMapping) -> MetricDefinitionView:
    return MetricDefinitionView(
        metric_definition_id=str(row["id"]),
        project_id=_optional_str(row["project_id"]),
        name=str(row["name"]),
        version_key=str(row["version_key"]),
        unit=str(row["unit"]),
        aggregation=str(row["aggregation"]),
        config_schema=dict(row["config_schema_json"]),
        created_at=_datetime(row["created_at"]),
    )


def _metric(row: RowMapping) -> ReplayMetricDraft:
    return ReplayMetricDraft(
        metric_id=str(row["id"]),
        name=str(row["name"]),
        metric_definition_id=str(row["metric_definition_version_id"]),
        value=_decimal(row["value"]),
        unit=str(row["unit"]),
        dimensions=dict(row["dimension_json"]) if row["dimension_json"] is not None else {},
    )


def _replay_item_result(row: RowMapping) -> ReplayItemResult:
    return ReplayItemResult(
        document_id=str(row["document_id"]),
        ocr_run_id=str(row["ocr_run_id"]),
        status=str(row["status"]),
        error_message=_optional_str(row["error_message"]),
        validation_status_counts={},
    )


def _artifact(row: RowMapping) -> ArtifactReplayRef:
    expires_at = _optional_datetime(row["retention_expires_at"])
    return ArtifactReplayRef(
        artifact_id=str(row["id"]),
        ocr_run_id=str(row["ocr_run_id"]),
        kind=str(row["kind"]),
        checksum=str(row["checksum"]),
        artifact_version=int(row["artifact_version"]),
        logical_role=_optional_str(row["logical_role"]),
        retained=expires_at is None or expires_at > datetime.now(tz=expires_at.tzinfo),
    )


def _validator(row: RowMapping) -> ValidatorDefinition:
    return ValidatorDefinition(
        validator_id=str(row["id"]),
        scope=ProjectScope(
            organization_id=OrganizationId(str(row["organization_id"])),
            project_id=ProjectId(str(row["project_id"])),
        ),
        name=str(row["name"]),
        validator_type=str(row["type"]),
        validator_scope=str(row["scope"]),
        severity=str(row["severity"]),
        config=dict(row["config_json"]),
        plugin_version_id=_optional_str(row["plugin_version_id"]),
        enabled=bool(row["enabled"]),
        version=int(row["version"]),
        created_at=_datetime(row["created_at"]),
        updated_at=_datetime(row["updated_at"]),
    )


def _validation_result_draft(row: RowMapping) -> ValidationResultDraft:
    return ValidationResultDraft(
        result_id=str(row["id"]),
        scope=ProjectScope(
            organization_id=OrganizationId(str(row["organization_id"])),
            project_id=ProjectId(str(row["project_id"])),
        ),
        document_id=_document_id(str(row["document_id"])),
        run_id=_run_id(str(row["ocr_run_id"])),
        validator_id=str(row["validator_id"]),
        plugin_version_id=_optional_str(row["plugin_version_id"]),
        status=ValidationStatus(str(row["status"])),
        severity=ValidationSeverity(str(row["severity"])),
        message=str(row["message"]),
        evidence=dict(row["evidence_json"]),
    )


def _leaderboard_ineligibility_reasons(
    run: EvaluationRunView, run_metrics: Sequence[ReplayMetricDraft]
) -> tuple[str, ...]:
    reasons: list[str] = []
    if run.status != "succeeded":
        reasons.append("evaluation_not_succeeded")
    if not run.pipeline_version_ids:
        reasons.append("missing_pipeline_versions")
    if not run.metric_definition_ids:
        reasons.append("missing_metric_definition_versions")
    if not run_metrics:
        reasons.append("missing_metrics")
    completeness = _replay_completeness(run.metric_config)
    if completeness not in {None, "replayable"}:
        reasons.append(f"replay_{completeness}")
    return tuple(reasons)


def _replay_completeness(metric_config: Mapping[str, object]) -> str | None:
    completeness = metric_config.get("completeness")
    if isinstance(completeness, dict):
        status = completeness.get("status")
        return str(status) if status is not None else None
    return None


def _nested_json_mapping(value: Mapping[str, object], key: str) -> Mapping[str, object]:
    nested = value.get(key, {})
    return dict(nested) if isinstance(nested, dict) else {}


def _source_validator_version(value: object) -> int | None:
    if not isinstance(value, dict):
        return None
    validator = value.get("validator")
    if not isinstance(validator, dict):
        return None
    version = validator.get("version")
    if isinstance(version, int):
        return version
    if isinstance(version, str) and version.isdigit():
        return int(version)
    return None


def _pipeline_ids(value: object) -> tuple[str, ...]:
    if isinstance(value, dict):
        return _json_id_tuple(value.get("pipeline_version_ids"))
    return _json_id_tuple(value)


def _json_id_tuple(value: object) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, list | tuple):
        return tuple(str(item) for item in value)
    raise ReplayNotFoundError("database returned invalid id list JSON")


def _optional_str(value: object) -> str | None:
    return None if value is None else str(value)


def _datetime(value: object) -> datetime:
    if not isinstance(value, datetime):
        raise ReplayNotFoundError("database returned an invalid timestamp")
    return value


def _optional_datetime(value: object) -> datetime | None:
    return None if value is None else _datetime(value)


def _decimal(value: object) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def _stable_id(prefix: str, *parts: str) -> str:
    digest = hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:32]
    return f"{prefix}_{digest}"


def _document_id(value: str) -> DocumentId:
    return DocumentId(value)


def _run_id(value: str) -> PipelineExecutionId:
    return PipelineExecutionId(value)
