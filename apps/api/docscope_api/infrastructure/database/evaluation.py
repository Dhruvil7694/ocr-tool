"""SQL persistence for P08 deterministic evaluation."""

from __future__ import annotations

import hashlib
import uuid
from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy.engine import Connection, RowMapping

from docscope_api.application.evaluation import (
    EvaluationNotFoundError,
    EvidenceField,
    EvidenceTable,
    MetricDefinitionView,
    MetricRecordDraft,
    MetricRecordView,
    RunEvidenceBundle,
    ValidationExecutionSummary,
    ValidationResultDraft,
    ValidationResultView,
    ValidatorCreateCommand,
    ValidatorDefinition,
)
from docscope_api.infrastructure.database.schema import (
    artifacts,
    documents,
    extracted_fields,
    metric_definitions,
    metrics,
    ocr_runs,
    pages,
    projects,
    tables,
    validation_results,
    validators,
)
from docscope_domain import (
    DocumentId,
    OrganizationId,
    PipelineExecutionId,
    ProjectId,
    ProjectScope,
)

BUILT_IN_METRIC_DEFINITIONS: tuple[dict[str, object], ...] = (
    {
        "name": "validator_pass_rate",
        "version_key": "v1",
        "unit": "percent",
        "aggregation": "document_weighted",
        "config_schema_json": {
            "description": "Percentage of non-error validator results that passed for a run.",
            "numerator": "validation_results.status == passed",
            "denominator": "validation_results.status != error",
        },
    },
    {
        "name": "critical_failure_rate",
        "version_key": "v1",
        "unit": "percent",
        "aggregation": "document_weighted",
        "config_schema_json": {
            "description": "Percentage of critical validators that failed or errored for a run.",
            "numerator": "critical validation_results.status in failed,error",
            "denominator": "critical validation_results",
        },
    },
)


