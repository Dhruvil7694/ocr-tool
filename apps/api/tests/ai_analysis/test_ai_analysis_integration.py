from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest
import sqlalchemy as sa
from sqlalchemy import create_engine
from sqlalchemy.engine import Connection

from docscope_api.application.ai_analysis import (
    AiAnalysisCreateCommand,
    AiFailureAnalysisService,
    AiProviderRequest,
    AnalysisStatus,
    AnalysisType,
    ConfidenceLevel,
    ProviderAnalysisResult,
    ProviderCitation,
    ProviderLikelyCause,
    ProviderObservedFact,
    ProviderRecommendation,
)
from docscope_api.config import get_settings
from docscope_api.infrastructure.database.ai_analysis import SqlAiAnalysisStore
from docscope_api.infrastructure.database.schema import (
    ai_analyses,
    artifacts,
    documents,
    extracted_fields,
    metric_definitions,
    metrics,
    ocr_runs,
    organizations,
    pages,
    projects,
    prompt_executions,
    prompt_versions,
    users,
    validation_results,
    validators,
)
from docscope_domain import ProjectId, UserId

NOW = datetime(2026, 8, 9, 23, 45, tzinfo=UTC)
ORG_ID = "org_p12_test"
PROJECT_ID = "project_p12_test"
USER_ID = "user_p12_test"
DOCUMENT_ID = "document_p12_test"
PAGE_ID = "page_p12_test_1"
RUN_ID = "run_p12_test"
RAW_ARTIFACT_ID = "artifact_p12_test_raw"
NORMALIZED_ARTIFACT_ID = "artifact_p12_test_normalized"
VALIDATOR_ID = "validator_p12_test_required"
VALIDATION_RESULT_ID = "validation_p12_test_required"
METRIC_DEFINITION_ID = "metric_definition_p12_test_pass"
METRIC_ID = "metric_p12_test_pass"


def _database_available() -> bool:
    try:
        engine = create_engine(get_settings().database_url, connect_args={"connect_timeout": 2})
        with engine.connect() as connection:
            connection.execute(sa.text("select 1"))
        engine.dispose()
    except Exception:
        return False
    return True


pytestmark = pytest.mark.skipif(
    not _database_available(),
    reason="local Postgres is not available for P12 AI analysis integration tests",
)


class IntegrationProvider:
    def __init__(self) -> None:
        self.calls = 0

    def analyze(self, request: AiProviderRequest) -> ProviderAnalysisResult:
        self.calls += 1
        assert request.prompt_version.version_key == "docscope-ai-failure-analysis-v1"
        assert request.evidence_pack.sufficient is True
        return ProviderAnalysisResult(
            status=AnalysisStatus.COMPLETED,
            summary=(
                "The required invoice number validator failed because retained field "
                "evidence is empty."
            ),
            observed_facts=(
                ProviderObservedFact(
                    text="The required-field validator failed for invoice_number.",
                    evidence_ref_ids=(f"validation_result:{VALIDATION_RESULT_ID}",),
                ),
            ),
            likely_causes=(
                ProviderLikelyCause(
                    description="The field extraction output contains no invoice_number value.",
                    confidence=ConfidenceLevel.MEDIUM,
                    evidence_ref_ids=(
                        f"validation_result:{VALIDATION_RESULT_ID}",
                        "field:field_p12_test_invoice_number",
                    ),
                ),
            ),
            recommended_investigations=(
                ProviderRecommendation(
                    text=(
                        "Inspect field extraction evidence and normalized trace artifact metadata."
                    ),
                    evidence_ref_ids=(
                        "field:field_p12_test_invoice_number",
                        f"artifact:{NORMALIZED_ARTIFACT_ID}",
                    ),
                ),
            ),
            recommended_fixes=(),
            limitations=("Provider was mocked for automated test determinism.",),
            citations=(
                ProviderCitation(f"validation_result:{VALIDATION_RESULT_ID}"),
                ProviderCitation("field:field_p12_test_invoice_number"),
            ),
            confidence=ConfidenceLevel.MEDIUM,
            provider="mock-provider",
            model_name="mock-p12-model",
            model_version="2026-08-09",
            model_parameters={"temperature": 0},
            token_usage={"input_tokens": 120, "output_tokens": 48},
            cost_cents=2,
        )


