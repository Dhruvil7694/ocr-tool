from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import cast

import pytest
import sqlalchemy as sa
from sqlalchemy import create_engine
from sqlalchemy.engine import Connection
from sqlalchemy.exc import SQLAlchemyError

from docscope_api.application.evaluation import ValidationExecutionService
from docscope_api.config import get_settings
from docscope_api.infrastructure.database.evaluation import SqlEvaluationStore
from docscope_api.infrastructure.database.schema import (
    artifacts,
    documents,
    extracted_fields,
    metric_definitions,
    metrics,
    ocr_runs,
    organizations,
    pages,
    projects,
    tables,
    users,
    validation_results,
    validators,
)
from docscope_domain import PipelineExecutionId, ProjectId

NOW = datetime(2026, 8, 9, 12, tzinfo=UTC)
ORG_ID = "org_p08_test"
PROJECT_ID = "project_p08_test"
DOCUMENT_ID = "document_p08_test"
RUN_ID = "run_p08_test"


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
    reason="local Postgres is not available for P08 evaluation integration tests",
)


def test_validation_execution_persists_results_metrics_and_is_rerunnable() -> None:
    engine = create_engine(get_settings().database_url)
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                _seed(connection)
                service = ValidationExecutionService(SqlEvaluationStore(connection))

                first = service.run_validators(
                    ProjectId(PROJECT_ID),
                    PipelineExecutionId(RUN_ID),
                    executed_at=NOW,
                )
                second = service.run_validators(
                    ProjectId(PROJECT_ID),
                    PipelineExecutionId(RUN_ID),
                    executed_at=NOW,
                )

                assert len(first.results) == 4
                assert [result.result_id for result in second.results] == [
                    result.result_id for result in first.results
                ]
                assert {result.status for result in first.results} == {"passed", "failed"}
                assert all(
                    cast(Mapping[str, object], result.evidence["validator"])["version"] == 1
                    for result in first.results
                )
                assert {metric.name for metric in first.metrics} == {
                    "validator_pass_rate",
                    "critical_failure_rate",
                }
                assert _count(connection, validation_results) == 4
                assert _count(connection, metrics) == 2
            finally:
                transaction.rollback()
    except SQLAlchemyError as error:
        pytest.skip(f"local Postgres schema unavailable for P08 integration: {error}")
    finally:
        engine.dispose()


def test_validation_results_are_project_scoped() -> None:
    engine = create_engine(get_settings().database_url)
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                _seed(connection)
                service = ValidationExecutionService(SqlEvaluationStore(connection))

                with pytest.raises(Exception, match="not found"):
                    service.run_validators(
                        ProjectId("project_missing"),
                        PipelineExecutionId(RUN_ID),
                        executed_at=NOW,
                    )
            finally:
                transaction.rollback()
    except SQLAlchemyError as error:
        pytest.skip(f"local Postgres schema unavailable for P08 scope integration: {error}")
    finally:
        engine.dispose()


def _seed(connection: Connection) -> None:
    _cleanup(connection)
    connection.execute(
        users.insert().values(
            id="user_p08_test",
            email="p08@example.test",
            name="P08 Test",
            status="active",
            created_at=NOW,
            updated_at=NOW,
        )
    )
    connection.execute(
        organizations.insert().values(
            id=ORG_ID,
            name="P08 Test Org",
            slug="p08-test-org",
            plan="free",
            created_at=NOW,
            updated_at=NOW,
        )
    )
    connection.execute(
        projects.insert().values(
            id=PROJECT_ID,
            organization_id=ORG_ID,
            name="P08 Project",
            slug="p08-project",
            document_type="custom",
            description=None,
            environment="development",
            created_by_user_id="user_p08_test",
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
            checksum="sha256:" + "a" * 64,
            page_count=1,
            status="ready",
            metadata_json={},
            created_at=NOW,
            updated_at=NOW,
        )
    )
    connection.execute(
        pages.insert().values(
            id="page_p08_test_1",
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
            external_run_id="idem_p08",
            engine_name="external",
            engine_version="2026.08",
            adapter_plugin_version_id=None,
            status="succeeded",
            started_at=NOW,
            completed_at=NOW,
            raw_output_artifact_id=None,
            normalized_output_artifact_id=None,
            cost_cents=None,
            latency_ms=1000,
            error_code=None,
            error_message=None,
            created_at=NOW,
        )
    )
    _artifact(connection, "artifact_p08_raw", "raw_trace", "raw_trace")
    _artifact(connection, "artifact_p08_normalized", "normalized_trace", "normalized_trace")
    connection.execute(
        ocr_runs.update()
        .where(ocr_runs.c.id == RUN_ID)
        .values(
            raw_output_artifact_id="artifact_p08_raw",
            normalized_output_artifact_id="artifact_p08_normalized",
        )
    )
    connection.execute(
        extracted_fields.insert(),
        [
            _field("field_invoice_number", "invoice_number", "INV-001", "string"),
            _field("field_subtotal", "subtotal", "100.00", "currency"),
            _field("field_tax", "tax", "8.25", "currency"),
            _field("field_total", "total", "108.00", "currency"),
        ],
    )
    connection.execute(
        tables.insert().values(
            id="table_p08_items",
            organization_id=ORG_ID,
            project_id=PROJECT_ID,
            ocr_run_id=RUN_ID,
            page_id="page_p08_test_1",
            label="Items",
            row_count=2,
            column_count=3,
            bbox_json=None,
            cells_artifact_id=None,
            confidence=None,
            created_at=NOW,
        )
    )
    connection.execute(
        validators.insert(),
        [
            _validator(
                "validator_required",
                "required_field",
                "field",
                "error",
                {"field_key": "invoice_number"},
            ),
            _validator(
                "validator_regex",
                "regex",
                "field",
                "error",
                {"field_key": "invoice_number", "pattern": r"^INV-\d{3}$"},
            ),
            _validator(
                "validator_subtotal",
                "subtotal",
                "document",
                "critical",
                {
                    "total_field_key": "total",
                    "component_field_keys": ["subtotal", "tax"],
                    "tolerance": "0.01",
                },
            ),
            _validator("validator_integrity", "integrity", "run", "critical", {}),
        ],
    )