class SqlEvaluationStore:
    """Reads P06 trace projections and writes P08 validator outputs."""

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
        return _scope(row)

    def create_validator(
        self,
        command: ValidatorCreateCommand,
        scope: ProjectScope,
        *,
        created_at: datetime,
    ) -> ValidatorDefinition:
        validator_id = f"validator_{uuid.uuid4().hex[:24]}"
        self._connection.execute(
            validators.insert().values(
                id=validator_id,
                organization_id=scope.organization_id.value,
                project_id=scope.project_id.value,
                name=command.name,
                type=command.validator_type,
                scope=command.validator_scope,
                severity=command.severity,
                config_json=dict(command.config),
                plugin_version_id=None,
                enabled=True,
                version=1,
                created_at=created_at,
                updated_at=created_at,
            )
        )
        return ValidatorDefinition(
            validator_id=validator_id,
            scope=scope,
            name=command.name,
            validator_type=command.validator_type,
            validator_scope=command.validator_scope,
            severity=command.severity,
            config=dict(command.config),
            plugin_version_id=None,
            enabled=True,
            version=1,
            created_at=created_at,
            updated_at=created_at,
        )

    def list_validators(self, project_id: ProjectId) -> tuple[ValidatorDefinition, ...]:
        rows = (
            self._connection.execute(
                sa.select(validators)
                .where(validators.c.project_id == project_id.value)
                .order_by(validators.c.created_at.asc(), validators.c.id.asc())
            )
            .mappings()
            .all()
        )
        return tuple(_validator(row) for row in rows)

    def run_evidence(
        self, project_id: ProjectId, run_id: PipelineExecutionId
    ) -> RunEvidenceBundle | None:
        run_row = (
            self._connection.execute(
                sa.select(ocr_runs, documents.c.page_count.label("document_page_count"))
                .join(documents, documents.c.id == ocr_runs.c.document_id)
                .where(
                    ocr_runs.c.id == run_id.value,
                    ocr_runs.c.project_id == project_id.value,
                )
            )
            .mappings()
            .first()
        )
        if run_row is None:
            return None
        scope = ProjectScope(
            organization_id=OrganizationId(str(run_row["organization_id"])),
            project_id=ProjectId(str(run_row["project_id"])),
        )
        page_rows = (
            self._connection.execute(
                sa.select(pages.c.id)
                .where(
                    pages.c.document_id == run_row["document_id"],
                    pages.c.project_id == project_id.value,
                )
                .order_by(pages.c.page_number.asc(), pages.c.id.asc())
            )
            .mappings()
            .all()
        )
        field_rows = (
            self._connection.execute(
                sa.select(extracted_fields)
                .where(
                    extracted_fields.c.ocr_run_id == run_id.value,
                    extracted_fields.c.project_id == project_id.value,
                )
                .order_by(extracted_fields.c.field_key.asc(), extracted_fields.c.id.asc())
            )
            .mappings()
            .all()
        )
        table_rows = (
            self._connection.execute(
                sa.select(tables)
                .where(tables.c.ocr_run_id == run_id.value, tables.c.project_id == project_id.value)
                .order_by(tables.c.id.asc())
            )
            .mappings()
            .all()
        )
        artifact_rows = (
            self._connection.execute(
                sa.select(artifacts.c.id)
                .where(
                    artifacts.c.ocr_run_id == run_id.value,
                    artifacts.c.project_id == project_id.value,
                )
                .order_by(artifacts.c.id.asc())
            )
            .mappings()
            .all()
        )
        return RunEvidenceBundle(
            scope=scope,
            document_id=DocumentId(str(run_row["document_id"])),
            run_id=PipelineExecutionId(str(run_row["id"])),
            run_status=str(run_row["status"]),
            document_page_count=int(run_row["document_page_count"]),
            page_ids=tuple(str(row["id"]) for row in page_rows),
            raw_output_artifact_id=_optional_str(run_row["raw_output_artifact_id"]),
            normalized_output_artifact_id=_optional_str(run_row["normalized_output_artifact_id"]),
            fields=tuple(_field(row) for row in field_rows),
            tables=tuple(_table(row) for row in table_rows),
            artifact_ids=tuple(str(row["id"]) for row in artifact_rows),
        )

    def ensure_metric_definitions(
        self, scope: ProjectScope, *, created_at: datetime
    ) -> tuple[MetricDefinitionView, ...]:
        for definition in BUILT_IN_METRIC_DEFINITIONS:
            metric_definition_id = _metric_definition_id(scope.project_id.value, definition)
            existing = (
                self._connection.execute(
                    sa.select(metric_definitions.c.id).where(
                        metric_definitions.c.id == metric_definition_id
                    )
                )
                .mappings()
                .first()
            )
            if existing is not None:
                continue
            self._connection.execute(
                metric_definitions.insert().values(
                    id=metric_definition_id,
                    organization_id=scope.organization_id.value,
                    project_id=scope.project_id.value,
                    name=definition["name"],
                    version_key=definition["version_key"],
                    formula_artifact_id=None,
                    unit=definition["unit"],
                    aggregation=definition["aggregation"],
                    config_schema_json=definition["config_schema_json"],
                    created_at=created_at,
                )
            )
        return self.list_metric_definitions(scope.project_id)

    def list_metric_definitions(self, project_id: ProjectId) -> tuple[MetricDefinitionView, ...]:
        rows = (
            self._connection.execute(
                sa.select(metric_definitions)
                .where(metric_definitions.c.project_id == project_id.value)
                .order_by(metric_definitions.c.name.asc(), metric_definitions.c.version_key.asc())
            )
            .mappings()
            .all()
        )
        return tuple(_metric_definition(row) for row in rows)

    def persist_validation_execution(
        self,
        summary: ValidationExecutionSummary,
        result_drafts: Sequence[ValidationResultDraft],
        metric_drafts: Sequence[MetricRecordDraft],
    ) -> ValidationExecutionSummary:
        if result_drafts:
            result_ids = [draft.result_id for draft in result_drafts]
            self._connection.execute(
                validation_results.delete().where(validation_results.c.id.in_(result_ids))
            )
            self._connection.execute(
                validation_results.insert(),
                [
                    {
                        "id": draft.result_id,
                        "organization_id": draft.scope.organization_id.value,
                        "project_id": draft.scope.project_id.value,
                        "document_id": draft.document_id.value,
                        "ocr_run_id": draft.run_id.value,
                        "validator_id": draft.validator_id,
                        "business_rule_id": None,
                        "plugin_version_id": draft.plugin_version_id,
                        "error_category_id": None,
                        "status": draft.status.value,
                        "severity": draft.severity.value,
                        "message": draft.message,
                        "evidence_json": dict(draft.evidence),
                        "created_at": summary.executed_at,
                    }
                    for draft in result_drafts
                ],
            )
        if metric_drafts:
            metric_ids = [draft.metric_id for draft in metric_drafts]
            self._connection.execute(metrics.delete().where(metrics.c.id.in_(metric_ids)))
            self._connection.execute(
                metrics.insert(),
                [
                    {
                        "id": draft.metric_id,
                        "organization_id": draft.scope.organization_id.value,
                        "project_id": draft.scope.project_id.value,
                        "document_id": draft.document_id.value,
                        "ocr_run_id": draft.run_id.value,
                        "evaluation_run_id": None,
                        "name": draft.name,
                        "metric_definition_version_id": draft.metric_definition_id,
                        "value": draft.value,
                        "unit": draft.unit,
                        "dimension_json": dict(draft.dimensions),
                        "created_at": summary.executed_at,
                    }
                    for draft in metric_drafts
                ],
            )
        return ValidationExecutionSummary(
            project_id=summary.project_id,
            document_id=summary.document_id,
            run_id=summary.run_id,
            executed_at=summary.executed_at,
            results=self.list_validation_results(
                ProjectId(summary.project_id),
                PipelineExecutionId(summary.run_id),
            ),
            metrics=self._list_metrics(
                ProjectId(summary.project_id),
                PipelineExecutionId(summary.run_id),
            ),
        )

    def list_validation_results(
        self, project_id: ProjectId, run_id: PipelineExecutionId
    ) -> tuple[ValidationResultView, ...]:
        rows = (
            self._connection.execute(
                sa.select(validation_results)
                .where(
                    validation_results.c.project_id == project_id.value,
                    validation_results.c.ocr_run_id == run_id.value,
                )
                .order_by(validation_results.c.created_at.asc(), validation_results.c.id.asc())
            )
            .mappings()
            .all()
        )
        return tuple(_validation_result(row) for row in rows)

    def _list_metrics(
        self, project_id: ProjectId, run_id: PipelineExecutionId
    ) -> tuple[MetricRecordView, ...]:
        rows = (
            self._connection.execute(
                sa.select(metrics)
                .where(
                    metrics.c.project_id == project_id.value,
                    metrics.c.ocr_run_id == run_id.value,
                )
                .order_by(metrics.c.name.asc(), metrics.c.id.asc())
            )
            .mappings()
            .all()
        )
        return tuple(_metric(row) for row in rows)