def test_ai_failure_analysis_persists_prompt_execution_artifacts_and_is_idempotent() -> None:
    engine = create_engine(get_settings().database_url)
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                _seed(connection)
                provider = IntegrationProvider()
                service = AiFailureAnalysisService(
                    store=SqlAiAnalysisStore(connection),
                    provider=provider,
                )
                command = AiAnalysisCreateCommand(
                    project_id=ProjectId(PROJECT_ID),
                    run_id=RUN_ID,
                    analysis_type=AnalysisType.VALIDATION_FAILURE,
                    validation_result_id=VALIDATION_RESULT_ID,
                    created_by_user_id=UserId(USER_ID),
                    user_request="Explain this failed required-field validator.",
                    idempotency_key="idem_p12",
                )

                first = service.create_analysis(command, created_at=NOW)
                second = service.create_analysis(command, created_at=NOW)

                assert first.analysis_id == second.analysis_id
                assert first.status == "completed"
                assert first.input_artifact_id != first.output_artifact_id
                assert first.prompt_version_key == "docscope-ai-failure-analysis-v1"
                assert first.evidence_pack_hash.startswith("sha256:")
                assert provider.calls == 1
                assert _count(connection, prompt_versions) == 1
                assert _count(connection, ai_analyses) == 1
                assert _count(connection, prompt_executions) == 1
                assert _count_kind(connection, "prompt_input") == 1
                assert _count_kind(connection, "ai_output") == 1
                assert _count(connection, validation_results) == 1
                prompt_execution = (
                    connection.execute(
                        sa.select(prompt_executions).where(
                            prompt_executions.c.ai_analysis_id == first.analysis_id
                        )
                    )
                    .mappings()
                    .one()
                )
                assert prompt_execution["token_usage_json"] == {
                    "input_tokens": 120,
                    "output_tokens": 48,
                }
                assert prompt_execution["cost_cents"] == 2
            finally:
                transaction.rollback()
    finally:
        engine.dispose()


def _seed(connection: Connection) -> None:
    _cleanup(connection)
    connection.execute(
        users.insert().values(
            id=USER_ID,
            email="p12@example.test",
            name="P12 Test",
            status="active",
            created_at=NOW,
            updated_at=NOW,
        )
    )
    connection.execute(
        organizations.insert().values(
            id=ORG_ID,
            name="P12 Test Org",
            slug="p12-test-org",
            plan="free",
            created_at=NOW,
            updated_at=NOW,
        )
    )
    connection.execute(
        projects.insert().values(
            id=PROJECT_ID,
            organization_id=ORG_ID,
            name="P12 Project",
            slug="p12-project",
            document_type="custom",
            description=None,
            environment="benchmark",
            created_by_user_id=USER_ID,
            retention_policy_json={},
            created_at=NOW,
            updated_at=NOW,
            archived_at=None,
        )
    )
    connection.execute(
        documents.insert().values(
            id=DOCUMENT_ID,
            organization_id=ORG_ID,
            project_id=PROJECT_ID,
            filename="invoice.pdf",
            mime_type="application/pdf",
            storage_artifact_id=None,
            checksum="sha256:" + "1" * 64,
            page_count=1,
            status="ready",
            metadata_json={},
            created_at=NOW,
            updated_at=NOW,
        )
    )
    connection.execute(
        pages.insert().values(
            id=PAGE_ID,
            organization_id=ORG_ID,
            project_id=PROJECT_ID,
            document_id=DOCUMENT_ID,
            page_number=1,
            width=1000,
            height=1000,
            rotation=0,
            render_status="ready",
            image_artifact_id=None,
            thumbnail_artifact_id=None,
            text_layer_artifact_id=None,
            created_at=NOW,
        )
    )
    connection.execute(
        ocr_runs.insert().values(
            id=RUN_ID,
            organization_id=ORG_ID,
            project_id=PROJECT_ID,
            document_id=DOCUMENT_ID,
            pipeline_version_id=None,
            external_run_id="p12-source",
            engine_name="external",
            engine_version="2026.08",
            adapter_plugin_version_id=None,
            status="succeeded",
            started_at=NOW,
            completed_at=NOW,
            raw_output_artifact_id=None,
            normalized_output_artifact_id=None,
            cost_cents=5,
            latency_ms=1000,
            error_code=None,
            error_message=None,
            created_at=NOW,
        )
    )
    connection.execute(
        artifacts.insert(),
        [
            _artifact(RAW_ARTIFACT_ID, "raw_trace"),
            _artifact(NORMALIZED_ARTIFACT_ID, "normalized_trace"),
        ],
    )
    connection.execute(
        ocr_runs.update()
        .where(ocr_runs.c.id == RUN_ID)
        .values(
            raw_output_artifact_id=RAW_ARTIFACT_ID,
            normalized_output_artifact_id=NORMALIZED_ARTIFACT_ID,
        )
    )
    connection.execute(
        extracted_fields.insert().values(
            id="field_p12_test_invoice_number",
            organization_id=ORG_ID,
            project_id=PROJECT_ID,
            document_id=DOCUMENT_ID,
            ocr_run_id=RUN_ID,
            page_id=PAGE_ID,
            field_key="invoice_number",
            field_label="Invoice Number",
            value_text=None,
            normalized_value=None,
            value_type="string",
            confidence=Decimal("0.4100"),
            bbox_id=None,
            source_json={},
            created_at=NOW,
        )
    )
    connection.execute(
        validators.insert().values(
            id=VALIDATOR_ID,
            organization_id=ORG_ID,
            project_id=PROJECT_ID,
            name="Invoice number required",
            type="required_field",
            scope="field",
            severity="error",
            config_json={"field_key": "invoice_number"},
            plugin_version_id=None,
            enabled=True,
            version=1,
            created_at=NOW,
            updated_at=NOW,
        )
    )
    connection.execute(
        validation_results.insert().values(
            id=VALIDATION_RESULT_ID,
            organization_id=ORG_ID,
            project_id=PROJECT_ID,
            document_id=DOCUMENT_ID,
            ocr_run_id=RUN_ID,
            validator_id=VALIDATOR_ID,
            business_rule_id=None,
            plugin_version_id=None,
            error_category_id=None,
            status="failed",
            severity="error",
            message="Required field invoice_number has no value",
            evidence_json={
                "references": [{"type": "field", "id": "field_p12_test_invoice_number"}]
            },
            created_at=NOW,
        )
    )
    connection.execute(
        metric_definitions.insert().values(
            id=METRIC_DEFINITION_ID,
            organization_id=ORG_ID,
            project_id=PROJECT_ID,
            name="validator_pass_rate",
            version_key="p12-v1",
            formula_artifact_id=None,
            unit="percent",
            aggregation="document_weighted",
            config_schema_json={"direction": "higher_is_better"},
            created_at=NOW,
        )
    )
    connection.execute(
        metrics.insert().values(
            id=METRIC_ID,
            organization_id=ORG_ID,
            project_id=PROJECT_ID,
            document_id=DOCUMENT_ID,
            ocr_run_id=RUN_ID,
            evaluation_run_id=None,
            name="validator_pass_rate",
            metric_definition_version_id=METRIC_DEFINITION_ID,
            value=Decimal("0.000000"),
            unit="percent",
            dimension_json={"validator_count": 1},
            created_at=NOW,
        )
    )


