from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from decimal import Decimal
from typing import cast

import pytest
import sqlalchemy as sa
from sqlalchemy import create_engine
from sqlalchemy.engine import Connection

from docscope_api.application.experiments import ExperimentService
from docscope_api.application.replay import (
    RegressionComparisonCommand,
    RegressionPolicy,
    RegressionPolicyRule,
    ReplayCreateCommand,
    ReplayService,
)
from docscope_api.config import get_settings
from docscope_api.infrastructure.database.experiments import SqlExperimentStore
from docscope_api.infrastructure.database.replay import SqlReplayStore
from docscope_api.infrastructure.database.schema import (
    artifacts,
    dataset_versions,
    datasets,
    documents,
    evaluation_items,
    evaluation_runs,
    extracted_fields,
    ground_truth_sets,
    metric_definitions,
    metrics,
    ocr_runs,
    organizations,
    pages,
    pipeline_versions,
    projects,
    schema_versions,
    users,
    validation_results,
    validators,
)
from docscope_domain import ProjectId, UserId

NOW = datetime(2026, 8, 9, 22, tzinfo=UTC)
ORG_ID = "org_p11_test"
PROJECT_ID = "project_p11_test"
USER_ID = "user_p11_test"
DOCUMENT_ID = "document_p11_test"
PAGE_ID = "page_p11_test_1"
PIPELINE_ID = "pipeline_version_p11_source"
DATASET_ID = "dataset_p11_test"
DATASET_VERSION_ID = "dataset_version_p11_test"
SCHEMA_VERSION_ID = "schema_version_p11_test"
GROUND_TRUTH_SET_ID = "ground_truth_set_p11_test"
SOURCE_EVALUATION_ID = "evaluation_run_p11_source"
SOURCE_ITEM_ID = "evaluation_item_p11_source"
OCR_RUN_ID = "ocr_run_p11_source"
RAW_ARTIFACT_ID = "artifact_p11_raw"
NORMALIZED_ARTIFACT_ID = "artifact_p11_normalized"
PASS_RATE_METRIC_ID = "metric_definition_p11_pass_rate"
CRITICAL_RATE_METRIC_ID = "metric_definition_p11_critical_rate"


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
    reason="local Postgres is not available for P11 replay integration tests",
)


def test_exact_replay_persists_recomputed_metrics_and_is_idempotent() -> None:
    engine = create_engine(get_settings().database_url)
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                _seed(connection)
                service = _service(connection)

                eligibility = service.check_replay_eligibility(
                    ProjectId(PROJECT_ID),
                    SOURCE_EVALUATION_ID,
                )
                first = service.create_replay(
                    ReplayCreateCommand(
                        project_id=ProjectId(PROJECT_ID),
                        source_evaluation_run_id=SOURCE_EVALUATION_ID,
                        replay_key="nightly",
                        created_by_user_id=UserId(USER_ID),
                    ),
                    now=NOW,
                )
                second = service.create_replay(
                    ReplayCreateCommand(
                        project_id=ProjectId(PROJECT_ID),
                        source_evaluation_run_id=SOURCE_EVALUATION_ID,
                        replay_key="nightly",
                        created_by_user_id=UserId(USER_ID),
                    ),
                    now=NOW,
                )

                assert eligibility.status == "replayable"
                assert first.replay_evaluation_run.evaluation_run_id == (
                    second.replay_evaluation_run.evaluation_run_id
                )
                assert first.replay_evaluation_run.status == "succeeded"
                assert {metric.name: metric.value for metric in first.metrics} == {
                    "validator_pass_rate": Decimal("100.000000"),
                    "critical_failure_rate": Decimal("0.000000"),
                }
                assert first.completeness.validator_versions[0]["version"] == 1
                assert _count_evaluation_runs(connection) == 2
                assert (
                    _count_replay_metrics(
                        connection,
                        first.replay_evaluation_run.evaluation_run_id,
                    )
                    == 2
                )
            finally:
                transaction.rollback()
    finally:
        engine.dispose()


