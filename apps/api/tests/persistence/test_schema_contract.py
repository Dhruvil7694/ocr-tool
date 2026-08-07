import sqlalchemy as sa

from docscope_api.infrastructure.database.schema import metadata

DOCUMENTED_TABLES = {
    "ai_analyses",
    "api_keys",
    "artifact_lineage",
    "artifacts",
    "audit_logs",
    "bounding_boxes",
    "business_rules",
    "comments",
    "dataset_version_documents",
    "dataset_versions",
    "datasets",
    "documents",
    "error_categories",
    "evaluation_items",
    "evaluation_runs",
    "experiments",
    "extracted_fields",
    "ground_truth_records",
    "ground_truth_sets",
    "jobs",
    "memberships",
    "metric_definitions",
    "metrics",
    "ocr_runs",
    "organizations",
    "outbox_events",
    "pages",
    "pipeline_versions",
    "plugin_packages",
    "plugin_versions",
    "prompt_executions",
    "prompt_versions",
    "projects",
    "report_metrics",
    "reports",
    "schema_versions",
    "sessions",
    "tables",
    "users",
    "validation_results",
    "validators",
}


TENANT_SCOPED_TABLES = DOCUMENTED_TABLES - {
    "artifact_lineage",
    "dataset_version_documents",
    "organizations",
    "plugin_versions",
    "report_metrics",
    "sessions",
    "users",
}


PROJECT_SCOPED_TABLES = {
    "ai_analyses",
    "api_keys",
    "artifacts",
    "audit_logs",
    "bounding_boxes",
    "business_rules",
    "comments",
    "dataset_versions",
    "datasets",
    "documents",
    "error_categories",
    "evaluation_items",
    "evaluation_runs",
    "experiments",
    "extracted_fields",
    "ground_truth_records",
    "ground_truth_sets",
    "jobs",
    "metric_definitions",
    "metrics",
    "ocr_runs",
    "outbox_events",
    "pages",
    "pipeline_versions",
    "prompt_executions",
    "prompt_versions",
    "reports",
    "schema_versions",
    "tables",
    "validation_results",
    "validators",
}


def test_schema_contains_exact_documented_p03_tables() -> None:
    assert set(metadata.tables) == DOCUMENTED_TABLES


def test_tenant_scoped_tables_have_organization_id() -> None:
    for table_name in TENANT_SCOPED_TABLES:
        table = metadata.tables[table_name]

        assert "organization_id" in table.c


def test_project_scoped_tables_have_project_id() -> None:
    for table_name in PROJECT_SCOPED_TABLES:
        table = metadata.tables[table_name]

        assert "project_id" in table.c


def test_artifact_lineage_preserves_parent_child_relationship() -> None:
    table = metadata.tables["artifact_lineage"]

    assert {"parent_artifact_id", "child_artifact_id", "relationship"} <= set(table.c.keys())
    assert [column.name for column in table.primary_key.columns] == [
        "parent_artifact_id",
        "child_artifact_id",
    ]
    assert any(
        isinstance(constraint, sa.CheckConstraint)
        and constraint.name == "ck_artifact_lineage_different_artifacts"
        for constraint in table.constraints
    )


def test_version_tables_use_stable_version_keys_and_uniqueness() -> None:
    uniqueness = {
        "prompt_versions": ("project_id", "version_key"),
        "schema_versions": ("project_id", "version_key"),
        "pipeline_versions": ("project_id", "version_key"),
        "plugin_versions": ("plugin_package_id", "version"),
        "dataset_versions": ("dataset_id", "version_key"),
        "ground_truth_sets": ("dataset_version_id", "version_key"),
        "metric_definitions": ("project_id", "name", "version_key"),
    }

    for table_name, columns in uniqueness.items():
        table = metadata.tables[table_name]
        unique_sets = {
            tuple(column.name for column in constraint.columns)
            for constraint in table.constraints
            if isinstance(constraint, sa.UniqueConstraint)
        }

        assert columns in unique_sets


def test_hot_path_indexes_match_documented_cursor_queries() -> None:
    expected_indexes = {
        "documents": {"ix_documents_project_id_created_at", "ix_documents_project_id_status"},
        "ocr_runs": {
            "ix_ocr_runs_document_id_created_at",
            "ix_ocr_runs_project_id_status_created_at",
            "uq_ocr_runs_project_id_external_run_id",
        },
        "jobs": {"ix_jobs_project_id_status_created_at", "uq_jobs_project_id_idempotency_key"},
        "outbox_events": {"ix_outbox_events_status_created_at"},
    }

    for table_name, expected in expected_indexes.items():
        actual = {index.name for index in metadata.tables[table_name].indexes}

        assert expected <= actual