def _artifact(artifact_id: str, kind: str) -> dict[str, object]:
    return {
        "id": artifact_id,
        "organization_id": ORG_ID,
        "project_id": PROJECT_ID,
        "document_id": DOCUMENT_ID,
        "page_id": None,
        "ocr_run_id": RUN_ID,
        "kind": kind,
        "storage_uri": f"s3://docscope-local/artifacts/p12/{artifact_id}.json",
        "content_type": "application/json",
        "byte_size": 128,
        "checksum": "sha256:" + artifact_id[-1] * 64,
        "artifact_version": 1,
        "producer_type": "trace_ingestion",
        "producer_version": "p12-fixture",
        "logical_role": kind,
        "encryption_key_ref": None,
        "retention_expires_at": None,
        "created_at": NOW,
    }


def _cleanup(connection: Connection) -> None:
    connection.execute(
        prompt_executions.delete().where(prompt_executions.c.organization_id == ORG_ID)
    )
    connection.execute(ai_analyses.delete().where(ai_analyses.c.organization_id == ORG_ID))
    connection.execute(prompt_versions.delete().where(prompt_versions.c.organization_id == ORG_ID))
    connection.execute(metrics.delete().where(metrics.c.organization_id == ORG_ID))
    connection.execute(
        validation_results.delete().where(validation_results.c.organization_id == ORG_ID)
    )
    connection.execute(validators.delete().where(validators.c.organization_id == ORG_ID))
    connection.execute(
        extracted_fields.delete().where(extracted_fields.c.organization_id == ORG_ID)
    )
    connection.execute(ocr_runs.delete().where(ocr_runs.c.organization_id == ORG_ID))
    connection.execute(artifacts.delete().where(artifacts.c.organization_id == ORG_ID))
    connection.execute(
        metric_definitions.delete().where(metric_definitions.c.organization_id == ORG_ID)
    )
    connection.execute(pages.delete().where(pages.c.organization_id == ORG_ID))
    connection.execute(documents.delete().where(documents.c.organization_id == ORG_ID))
    connection.execute(projects.delete().where(projects.c.organization_id == ORG_ID))
    connection.execute(organizations.delete().where(organizations.c.id == ORG_ID))
    connection.execute(users.delete().where(users.c.id == USER_ID))


def _count(connection: Connection, table: sa.Table) -> int:
    return int(
        connection.execute(
            sa.select(sa.func.count()).select_from(table).where(table.c.organization_id == ORG_ID)
        ).scalar_one()
    )


def _count_kind(connection: Connection, kind: str) -> int:
    return int(
        connection.execute(
            sa.select(sa.func.count())
            .select_from(artifacts)
            .where(
                artifacts.c.organization_id == ORG_ID,
                artifacts.c.kind == kind,
            )
        ).scalar_one()
    )
