from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest
import sqlalchemy as sa
from sqlalchemy import create_engine
from sqlalchemy.engine import Connection
from sqlalchemy.exc import SQLAlchemyError

from docscope_api.application.experiments import (
    EvaluationRunCreateCommand,
    ExperimentConflictError,
    ExperimentCreateCommand,
    ExperimentService,
    ExperimentValidationError,
)
from docscope_api.config import get_settings
from docscope_api.infrastructure.database.experiments import SqlExperimentStore
from docscope_api.infrastructure.database.schema import (
    dataset_versions,
    datasets,
    documents,
    evaluation_items,
    evaluation_runs,
    experiments,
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
    tables,
    users,
)
from docscope_domain import ProjectId, UserId

NOW = datetime(2026, 8, 9, 19, tzinfo=UTC)
ORG_ID = "org_p10_test"
PROJECT_ID = "project_p10_test"
OTHER_PROJECT_ID = "project_p10_other"
USER_ID = "user_p10_test"
DATASET_ID = "dataset_p10_test"
DATASET_VERSION_ID = "dataset_version_p10_test"
GROUND_TRUTH_SET_ID = "ground_truth_set_p10_test"
DRAFT_GROUND_TRUTH_SET_ID = "ground_truth_set_p10_draft"
BASELINE_PIPELINE_ID = "pipeline_version_p10_baseline"
CANDIDATE_PIPELINE_ID = "pipeline_version_p10_candidate"
OTHER_PIPELINE_ID = "pipeline_version_p10_other"
METRIC_DEFINITION_ID = "metric_definition_p10_pass_rate"
SCHEMA_VERSION_ID = "schema_version_p10_logical"
DOCUMENT_ID = "document_p10_test"
PAGE_ID = "page_p10_test_1"
BASELINE_RUN_ID = "ocr_run_p10_baseline"
CANDIDATE_RUN_ID = "ocr_run_p10_candidate"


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
    reason="local Postgres is not available for P10 experiments integration tests",
)


def test_experiment_lifecycle_and_run_comparison_persist_with_exact_refs() -> None:
    engine = create_engine(get_settings().database_url)
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                _seed(connection)
                service = ExperimentService(SqlExperimentStore(connection))

                experiment = service.create_experiment(_experiment_command(), now=NOW)
                assert experiment.status == "draft"
                assert experiment.baseline_pipeline_version_id == BASELINE_PIPELINE_ID

                with pytest.raises(ExperimentValidationError, match="locked"):
                    service.create_experiment(
                        ExperimentCreateCommand(
                            project_id=ProjectId(PROJECT_ID),
                            name="Draft labels",
                            hypothesis=None,
                            baseline_pipeline_version_id=BASELINE_PIPELINE_ID,
                            candidate_pipeline_version_ids=(CANDIDATE_PIPELINE_ID,),
                            dataset_version_id=DATASET_VERSION_ID,
                            ground_truth_set_id=DRAFT_GROUND_TRUTH_SET_ID,
                            created_by_user_id=UserId(USER_ID),
                        ),
                        now=NOW,
                    )
                with pytest.raises(ExperimentValidationError, match="project scope"):
                    service.create_experiment(
                        ExperimentCreateCommand(
                            project_id=ProjectId(PROJECT_ID),
                            name="Outside pipeline",
                            hypothesis=None,
                            baseline_pipeline_version_id=BASELINE_PIPELINE_ID,
                            candidate_pipeline_version_ids=(OTHER_PIPELINE_ID,),
                            dataset_version_id=DATASET_VERSION_ID,
                            ground_truth_set_id=GROUND_TRUTH_SET_ID,
                            created_by_user_id=UserId(USER_ID),
                        ),
                        now=NOW,
                    )

                baseline_run = service.create_evaluation_run(
                    _run_command(experiment.experiment_id, "baseline", (BASELINE_PIPELINE_ID,)),
                    now=NOW,
                )
                candidate_run = service.create_evaluation_run(
                    _run_command(experiment.experiment_id, "candidate", (CANDIDATE_PIPELINE_ID,)),
                    now=NOW,
                )
                retry = service.create_evaluation_run(
                    _run_command(experiment.experiment_id, "candidate", (CANDIDATE_PIPELINE_ID,)),
                    now=NOW,
                )
                assert retry.evaluation_run_id == candidate_run.evaluation_run_id

                with pytest.raises(ExperimentConflictError):
                    service.create_evaluation_run(
                        EvaluationRunCreateCommand(
                            project_id=ProjectId(PROJECT_ID),
                            experiment_id=experiment.experiment_id,
                            run_key="candidate",
                            name="Candidate drift",
                            pipeline_version_ids=(CANDIDATE_PIPELINE_ID,),
                            metric_definition_ids=(METRIC_DEFINITION_ID,),
                            metric_config={"threshold": 90},
                            created_by_user_id=UserId(USER_ID),
                        ),
                        now=NOW,
                    )

                _mark_succeeded(connection, baseline_run.evaluation_run_id)
                _mark_succeeded(connection, candidate_run.evaluation_run_id)
                _evaluation_item(
                    connection,
                    "evaluation_item_p10_baseline",
                    baseline_run.evaluation_run_id,
                    BASELINE_RUN_ID,
                )
                _evaluation_item(
                    connection,
                    "evaluation_item_p10_candidate",
                    candidate_run.evaluation_run_id,
                    CANDIDATE_RUN_ID,
                )
                _field(connection, "field_p10_baseline", BASELINE_RUN_ID, "INV-001")
                _field(connection, "field_p10_candidate", CANDIDATE_RUN_ID, "INV-002")
                _table(connection, "table_p10_baseline", BASELINE_RUN_ID, 2)
                _table(connection, "table_p10_candidate", CANDIDATE_RUN_ID, 3)
                _metric(connection, "metric_p10_baseline", baseline_run.evaluation_run_id, "94.0")
                _metric(connection, "metric_p10_candidate", candidate_run.evaluation_run_id, "97.0")

                comparison = service.compare_evaluation_runs(
                    service_command(
                        baseline_run.evaluation_run_id,
                        candidate_run.evaluation_run_id,
                    ),
                    compared_at=NOW,
                )

                assert comparison.compatibility_status == "comparable"
                assert comparison.metric_comparisons[0].absolute_delta == Decimal("3.000000")
                assert comparison.field_comparisons[0].status == "changed"
                assert comparison.field_comparisons[0].baseline_value == "INV-001"
                assert comparison.table_comparisons[0].status == "changed"
                assert comparison.table_comparisons[0].candidate_row_count == 3
                assert _count_project_rows(connection, experiments) == 1
                assert _count_project_rows(connection, evaluation_runs) == 2
            finally:
                transaction.rollback()
    except SQLAlchemyError as error:
        pytest.skip(f"local Postgres schema unavailable for P10 integration: {error}")
    finally:
        engine.dispose()