def _cleanup(connection: Connection) -> None:
    connection.execute(metrics.delete().where(metrics.c.organization_id == ORG_ID))
    connection.execute(
        validation_results.delete().where(validation_results.c.organization_id == ORG_ID)
    )
    connection.execute(
        metric_definitions.delete().where(metric_definitions.c.organization_id == ORG_ID)
    )
    connection.execute(validators.delete().where(validators.c.organization_id == ORG_ID))
    connection.execute(tables.delete().where(tables.c.organization_id == ORG_ID))
    connection.execute(
        extracted_fields.delete().where(extracted_fields.c.organization_id == ORG_ID)
    )
    connection.execute(ocr_runs.delete().where(ocr_runs.c.organization_id == ORG_ID))
    connection.execute(artifacts.delete().where(artifacts.c.organization_id == ORG_ID))
    connection.execute(pages.delete().where(pages.c.organization_id == ORG_ID))
    connection.execute(documents.delete().where(documents.c.organization_id == ORG_ID))
    connection.execute(projects.delete().where(projects.c.id == PROJECT_ID))
    connection.execute(organizations.delete().where(organizations.c.id == ORG_ID))
    connection.execute(users.delete().where(users.c.id == "user_p08_test"))


def _artifact(connection: Connection, artifact_id: str, kind: str, role: str) -> None:
    connection.execute(
        artifacts.insert().values(
            id=artifact_id,
            organization_id=ORG_ID,
            project_id=PROJECT_ID,
            document_id=DOCUMENT_ID,
            page_id=None,
            ocr_run_id=RUN_ID,
            kind=kind,
            storage_uri=f"s3://docscope-local/{artifact_id}",
            content_type="application/json",
            byte_size=100,
            checksum="sha256:" + "b" * 64,
            artifact_version=1,
            producer_type="trace_ingestion",
            producer_version="docscope-p08-test",
            logical_role=role,
            encryption_key_ref=None,
            retention_expires_at=None,
            created_at=NOW,
        )
    )


def _field(field_id: str, field_key: str, value: str, value_type: str) -> dict[str, object]:
    return {
        "id": field_id,
        "organization_id": ORG_ID,
        "project_id": PROJECT_ID,
        "document_id": DOCUMENT_ID,
        "ocr_run_id": RUN_ID,
        "page_id": "page_p08_test_1",
        "field_key": field_key,
        "field_label": field_key.replace("_", " ").title(),
        "value_text": value,
        "normalized_value": value,
        "value_type": value_type,
        "confidence": None,
        "bbox_id": None,
        "source_json": None,
        "created_at": NOW,
    }


def _validator(
    validator_id: str,
    validator_type: str,
    scope: str,
    severity: str,
    config: dict[str, object],
) -> dict[str, object]:
    return {
        "id": validator_id,
        "organization_id": ORG_ID,
        "project_id": PROJECT_ID,
        "name": validator_id.replace("_", " ").title(),
        "type": validator_type,
        "scope": scope,
        "severity": severity,
        "config_json": config,
        "plugin_version_id": None,
        "enabled": True,
        "version": 1,
        "created_at": NOW,
        "updated_at": NOW,
    }


def _count(connection: Connection, table: sa.Table) -> int:
    return int(
        connection.execute(
            sa.select(sa.func.count()).select_from(table).where(table.c.organization_id == ORG_ID)
        ).scalar_one()
    )