def test_missing_retained_artifact_is_partial_and_not_substituted() -> None:
    engine = create_engine(get_settings().database_url)
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                _seed(connection)
                connection.execute(
                    ocr_runs.update()
                    .where(ocr_runs.c.id == OCR_RUN_ID)
                    .values(raw_output_artifact_id=None)
                )
                service = _service(connection)

                eligibility = service.check_replay_eligibility(
                    ProjectId(PROJECT_ID),
                    SOURCE_EVALUATION_ID,
                )
                replay = service.create_replay(
                    ReplayCreateCommand(
                        project_id=ProjectId(PROJECT_ID),
                        source_evaluation_run_id=SOURCE_EVALUATION_ID,
                        replay_key="partial",
                        created_by_user_id=UserId(USER_ID),
                    ),
                    now=NOW,
                )

                assert eligibility.status == "partially_replayable"
                assert any(
                    issue.code == "missing_raw_trace_artifact_ref" for issue in eligibility.issues
                )
                assert replay.item_results[0].status == "skipped"
                completeness = cast(
                    Mapping[str, object], replay.replay_evaluation_run.metric_config["completeness"]
                )
                assert completeness["status"] == "partially_replayable"
            finally:
                transaction.rollback()
    finally:
        engine.dispose()


def test_expired_retained_artifact_is_partial_and_not_replayed() -> None:
    engine = create_engine(get_settings().database_url)
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                _seed(connection)
                connection.execute(
                    artifacts.update()
                    .where(artifacts.c.id == RAW_ARTIFACT_ID)
                    .values(retention_expires_at=datetime(2000, 1, 1, tzinfo=UTC))
                )
                service = _service(connection)

                eligibility = service.check_replay_eligibility(
                    ProjectId(PROJECT_ID),
                    SOURCE_EVALUATION_ID,
                )
                replay = service.create_replay(
                    ReplayCreateCommand(
                        project_id=ProjectId(PROJECT_ID),
                        source_evaluation_run_id=SOURCE_EVALUATION_ID,
                        replay_key="expired",
                        created_by_user_id=UserId(USER_ID),
                    ),
                    now=NOW,
                )

                assert eligibility.status == "partially_replayable"
                assert any(
                    issue.code == "artifact_retention_expired" for issue in eligibility.issues
                )
                assert replay.item_results[0].status == "skipped"
                completeness = cast(
                    Mapping[str, object], replay.replay_evaluation_run.metric_config["completeness"]
                )
                assert completeness["status"] == "partially_replayable"
                raw_ref = next(
                    ref
                    for ref in replay.completeness.artifact_refs
                    if ref["artifact_id"] == RAW_ARTIFACT_ID
                )
                assert raw_ref["retained"] is False
            finally:
                transaction.rollback()
    finally:
        engine.dispose()


def test_missing_metric_definition_blocks_exact_replay() -> None:
    engine = create_engine(get_settings().database_url)
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                _seed(connection)
                connection.execute(metrics.delete().where(metrics.c.id == "metric_p11_source_pass"))
                connection.execute(
                    metric_definitions.delete().where(
                        metric_definitions.c.id == PASS_RATE_METRIC_ID
                    )
                )
                service = _service(connection)

                eligibility = service.check_replay_eligibility(
                    ProjectId(PROJECT_ID),
                    SOURCE_EVALUATION_ID,
                )

                assert eligibility.status == "not_replayable"
                assert any(
                    issue.code == "missing_metric_definition" for issue in eligibility.issues
                )
            finally:
                transaction.rollback()
    finally:
        engine.dispose()


def test_regression_comparison_reuses_p10_compatibility_and_metric_direction() -> None:
    engine = create_engine(get_settings().database_url)
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                _seed(connection)
                service = _service(connection)
                replay = service.create_replay(
                    ReplayCreateCommand(
                        project_id=ProjectId(PROJECT_ID),
                        source_evaluation_run_id=SOURCE_EVALUATION_ID,
                        replay_key="regression",
                        created_by_user_id=UserId(USER_ID),
                    ),
                    now=NOW,
                )
                comparison = service.compare_regression(
                    RegressionComparisonCommand(
                        project_id=ProjectId(PROJECT_ID),
                        baseline_evaluation_run_id=SOURCE_EVALUATION_ID,
                        candidate_evaluation_run_id=(
                            replay.replay_evaluation_run.evaluation_run_id
                        ),
                        policy=RegressionPolicy(
                            version_key="p11-zero-regression",
                            rules=(
                                RegressionPolicyRule(
                                    metric_name="validator_pass_rate",
                                    metric_definition_id=PASS_RATE_METRIC_ID,
                                    direction=None,
                                    absolute_tolerance=Decimal("0"),
                                    relative_tolerance_percent=None,
                                    severity="high",
                                ),
                            ),
                        ),
                    ),
                    compared_at=NOW,
                )

                pass_rate_finding = next(
                    finding
                    for finding in comparison.findings
                    if finding.metric_name == "validator_pass_rate"
                )
                assert comparison.compatibility_status == "comparable"
                assert pass_rate_finding.status == "passed"
                assert pass_rate_finding.direction == "higher_is_better"
            finally:
                transaction.rollback()
    finally:
        engine.dispose()