def _scope(row: RowMapping) -> ProjectScope:
    return ProjectScope(
        organization_id=OrganizationId(str(row["organization_id"])),
        project_id=ProjectId(str(row["id"])),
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


def _field(row: RowMapping) -> EvidenceField:
    return EvidenceField(
        field_id=str(row["id"]),
        field_key=str(row["field_key"]),
        field_label=str(row["field_label"]),
        value_text=_optional_str(row["value_text"]),
        normalized_value=row["normalized_value"],
        value_type=str(row["value_type"]),
        confidence=_optional_float(row["confidence"]),
        page_id=_optional_str(row["page_id"]),
        bbox_id=_optional_str(row["bbox_id"]),
    )


def _table(row: RowMapping) -> EvidenceTable:
    return EvidenceTable(
        table_id=str(row["id"]),
        page_id=str(row["page_id"]),
        row_count=int(row["row_count"]),
        column_count=int(row["column_count"]),
        label=_optional_str(row["label"]),
        cells_artifact_id=_optional_str(row["cells_artifact_id"]),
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


def _validation_result(row: RowMapping) -> ValidationResultView:
    return ValidationResultView(
        result_id=str(row["id"]),
        project_id=str(row["project_id"]),
        document_id=str(row["document_id"]),
        run_id=str(row["ocr_run_id"]),
        validator_id=_optional_str(row["validator_id"]),
        status=str(row["status"]),
        severity=str(row["severity"]),
        message=str(row["message"]),
        evidence=dict(row["evidence_json"]),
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


def _metric_definition_id(project_id: str, definition: dict[str, object]) -> str:
    return _stable_id(
        "metric_definition",
        project_id,
        str(definition["name"]),
        str(definition["version_key"]),
    )


def _stable_id(prefix: str, *parts: str) -> str:
    digest = hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:32]
    return f"{prefix}_{digest}"


def _optional_str(value: object) -> str | None:
    return None if value is None else str(value)


def _optional_float(value: object) -> float | None:
    return None if value is None else float(str(value))


def _datetime(value: object) -> datetime:
    if not isinstance(value, datetime):
        raise EvaluationNotFoundError("database returned an invalid timestamp")
    return value


def _decimal(value: object) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))
