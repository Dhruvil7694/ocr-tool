"""SQL persistence for P12 AI failure analysis."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy.engine import Connection, RowMapping
from sqlalchemy.exc import IntegrityError

from docscope_api.application.ai_analysis import (
    AI_ANALYSIS_PROMPT_NAME,
    AI_ANALYSIS_PROMPT_VERSION_KEY,
    AiAnalysisConflictError,
    AiAnalysisView,
    AnalysisSourceBundle,
    PersistedAiAnalysisDraft,
    PromptArtifactDraft,
    PromptVersionView,
    SourceArtifactEvidence,
    SourceFieldEvidence,
    SourceMetricEvidence,
    SourceRunEvidence,
    SourceTableEvidence,
    SourceValidationEvidence,
    prompt_template_hash,
    prompt_version_id,
    view_from_row,
)
from docscope_api.infrastructure.database.schema import (
    ai_analyses,
    artifacts,
    extracted_fields,
    metrics,
    ocr_runs,
    projects,
    prompt_executions,
    prompt_versions,
    tables,
    validation_results,
)
from docscope_domain import OrganizationId, ProjectId, ProjectScope, UserId


class SqlAiAnalysisStore:
    """Project-scoped AI analysis persistence over existing P03 tables."""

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

    def analysis_by_id(self, scope: ProjectScope, analysis_id: str) -> AiAnalysisView | None:
        return self.analysis_detail(scope, analysis_id)

    def analysis_source(
        self,
        scope: ProjectScope,
        run_id: str,
        validation_result_id: str | None,
    ) -> AnalysisSourceBundle | None:
        run_row = (
            self._connection.execute(
                sa.select(ocr_runs).where(
                    ocr_runs.c.id == run_id,
                    ocr_runs.c.organization_id == scope.organization_id.value,
                    ocr_runs.c.project_id == scope.project_id.value,
                )
            )
            .mappings()
            .first()
        )
        if run_row is None:
            return None
        run = _run(run_row)
        artifact_ids = [
            artifact_id
            for artifact_id in (run.raw_output_artifact_id, run.normalized_output_artifact_id)
            if artifact_id is not None
        ]
        artifact_statement = sa.select(artifacts).where(
            artifacts.c.organization_id == scope.organization_id.value,
            artifacts.c.project_id == scope.project_id.value,
            sa.or_(artifacts.c.ocr_run_id == run_id, artifacts.c.id.in_(artifact_ids)),
        )
        validation_statement = sa.select(validation_results).where(
            validation_results.c.organization_id == scope.organization_id.value,
            validation_results.c.project_id == scope.project_id.value,
            validation_results.c.ocr_run_id == run_id,
        )
        if validation_result_id is not None:
            validation_statement = validation_statement.where(
                sa.or_(
                    validation_results.c.id == validation_result_id,
                    validation_results.c.status.in_(("failed", "error", "skipped")),
                )
            )
        return AnalysisSourceBundle(
            scope=scope,
            run=run,
            artifacts=tuple(
                _artifact(row)
                for row in self._connection.execute(
                    artifact_statement.order_by(artifacts.c.created_at, artifacts.c.id)
                )
                .mappings()
                .all()
            ),
            fields=tuple(
                _field(row)
                for row in self._connection.execute(
                    sa.select(extracted_fields)
                    .where(
                        extracted_fields.c.organization_id == scope.organization_id.value,
                        extracted_fields.c.project_id == scope.project_id.value,
                        extracted_fields.c.ocr_run_id == run_id,
                    )
                    .order_by(extracted_fields.c.field_key, extracted_fields.c.id)
                )
                .mappings()
                .all()
            ),
            tables=tuple(
                _table(row)
                for row in self._connection.execute(
                    sa.select(tables)
                    .where(
                        tables.c.organization_id == scope.organization_id.value,
                        tables.c.project_id == scope.project_id.value,
                        tables.c.ocr_run_id == run_id,
                    )
                    .order_by(tables.c.id)
                )
                .mappings()
                .all()
            ),
            validation_results=tuple(
                _validation(row)
                for row in self._connection.execute(
                    validation_statement.order_by(
                        validation_results.c.status.desc(),
                        validation_results.c.severity.desc(),
                        validation_results.c.created_at,
                    )
                )
                .mappings()
                .all()
            ),
            metrics=tuple(
                _metric(row)
                for row in self._connection.execute(
                    sa.select(metrics)
                    .where(
                        metrics.c.organization_id == scope.organization_id.value,
                        metrics.c.project_id == scope.project_id.value,
                        metrics.c.ocr_run_id == run_id,
                    )
                    .order_by(metrics.c.name, metrics.c.id)
                )
                .mappings()
                .all()
            ),
        )

    def ensure_prompt_version(
        self,
        scope: ProjectScope,
        *,
        created_by_user_id: UserId,
        created_at: datetime,
    ) -> PromptVersionView:
        existing = self._prompt_version(scope)
        if existing is not None:
            return existing
        prompt_id = prompt_version_id(scope.project_id.value)
        defaults = {
            "provider": "configured_ai_analysis_provider",
            "temperature": 0,
            "max_output_tokens": 1200,
            "structured_output": True,
            "analysis_schema_version": "p12.ai_failure_analysis.v1",
        }
        try:
            self._connection.execute(
                prompt_versions.insert().values(
                    id=prompt_id,
                    organization_id=scope.organization_id.value,
                    project_id=scope.project_id.value,
                    name=AI_ANALYSIS_PROMPT_NAME,
                    version_key=AI_ANALYSIS_PROMPT_VERSION_KEY,
                    template_text_artifact_id=None,
                    template_hash=prompt_template_hash(),
                    input_schema_json={
                        "type": "object",
                        "required": ["schema_version", "evidence_pack", "grounding_rules"],
                    },
                    model_defaults_json=defaults,
                    created_by_user_id=created_by_user_id.value,
                    created_at=created_at,
                )
            )
        except IntegrityError:
            existing = self._prompt_version(scope)
            if existing is None:
                raise
            return existing
        return PromptVersionView(
            prompt_version_id=prompt_id,
            name=AI_ANALYSIS_PROMPT_NAME,
            version_key=AI_ANALYSIS_PROMPT_VERSION_KEY,
            template_hash=prompt_template_hash(),
            model_defaults=defaults,
            created_at=created_at,
        )

    def persist_prompt_input_artifact(
        self,
        scope: ProjectScope,
        artifact: PromptArtifactDraft,
    ) -> None:
        self._insert_artifact(scope, artifact)

    def persist_analysis(self, draft: PersistedAiAnalysisDraft) -> AiAnalysisView:
        self._insert_artifact(draft.scope, draft.output_artifact)
        existing = self.analysis_by_id(draft.scope, draft.analysis_id)
        if existing is not None:
            return existing
        self._connection.execute(
            ai_analyses.insert().values(
                id=draft.analysis_id,
                organization_id=draft.scope.organization_id.value,
                project_id=draft.scope.project_id.value,
                document_id=draft.document_id,
                ocr_run_id=draft.run_id,
                validation_result_id=draft.validation_result_id,
                prompt_version_id=draft.prompt_version.prompt_version_id,
                model_name=draft.model_name,
                model_version=draft.model_version,
                input_artifact_id=draft.input_artifact.artifact_id,
                output_artifact_id=draft.output_artifact.artifact_id,
                summary=draft.summary,
                citations_json=dict(draft.citations_payload),
                created_by_user_id=draft.created_by_user_id.value,
                created_at=draft.created_at,
            )
        )
        self._connection.execute(
            prompt_executions.insert().values(
                id=draft.prompt_execution_id,
                organization_id=draft.scope.organization_id.value,
                project_id=draft.scope.project_id.value,
                prompt_version_id=draft.prompt_version.prompt_version_id,
                ocr_run_id=draft.run_id,
                ai_analysis_id=draft.analysis_id,
                model_name=draft.model_name,
                model_version=draft.model_version,
                model_parameters_json=_json_object(
                    draft.prompt_execution_payload.get("model_parameters")
                ),
                input_artifact_id=draft.input_artifact.artifact_id,
                output_artifact_id=draft.output_artifact.artifact_id,
                token_usage_json=draft.prompt_execution_payload.get("token_usage"),
                cost_cents=draft.prompt_execution_payload.get("cost_cents"),
                created_at=draft.created_at,
            )
        )
        created = self.analysis_by_id(draft.scope, draft.analysis_id)
        if created is None:
            raise RuntimeError("persisted AI analysis could not be reloaded")
        return created

    def list_analyses(self, scope: ProjectScope, run_id: str) -> tuple[AiAnalysisView, ...]:
        rows = (
            self._connection.execute(
                _analysis_statement()
                .where(
                    ai_analyses.c.organization_id == scope.organization_id.value,
                    ai_analyses.c.project_id == scope.project_id.value,
                    ai_analyses.c.ocr_run_id == run_id,
                )
                .order_by(ai_analyses.c.created_at.desc(), ai_analyses.c.id.desc())
            )
            .mappings()
            .all()
        )
        return tuple(_analysis(row) for row in rows)

    def analysis_detail(self, scope: ProjectScope, analysis_id: str) -> AiAnalysisView | None:
        row = (
            self._connection.execute(
                _analysis_statement().where(
                    ai_analyses.c.organization_id == scope.organization_id.value,
                    ai_analyses.c.project_id == scope.project_id.value,
                    ai_analyses.c.id == analysis_id,
                )
            )
            .mappings()
            .first()
        )
        return _analysis(row) if row is not None else None

    def _prompt_version(self, scope: ProjectScope) -> PromptVersionView | None:
        row = (
            self._connection.execute(
                sa.select(prompt_versions).where(
                    prompt_versions.c.organization_id == scope.organization_id.value,
                    prompt_versions.c.project_id == scope.project_id.value,
                    prompt_versions.c.version_key == AI_ANALYSIS_PROMPT_VERSION_KEY,
                )
            )
            .mappings()
            .first()
        )
        if row is None:
            return None
        return PromptVersionView(
            prompt_version_id=str(row["id"]),
            name=str(row["name"]),
            version_key=str(row["version_key"]),
            template_hash=str(row["template_hash"]),
            model_defaults=dict(row["model_defaults_json"]),
            created_at=row["created_at"],
        )

    def _insert_artifact(self, scope: ProjectScope, artifact: PromptArtifactDraft) -> None:
        existing = (
            self._connection.execute(
                sa.select(artifacts.c.checksum).where(
                    artifacts.c.id == artifact.artifact_id,
                    artifacts.c.organization_id == scope.organization_id.value,
                    artifacts.c.project_id == scope.project_id.value,
                )
            )
            .mappings()
            .first()
        )
        if existing is not None:
            if str(existing["checksum"]) != artifact.checksum:
                raise AiAnalysisConflictError("artifact identity was reused with different content")
            return
        self._connection.execute(
            artifacts.insert().values(
                id=artifact.artifact_id,
                organization_id=scope.organization_id.value,
                project_id=scope.project_id.value,
                document_id=artifact.document_id,
                page_id=None,
                ocr_run_id=artifact.run_id,
                kind=artifact.kind,
                storage_uri=artifact.storage_uri,
                content_type="application/json",
                byte_size=artifact.byte_size,
                checksum=artifact.checksum,
                artifact_version=1,
                producer_type="ai_debugger",
                producer_version="p12.ai_analysis.v1",
                logical_role=artifact.logical_role,
                encryption_key_ref=None,
                retention_expires_at=None,
                created_at=artifact.created_at,
            )
        )


def _analysis_statement() -> sa.Select[tuple[Any, ...]]:
    return sa.select(
        ai_analyses,
        prompt_versions.c.version_key.label("prompt_version_key"),
    ).select_from(
        ai_analyses.join(
            prompt_versions,
            prompt_versions.c.id == ai_analyses.c.prompt_version_id,
        )
    )


def _analysis(row: RowMapping) -> AiAnalysisView:
    return view_from_row(
        analysis_id=str(row["id"]),
        project_id=str(row["project_id"]),
        document_id=str(row["document_id"]),
        run_id=str(row["ocr_run_id"]),
        validation_result_id=_optional_str(row["validation_result_id"]),
        prompt_version_id=str(row["prompt_version_id"]),
        prompt_version_key=str(row["prompt_version_key"]),
        model_name=str(row["model_name"]),
        model_version=_optional_str(row["model_version"]),
        input_artifact_id=str(row["input_artifact_id"]),
        output_artifact_id=str(row["output_artifact_id"]),
        summary=str(row["summary"]),
        citations_payload=dict(row["citations_json"]),
        created_at=row["created_at"],
    )


def _run(row: RowMapping) -> SourceRunEvidence:
    return SourceRunEvidence(
        run_id=str(row["id"]),
        organization_id=str(row["organization_id"]),
        project_id=str(row["project_id"]),
        document_id=str(row["document_id"]),
        status=str(row["status"]),
        engine_name=str(row["engine_name"]),
        engine_version=str(row["engine_version"]),
        external_run_id=_optional_str(row["external_run_id"]),
        started_at=row["started_at"],
        completed_at=row["completed_at"],
        latency_ms=_optional_int(row["latency_ms"]),
        cost_cents=_optional_int(row["cost_cents"]),
        error_code=_optional_str(row["error_code"]),
        error_message=_optional_str(row["error_message"]),
        raw_output_artifact_id=_optional_str(row["raw_output_artifact_id"]),
        normalized_output_artifact_id=_optional_str(row["normalized_output_artifact_id"]),
    )


def _artifact(row: RowMapping) -> SourceArtifactEvidence:
    expires_at = row["retention_expires_at"]
    return SourceArtifactEvidence(
        artifact_id=str(row["id"]),
        kind=str(row["kind"]),
        content_type=str(row["content_type"]),
        byte_size=int(row["byte_size"]),
        checksum=str(row["checksum"]),
        logical_role=_optional_str(row["logical_role"]),
        artifact_version=int(row["artifact_version"]),
        retained=expires_at is None or expires_at > datetime.now(tz=expires_at.tzinfo),
    )


def _field(row: RowMapping) -> SourceFieldEvidence:
    return SourceFieldEvidence(
        field_id=str(row["id"]),
        field_key=str(row["field_key"]),
        field_label=str(row["field_label"]),
        value_text=_optional_str(row["value_text"]),
        normalized_value=row["normalized_value"],
        value_type=str(row["value_type"]),
        confidence=float(row["confidence"]) if row["confidence"] is not None else None,
        page_id=_optional_str(row["page_id"]),
        bbox_id=_optional_str(row["bbox_id"]),
    )


def _table(row: RowMapping) -> SourceTableEvidence:
    return SourceTableEvidence(
        table_id=str(row["id"]),
        page_id=str(row["page_id"]),
        label=_optional_str(row["label"]),
        row_count=int(row["row_count"]),
        column_count=int(row["column_count"]),
        cells_artifact_id=_optional_str(row["cells_artifact_id"]),
        confidence=float(row["confidence"]) if row["confidence"] is not None else None,
    )


def _validation(row: RowMapping) -> SourceValidationEvidence:
    return SourceValidationEvidence(
        validation_result_id=str(row["id"]),
        validator_id=_optional_str(row["validator_id"]),
        status=str(row["status"]),
        severity=str(row["severity"]),
        message=str(row["message"]),
        evidence=dict(row["evidence_json"]),
        created_at=row["created_at"],
    )


def _metric(row: RowMapping) -> SourceMetricEvidence:
    return SourceMetricEvidence(
        metric_id=str(row["id"]),
        name=str(row["name"]),
        metric_definition_id=_optional_str(row["metric_definition_version_id"]),
        value=str(row["value"]),
        unit=str(row["unit"]),
        dimensions=dict(row["dimension_json"]) if row["dimension_json"] is not None else None,
        created_at=row["created_at"],
    )


def _optional_str(value: object) -> str | None:
    return str(value) if value is not None else None


def _optional_int(value: object) -> int | None:
    if value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        return int(value)
    raise TypeError("expected int-compatible value")


def _json_object(value: object) -> dict[str, object]:
    return dict(value) if isinstance(value, dict) else {}