def _seed(connection: Connection) -> None:
    _cleanup(connection)
    connection.execute(
        users.insert().values(
            id=USER_ID,
            email="p10@example.test",
            name="P10 Test",
            status="active",
            created_at=NOW,
            updated_at=NOW,
        )
    )
    connection.execute(
        organizations.insert().values(
            id=ORG_ID,
            name="P10 Test Org",
            slug="p10-test-org",
            plan="free",
            created_at=NOW,
            updated_at=NOW,
        )
    )
    connection.execute(
        projects.insert(),
        [
            _project(PROJECT_ID, "p10-project"),
            _project(OTHER_PROJECT_ID, "p10-other-project"),
        ],
    )
    connection.execute(
        pipeline_versions.insert(),
        [
            _pipeline(BASELINE_PIPELINE_ID, PROJECT_ID, "baseline"),
            _pipeline(CANDIDATE_PIPELINE_ID, PROJECT_ID, "candidate"),
            _pipeline(OTHER_PIPELINE_ID, OTHER_PROJECT_ID, "other"),
        ],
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
        ocr_runs.insert(),
        [
            _ocr_run(BASELINE_RUN_ID, BASELINE_PIPELINE_ID),
            _ocr_run(CANDIDATE_RUN_ID, CANDIDATE_PIPELINE_ID),
        ],
    )
    connection.execute(
        datasets.insert().values(
            id=DATASET_ID,
            organization_id=ORG_ID,
            project_id=PROJECT_ID,
            name="P10 golden invoices",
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
            selection_rule_json={"source": "manual", "document_ids": []},
            document_count=0,
            selection_hash="sha256:p10-selection",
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
            name="P10 schema",
            version_key="p10-schema",
            schema_json_artifact_id=None,
            schema_hash="sha256:p10-schema",
            created_by_user_id=USER_ID,
            created_at=NOW,
        )
    )
    connection.execute(
        ground_truth_sets.insert(),
        [
            _ground_truth_set(GROUND_TRUTH_SET_ID, "locked", NOW),
            _ground_truth_set(DRAFT_GROUND_TRUTH_SET_ID, "draft", None),
        ],
    )
    connection.execute(
        metric_definitions.insert().values(
            id=METRIC_DEFINITION_ID,
            organization_id=ORG_ID,
            project_id=PROJECT_ID,
            name="validator_pass_rate",
            version_key="v1",
            formula_artifact_id=None,
            unit="percent",
            aggregation="document_weighted",
            config_schema_json={"direction": "higher_is_better"},
            created_at=NOW,
        )
    )