def _service(connection: Connection) -> ReplayService:
    return ReplayService(
        store=SqlReplayStore(connection),
        experiment_service=ExperimentService(SqlExperimentStore(connection)),
    )


def _seed(connection: Connection) -> None:
    _cleanup(connection)
    connection.execute(
        users.insert().values(
            id=USER_ID,
            email="p11@example.test",
            name="P11 Test",
            status="active",
            created_at=NOW,
            updated_at=NOW,
        )
    )
    connection.execute(
        organizations.insert().values(
            id=ORG_ID,
            name="P11 Test Org",
            slug="p11-test-org",
            plan="free",
            created_at=NOW,
            updated_at=NOW,
        )
    )
    connection.execute(
        projects.insert().values(
            id=PROJECT_ID,
            organization_id=ORG_ID,
            name="P11 Project",
            slug="p11-project",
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
        pipeline_versions.insert().values(
            id=PIPELINE_ID,
            organization_id=ORG_ID,
            project_id=PROJECT_ID,
            name="P11 source",
            version_key="source-v1",
            engine_name="external",
            engine_version="2026.08",
            prompt_version_id=None,
            schema_version_id=None,
            adapter_plugin_version_id=None,
            code_version="p11-fixture",
            config_json={"normalizer": "p11"},
            created_at=NOW,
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
            id=OCR_RUN_ID,
            organization_id=ORG_ID,
            project_id=PROJECT_ID,
            document_id=DOCUMENT_ID,
            pipeline_version_id=PIPELINE_ID,
            external_run_id="p11-source",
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
    connection.execute(
        artifacts.insert(),
        [
            _artifact(RAW_ARTIFACT_ID, "raw_trace", "raw_trace"),
            _artifact(NORMALIZED_ARTIFACT_ID, "normalized_trace", "normalized_trace"),
        ],
    )
    connection.execute(
        ocr_runs.update()
        .where(ocr_runs.c.id == OCR_RUN_ID)
        .values(
            raw_output_artifact_id=RAW_ARTIFACT_ID,
            normalized_output_artifact_id=NORMALIZED_ARTIFACT_ID,
        )
    )
    connection.execute(
        extracted_fields.insert().values(
            id="field_p11_invoice_number",
            organization_id=ORG_ID,
            project_id=PROJECT_ID,
            document_id=DOCUMENT_ID,
            ocr_run_id=OCR_RUN_ID,
            page_id=PAGE_ID,
            field_key="invoice_number",
            field_label="Invoice Number",
            value_text="INV-001",
            normalized_value="INV-001",
            value_type="string",
            confidence=Decimal("0.9900"),
            bbox_id=None,
            source_json={},
            created_at=NOW,
        )
    )
    connection.execute(
        validators.insert(),
        [
            _validator("validator_p11_required", "required_field", "field", "error"),
            _validator("validator_p11_integrity", "integrity", "run", "critical"),
        ],
    )
    connection.execute(
        validation_results.insert(),
        [
            _validation_result("validation_p11_required", "validator_p11_required", "error"),
            _validation_result("validation_p11_integrity", "validator_p11_integrity", "critical"),
        ],
    )
    connection.execute(
        datasets.insert().values(
            id=DATASET_ID,
            organization_id=ORG_ID,
            project_id=PROJECT_ID,
            name="P11 dataset",
            description=None,
            purpose="golden",
            created_by_user_id=USER_ID,
            created_at=NOW,
            updated_at=NOW,
        )
    )
    connection.execute(
        dataset_versions.insert().values(
            id=DATASET_VERSION_ID,
            organization_id=ORG_ID,
            project_id=PROJECT_ID,
            dataset_id=DATASET_ID,
            version_key="v1",
            selection_rule_json={"source": "fixture", "document_ids": [DOCUMENT_ID]},
            document_count=1,
            selection_hash="sha256:p11-selection",
            frozen_at=NOW,
            created_by_user_id=USER_ID,
            created_at=NOW,
        )
    )
    connection.execute(
        schema_versions.insert().values(
            id=SCHEMA_VERSION_ID,
            organization_id=ORG_ID,
            project_id=PROJECT_ID,
            name="P11 schema",
            version_key="schema-v1",
            schema_json_artifact_id=None,
            schema_hash="sha256:p11-schema",
            created_by_user_id=USER_ID,
            created_at=NOW,
        )
    )
    connection.execute(
        ground_truth_sets.insert().values(
            id=GROUND_TRUTH_SET_ID,
            organization_id=ORG_ID,
            project_id=PROJECT_ID,
            dataset_version_id=DATASET_VERSION_ID,
            version_key="labels-v1",
            schema_version_id=SCHEMA_VERSION_ID,
            status="locked",
            coverage_json={"document_coverage_percent": 100},
            created_by_user_id=USER_ID,
            locked_at=NOW,
            created_at=NOW,
        )
    )
    connection.execute(
        metric_definitions.insert(),
        [
            _metric_definition(
                PASS_RATE_METRIC_ID,
                "validator_pass_rate",
                {"direction": "higher_is_better"},
            ),
            _metric_definition(
                CRITICAL_RATE_METRIC_ID,
                "critical_failure_rate",
                {"direction": "lower_is_better"},
            ),
        ],
    )
    connection.execute(
        evaluation_runs.insert().values(
            id=SOURCE_EVALUATION_ID,
            organization_id=ORG_ID,
            project_id=PROJECT_ID,
            name="P11 source evaluation",
            experiment_id=None,
            dataset_version_id=DATASET_VERSION_ID,
            ground_truth_set_id=GROUND_TRUTH_SET_ID,
            pipeline_versions_json={"pipeline_version_ids": [PIPELINE_ID]},
            metric_definition_version_ids_json=[
                PASS_RATE_METRIC_ID,
                CRITICAL_RATE_METRIC_ID,
            ],
            metric_config_json={
                "run_key": "source",
                "manifest_hash": "source_manifest_hash",
                "manifest": {"fixture": "p11"},
                "metric_config": {},
            },
            status="succeeded",
            started_at=NOW,
            completed_at=NOW,
            created_by_user_id=USER_ID,
            created_at=NOW,
        )
    )
    connection.execute(
        evaluation_items.insert().values(
            id=SOURCE_ITEM_ID,
            organization_id=ORG_ID,
            project_id=PROJECT_ID,
            evaluation_run_id=SOURCE_EVALUATION_ID,
            document_id=DOCUMENT_ID,
            ocr_run_id=OCR_RUN_ID,
            status="succeeded",
            error_message=None,
            created_at=NOW,
            completed_at=NOW,
        )
    )
    connection.execute(
        metrics.insert(),
        [
            _metric("metric_p11_source_pass", PASS_RATE_METRIC_ID, "validator_pass_rate", "100"),
            _metric(
                "metric_p11_source_critical",
                CRITICAL_RATE_METRIC_ID,
                "critical_failure_rate",
                "0",
            ),
        ],
    )


def _cleanup(connection: Connection) -> None:
    connection.execute(metrics.delete().where(metrics.c.organization_id == ORG_ID))
    connection.execute(
        evaluation_items.delete().where(evaluation_items.c.organization_id == ORG_ID)
    )
    connection.execute(evaluation_runs.delete().where(evaluation_runs.c.organization_id == ORG_ID))
    connection.execute(
        validation_results.delete().where(validation_results.c.organization_id == ORG_ID)
    )
    connection.execute(validators.delete().where(validators.c.organization_id == ORG_ID))
    connection.execute(
        extracted_fields.delete().where(extracted_fields.c.organization_id == ORG_ID)
    )
    connection.execute(ocr_runs.delete().where(ocr_runs.c.organization_id == ORG_ID))
    connection.execute(artifacts.delete().where(artifacts.c.organization_id == ORG_ID))
    connection.execute(pages.delete().where(pages.c.organization_id == ORG_ID))
    connection.execute(documents.delete().where(documents.c.organization_id == ORG_ID))
    connection.execute(
        metric_definitions.delete().where(metric_definitions.c.organization_id == ORG_ID)
    )
    connection.execute(
        ground_truth_sets.delete().where(ground_truth_sets.c.organization_id == ORG_ID)
    )
    connection.execute(schema_versions.delete().where(schema_versions.c.organization_id == ORG_ID))
    connection.execute(
        dataset_versions.delete().where(dataset_versions.c.organization_id == ORG_ID)
    )
    connection.execute(datasets.delete().where(datasets.c.organization_id == ORG_ID))
    connection.execute(
        pipeline_versions.delete().where(pipeline_versions.c.organization_id == ORG_ID)
    )
    connection.execute(projects.delete().where(projects.c.organization_id == ORG_ID))
    connection.execute(organizations.delete().where(organizations.c.id == ORG_ID))
    connection.execute(users.delete().where(users.c.id == USER_ID))


def _artifact(artifact_id: str, kind: str, logical_role: str) -> dict[str, object]:
    return {
        "id": artifact_id,
        "organization_id": ORG_ID,
        "project_id": PROJECT_ID,
        "document_id": DOCUMENT_ID,
        "page_id": None,
        "ocr_run_id": OCR_RUN_ID,
        "kind": kind,
        "storage_uri": f"s3://docscope-local/{artifact_id}",
        "content_type": "application/json",
        "byte_size": 100,
        "checksum": "sha256:" + "a" * 64,
        "artifact_version": 1,
        "producer_type": "trace_ingestion",
        "producer_version": "docscope-p11-test",
        "logical_role": logical_role,
        "encryption_key_ref": None,
        "retention_expires_at": None,
        "created_at": NOW,
    }


def _validator(
    validator_id: str,
    validator_type: str,
    scope: str,
    severity: str,
) -> dict[str, object]:
    config = {"field_key": "invoice_number"} if validator_type == "required_field" else {}
    return {
        "id": validator_id,
        "organization_id": ORG_ID,
        "project_id": PROJECT_ID,
        "name": validator_id,
        "type": validator_type,
        "scope": scope,
        "severity": severity,
        "config_json": config,
        "plugin_version_id": None,
        "enabled": False,
        "version": 1,
        "created_at": NOW,
        "updated_at": NOW,
    }


def _validation_result(
    result_id: str,
    validator_id: str,
    severity: str,
) -> dict[str, object]:
    return {
        "id": result_id,
        "organization_id": ORG_ID,
        "project_id": PROJECT_ID,
        "document_id": DOCUMENT_ID,
        "ocr_run_id": OCR_RUN_ID,
        "validator_id": validator_id,
        "business_rule_id": None,
        "plugin_version_id": None,
        "error_category_id": None,
        "status": "passed",
        "severity": severity,
        "message": "source validation passed",
        "evidence_json": {
            "validator": {
                "id": validator_id,
                "version": 1,
            }
        },
        "created_at": NOW,
    }


def _metric_definition(
    metric_definition_id: str,
    name: str,
    config_schema: dict[str, object],
) -> dict[str, object]:
    return {
        "id": metric_definition_id,
        "organization_id": ORG_ID,
        "project_id": PROJECT_ID,
        "name": name,
        "version_key": "v1",
        "formula_artifact_id": None,
        "unit": "percent",
        "aggregation": "document_weighted",
        "config_schema_json": config_schema,
        "created_at": NOW,
    }


def _metric(
    metric_id: str,
    metric_definition_id: str,
    name: str,
    value: str,
) -> dict[str, object]:
    return {
        "id": metric_id,
        "organization_id": ORG_ID,
        "project_id": PROJECT_ID,
        "document_id": None,
        "ocr_run_id": None,
        "evaluation_run_id": SOURCE_EVALUATION_ID,
        "name": name,
        "metric_definition_version_id": metric_definition_id,
        "value": Decimal(value),
        "unit": "percent",
        "dimension_json": {"document_count": 1},
        "created_at": NOW,
    }


def _count_evaluation_runs(connection: Connection) -> int:
    return int(
        connection.execute(
            sa.select(sa.func.count())
            .select_from(evaluation_runs)
            .where(evaluation_runs.c.project_id == PROJECT_ID)
        ).scalar_one()
    )


def _count_replay_metrics(connection: Connection, replay_run_id: str) -> int:
    return int(
        connection.execute(
            sa.select(sa.func.count())
            .select_from(metrics)
            .where(metrics.c.evaluation_run_id == replay_run_id)
        ).scalar_one()
    )