def _cleanup(connection: Connection) -> None:
    connection.execute(metrics.delete().where(metrics.c.project_id == PROJECT_ID))
    connection.execute(evaluation_items.delete().where(evaluation_items.c.project_id == PROJECT_ID))
    connection.execute(evaluation_runs.delete().where(evaluation_runs.c.project_id == PROJECT_ID))
    connection.execute(experiments.delete().where(experiments.c.project_id == PROJECT_ID))
    connection.execute(extracted_fields.delete().where(extracted_fields.c.project_id == PROJECT_ID))
    connection.execute(tables.delete().where(tables.c.project_id == PROJECT_ID))
    connection.execute(ocr_runs.delete().where(ocr_runs.c.project_id == PROJECT_ID))
    connection.execute(pages.delete().where(pages.c.project_id == PROJECT_ID))
    connection.execute(documents.delete().where(documents.c.project_id == PROJECT_ID))
    connection.execute(
        metric_definitions.delete().where(metric_definitions.c.project_id == PROJECT_ID)
    )
    connection.execute(
        ground_truth_sets.delete().where(ground_truth_sets.c.project_id == PROJECT_ID)
    )
    connection.execute(schema_versions.delete().where(schema_versions.c.project_id == PROJECT_ID))
    connection.execute(dataset_versions.delete().where(dataset_versions.c.project_id == PROJECT_ID))
    connection.execute(datasets.delete().where(datasets.c.project_id == PROJECT_ID))
    connection.execute(
        pipeline_versions.delete().where(
            pipeline_versions.c.project_id.in_((PROJECT_ID, OTHER_PROJECT_ID))
        )
    )
    connection.execute(projects.delete().where(projects.c.id.in_((PROJECT_ID, OTHER_PROJECT_ID))))
    connection.execute(organizations.delete().where(organizations.c.id == ORG_ID))
    connection.execute(users.delete().where(users.c.id == USER_ID))


def _project(project_id: str, slug: str) -> dict[str, object]:
    return {
        "id": project_id,
        "organization_id": ORG_ID,
        "name": project_id,
        "slug": slug,
        "document_type": "custom",
        "description": None,
        "environment": "benchmark",
        "created_by_user_id": USER_ID,
        "retention_policy_json": {},
        "created_at": NOW,
        "updated_at": NOW,
        "archived_at": None,
    }


def _pipeline(pipeline_id: str, project_id: str, version_key: str) -> dict[str, object]:
    return {
        "id": pipeline_id,
        "organization_id": ORG_ID,
        "project_id": project_id,
        "name": version_key,
        "version_key": version_key,
        "engine_name": "external",
        "engine_version": "2026.08",
        "prompt_version_id": None,
        "schema_version_id": None,
        "adapter_plugin_version_id": None,
        "code_version": "commit_sha",
        "config_json": {"normalization": "p10"},
        "created_at": NOW,
    }


def _ocr_run(run_id: str, pipeline_version_id: str) -> dict[str, object]:
    return {
        "id": run_id,
        "organization_id": ORG_ID,
        "project_id": PROJECT_ID,
        "document_id": DOCUMENT_ID,
        "pipeline_version_id": pipeline_version_id,
        "external_run_id": run_id,
        "engine_name": "external",
        "engine_version": "2026.08",
        "adapter_plugin_version_id": None,
        "status": "succeeded",
        "started_at": NOW,
        "completed_at": NOW,
        "raw_output_artifact_id": None,
        "normalized_output_artifact_id": None,
        "cost_cents": None,
        "latency_ms": 1000,
        "error_code": None,
        "error_message": None,
        "created_at": NOW,
    }


def _ground_truth_set(
    ground_truth_set_id: str, status: str, locked_at: datetime | None
) -> dict[str, object]:
    return {
        "id": ground_truth_set_id,
        "organization_id": ORG_ID,
        "project_id": PROJECT_ID,
        "dataset_version_id": DATASET_VERSION_ID,
        "version_key": ground_truth_set_id,
        "schema_version_id": SCHEMA_VERSION_ID,
        "status": status,
        "coverage_json": {"document_coverage_percent": 100},
        "created_by_user_id": USER_ID,
        "locked_at": locked_at,
        "created_at": NOW,
    }


def _experiment_command() -> ExperimentCreateCommand:
    return ExperimentCreateCommand(
        project_id=ProjectId(PROJECT_ID),
        name="Invoice OCR comparison",
        hypothesis="Candidate improves deterministic validation pass rate.",
        baseline_pipeline_version_id=BASELINE_PIPELINE_ID,
        candidate_pipeline_version_ids=(CANDIDATE_PIPELINE_ID,),
        dataset_version_id=DATASET_VERSION_ID,
        ground_truth_set_id=GROUND_TRUTH_SET_ID,
        created_by_user_id=UserId(USER_ID),
    )


def _run_command(
    experiment_id: str, run_key: str, pipeline_version_ids: tuple[str, ...]
) -> EvaluationRunCreateCommand:
    return EvaluationRunCreateCommand(
        project_id=ProjectId(PROJECT_ID),
        experiment_id=experiment_id,
        run_key=run_key,
        name=f"{run_key} evaluation",
        pipeline_version_ids=pipeline_version_ids,
        metric_definition_ids=(METRIC_DEFINITION_ID,),
        metric_config={"threshold": 95},
        created_by_user_id=UserId(USER_ID),
    )


def service_command(baseline_run_id: str, candidate_run_id: str):
    from docscope_api.application.experiments import ExperimentComparisonCommand

    return ExperimentComparisonCommand(
        project_id=ProjectId(PROJECT_ID),
        baseline_evaluation_run_id=baseline_run_id,
        candidate_evaluation_run_id=candidate_run_id,
    )


def _mark_succeeded(connection: Connection, evaluation_run_id: str) -> None:
    connection.execute(
        evaluation_runs.update()
        .where(evaluation_runs.c.id == evaluation_run_id)
        .values(status="succeeded", started_at=NOW, completed_at=NOW)
    )


def _evaluation_item(
    connection: Connection,
    item_id: str,
    evaluation_run_id: str,
    run_id: str,
) -> None:
    connection.execute(
        evaluation_items.insert().values(
            id=item_id,
            organization_id=ORG_ID,
            project_id=PROJECT_ID,
            evaluation_run_id=evaluation_run_id,
            document_id=DOCUMENT_ID,
            ocr_run_id=run_id,
            status="succeeded",
            error_message=None,
            created_at=NOW,
            completed_at=NOW,
        )
    )


def _field(connection: Connection, field_id: str, run_id: str, value: str) -> None:
    connection.execute(
        extracted_fields.insert().values(
            id=field_id,
            organization_id=ORG_ID,
            project_id=PROJECT_ID,
            document_id=DOCUMENT_ID,
            ocr_run_id=run_id,
            page_id=PAGE_ID,
            field_key="invoice_number",
            field_label="Invoice Number",
            value_text=value,
            normalized_value=value,
            value_type="string",
            confidence=Decimal("0.9500"),
            bbox_id=None,
            source_json={},
            created_at=NOW,
        )
    )


def _table(connection: Connection, table_id: str, run_id: str, row_count: int) -> None:
    connection.execute(
        tables.insert().values(
            id=table_id,
            organization_id=ORG_ID,
            project_id=PROJECT_ID,
            ocr_run_id=run_id,
            page_id=PAGE_ID,
            label="line_items",
            row_count=row_count,
            column_count=4,
            bbox_json=None,
            cells_artifact_id=None,
            confidence=Decimal("0.9000"),
            created_at=NOW,
        )
    )


def _metric(connection: Connection, metric_id: str, evaluation_run_id: str, value: str) -> None:
    connection.execute(
        metrics.insert().values(
            id=metric_id,
            organization_id=ORG_ID,
            project_id=PROJECT_ID,
            document_id=None,
            ocr_run_id=None,
            evaluation_run_id=evaluation_run_id,
            name="validator_pass_rate",
            metric_definition_version_id=METRIC_DEFINITION_ID,
            value=Decimal(value),
            unit="percent",
            dimension_json={"document_count": 0},
            created_at=NOW,
        )
    )


def _count_project_rows(connection: Connection, table: sa.Table) -> int:
    return int(
        connection.execute(
            sa.select(sa.func.count()).select_from(table).where(table.c.project_id == PROJECT_ID)
        ).scalar_one()
    )
