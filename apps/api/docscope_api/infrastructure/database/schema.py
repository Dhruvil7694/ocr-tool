"""SQLAlchemy table metadata for the DocScope P03 persistence model."""

from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa

ID_LENGTH = 128
SHORT_TEXT = 255

NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_N_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

metadata = sa.MetaData(naming_convention=NAMING_CONVENTION)


def id_column(
    name: str = "id", *, primary_key: bool = False, nullable: bool = False
) -> sa.Column[Any]:
    return sa.Column(name, sa.String(ID_LENGTH), primary_key=primary_key, nullable=nullable)


def required_text(name: str, length: int = SHORT_TEXT) -> sa.Column[Any]:
    return sa.Column(name, sa.String(length), nullable=False)


def optional_text(name: str, length: int = SHORT_TEXT) -> sa.Column[Any]:
    return sa.Column(name, sa.String(length), nullable=True)


def json_column(name: str, *, nullable: bool = False) -> sa.Column[Any]:
    return sa.Column(name, sa.JSON(), nullable=nullable)


def created_at() -> sa.Column[Any]:
    return sa.Column("created_at", sa.DateTime(timezone=True), nullable=False)


def updated_at() -> sa.Column[Any]:
    return sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False)


def enum_check(column: str, values: Sequence[str]) -> sa.CheckConstraint:
    quoted = ", ".join(f"'{value}'" for value in values)
    return sa.CheckConstraint(f"{column} in ({quoted})", name=f"{column}_valid")


def non_empty(column: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(f"length(trim({column})) > 0", name=f"{column}_non_empty")


def non_negative(column: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(f"{column} >= 0", name=f"{column}_non_negative")


def positive(column: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(f"{column} > 0", name=f"{column}_positive")


organizations = sa.Table(
    "organizations",
    metadata,
    id_column(primary_key=True),
    required_text("name"),
    required_text("slug"),
    required_text("plan", 32),
    created_at(),
    updated_at(),
    enum_check("plan", ("free", "team", "enterprise")),
    non_empty("name"),
    non_empty("slug"),
    sa.UniqueConstraint("slug"),
)

users = sa.Table(
    "users",
    metadata,
    id_column(primary_key=True),
    required_text("email", 320),
    required_text("name"),
    required_text("status", 32),
    created_at(),
    updated_at(),
    enum_check("status", ("active", "invited", "disabled")),
    non_empty("email"),
    non_empty("name"),
)

sa.Index("uq_users_email_lower", sa.func.lower(users.c.email), unique=True)

memberships = sa.Table(
    "memberships",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("user_id"),
    required_text("role", 32),
    created_at(),
    updated_at(),
    enum_check("role", ("owner", "admin", "engineer", "reviewer", "viewer")),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
    sa.UniqueConstraint("organization_id", "user_id"),
    sa.Index("ix_memberships_user_id", "user_id"),
)

sessions = sa.Table(
    "sessions",
    metadata,
    id_column(primary_key=True),
    id_column("user_id"),
    sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    optional_text("ip_address_hash"),
    optional_text("user_agent_hash"),
    created_at(),
    sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
    sa.Index("ix_sessions_user_id_expires_at", "user_id", "expires_at"),
)

projects = sa.Table(
    "projects",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    required_text("name"),
    required_text("slug"),
    required_text("document_type", 32),
    sa.Column("description", sa.Text(), nullable=True),
    required_text("environment", 32),
    id_column("created_by_user_id"),
    json_column("retention_policy_json"),
    created_at(),
    updated_at(),
    sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
    enum_check("document_type", ("invoice", "statement", "contract", "form", "drawing", "custom")),
    enum_check("environment", ("development", "staging", "production", "benchmark")),
    non_empty("name"),
    non_empty("slug"),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
    sa.UniqueConstraint("organization_id", "slug"),
    sa.Index("ix_projects_organization_id_archived_at", "organization_id", "archived_at"),
)

api_keys = sa.Table(
    "api_keys",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id", nullable=True),
    required_text("name"),
    required_text("key_hash"),
    json_column("scopes_json"),
    sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
    id_column("created_by_user_id"),
    created_at(),
    sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
    sa.Index("ix_api_keys_organization_id_project_id", "organization_id", "project_id"),
    sa.Index("ix_api_keys_key_hash", "key_hash"),
)

documents = sa.Table(
    "documents",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id"),
    required_text("filename"),
    required_text("mime_type", 128),
    id_column("storage_artifact_id", nullable=True),
    required_text("checksum", 256),
    sa.Column("page_count", sa.Integer(), nullable=False),
    required_text("status", 32),
    json_column("metadata_json"),
    created_at(),
    updated_at(),
    positive("page_count"),
    enum_check(
        "status", ("uploaded", "rendering", "partially_ready", "ready", "failed", "archived")
    ),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.Index("ix_documents_project_id_created_at", "project_id", "created_at"),
    sa.Index("ix_documents_project_id_status", "project_id", "status"),
    sa.Index("uq_documents_project_id_checksum", "project_id", "checksum", unique=True),
)

pages = sa.Table(
    "pages",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id"),
    id_column("document_id"),
    sa.Column("page_number", sa.Integer(), nullable=False),
    sa.Column("width", sa.Integer(), nullable=False),
    sa.Column("height", sa.Integer(), nullable=False),
    sa.Column("rotation", sa.Integer(), nullable=False),
    required_text("render_status", 32),
    id_column("image_artifact_id", nullable=True),
    id_column("thumbnail_artifact_id", nullable=True),
    id_column("text_layer_artifact_id", nullable=True),
    created_at(),
    positive("page_number"),
    positive("width"),
    positive("height"),
    sa.CheckConstraint("rotation in (0, 90, 180, 270)", name="rotation_valid"),
    enum_check("render_status", ("queued", "rendering", "ready", "failed")),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
    sa.UniqueConstraint("document_id", "page_number"),
    sa.Index("ix_pages_project_id_render_status", "project_id", "render_status"),
)

artifacts = sa.Table(
    "artifacts",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id", nullable=True),
    id_column("document_id", nullable=True),
    id_column("page_id", nullable=True),
    id_column("ocr_run_id", nullable=True),
    required_text("kind", 64),
    required_text("storage_uri", 1024),
    required_text("content_type", 128),
    sa.Column("byte_size", sa.BigInteger(), nullable=False),
    required_text("checksum", 256),
    sa.Column("artifact_version", sa.Integer(), nullable=False),
    required_text("producer_type", 64),
    required_text("producer_version"),
    optional_text("logical_role"),
    optional_text("encryption_key_ref"),
    sa.Column("retention_expires_at", sa.DateTime(timezone=True), nullable=True),
    created_at(),
    non_negative("byte_size"),
    positive("artifact_version"),
    enum_check(
        "kind",
        (
            "original_document",
            "page_image",
            "thumbnail",
            "raw_trace",
            "normalized_trace",
            "table_cells",
            "report_export",
            "prompt_input",
            "ai_output",
        ),
    ),
    enum_check(
        "producer_type",
        (
            "upload",
            "renderer",
            "preprocessor",
            "trace_ingestion",
            "adapter_plugin",
            "validator_plugin",
            "ai_debugger",
            "reporter",
        ),
    ),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["page_id"], ["pages.id"], ondelete="CASCADE"),
    sa.Index("ix_artifacts_project_id_kind_created_at", "project_id", "kind", "created_at"),
    sa.Index("ix_artifacts_document_id_kind", "document_id", "kind"),
    sa.Index("ix_artifacts_ocr_run_id_kind", "ocr_run_id", "kind"),
)

artifact_lineage = sa.Table(
    "artifact_lineage",
    metadata,
    id_column("parent_artifact_id", primary_key=True),
    id_column("child_artifact_id", primary_key=True),
    required_text("relationship", 64),
    created_at(),
    enum_check(
        "relationship",
        (
            "rendered_from",
            "preprocessed_from",
            "normalized_from",
            "extracted_from",
            "validated_from",
            "reported_from",
        ),
    ),
    sa.CheckConstraint("parent_artifact_id <> child_artifact_id", name="different_artifacts"),
    sa.ForeignKeyConstraint(["parent_artifact_id"], ["artifacts.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["child_artifact_id"], ["artifacts.id"], ondelete="CASCADE"),
    sa.Index("ix_artifact_lineage_child_artifact_id", "child_artifact_id"),
)

prompt_versions = sa.Table(
    "prompt_versions",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id"),
    required_text("name"),
    required_text("version_key"),
    id_column("template_text_artifact_id", nullable=True),
    required_text("template_hash", 256),
    json_column("input_schema_json"),
    json_column("model_defaults_json"),
    id_column("created_by_user_id"),
    created_at(),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
    sa.UniqueConstraint("project_id", "version_key"),
    sa.Index("ix_prompt_versions_project_id_created_at", "project_id", "created_at"),
)

schema_versions = sa.Table(
    "schema_versions",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id"),
    required_text("name"),
    required_text("version_key"),
    id_column("schema_json_artifact_id", nullable=True),
    required_text("schema_hash", 256),
    id_column("created_by_user_id"),
    created_at(),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
    sa.UniqueConstraint("project_id", "version_key"),
)

plugin_packages = sa.Table(
    "plugin_packages",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id", nullable=True),
    required_text("name"),
    required_text("package_type", 64),
    required_text("publisher"),
    required_text("trust_level", 64),
    created_at(),
    enum_check(
        "package_type",
        ("ocr_adapter", "validator", "metric", "exporter", "business_rule_template"),
    ),
    enum_check("trust_level", ("platform", "organization", "sandboxed_customer")),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.UniqueConstraint("organization_id", "name"),
)

plugin_versions = sa.Table(
    "plugin_versions",
    metadata,
    id_column(primary_key=True),
    id_column("plugin_package_id"),
    required_text("version"),
    id_column("manifest_json_artifact_id", nullable=True),
    id_column("package_artifact_id", nullable=True),
    required_text("input_schema_version"),
    required_text("output_schema_version"),
    required_text("signature_status", 32),
    sa.Column("enabled", sa.Boolean(), nullable=False),
    created_at(),
    enum_check("signature_status", ("unsigned", "signed", "revoked")),
    sa.ForeignKeyConstraint(["plugin_package_id"], ["plugin_packages.id"], ondelete="CASCADE"),
    sa.UniqueConstraint("plugin_package_id", "version"),
    sa.Index("ix_plugin_versions_plugin_package_id_enabled", "plugin_package_id", "enabled"),
)

pipeline_versions = sa.Table(
    "pipeline_versions",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id"),
    required_text("name"),
    required_text("version_key"),
    required_text("engine_name"),
    required_text("engine_version"),
    id_column("prompt_version_id", nullable=True),
    id_column("schema_version_id", nullable=True),
    id_column("adapter_plugin_version_id", nullable=True),
    optional_text("code_version"),
    json_column("config_json"),
    created_at(),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["prompt_version_id"], ["prompt_versions.id"], ondelete="RESTRICT"),
    sa.ForeignKeyConstraint(["schema_version_id"], ["schema_versions.id"], ondelete="RESTRICT"),
    sa.ForeignKeyConstraint(
        ["adapter_plugin_version_id"], ["plugin_versions.id"], ondelete="RESTRICT"
    ),
    sa.UniqueConstraint("project_id", "version_key"),
    sa.Index("ix_pipeline_versions_prompt_version_id", "prompt_version_id"),
    sa.Index("ix_pipeline_versions_schema_version_id", "schema_version_id"),
)

ocr_runs = sa.Table(
    "ocr_runs",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id"),
    id_column("document_id"),
    id_column("pipeline_version_id", nullable=True),
    optional_text("external_run_id"),
    required_text("engine_name"),
    required_text("engine_version"),
    id_column("adapter_plugin_version_id", nullable=True),
    required_text("status", 32),
    sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    id_column("raw_output_artifact_id", nullable=True),
    id_column("normalized_output_artifact_id", nullable=True),
    sa.Column("cost_cents", sa.Integer(), nullable=True),
    sa.Column("latency_ms", sa.Integer(), nullable=True),
    optional_text("error_code"),
    sa.Column("error_message", sa.Text(), nullable=True),
    created_at(),
    enum_check("status", ("queued", "running", "succeeded", "failed", "canceled")),
    non_negative("cost_cents"),
    non_negative("latency_ms"),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["pipeline_version_id"], ["pipeline_versions.id"], ondelete="RESTRICT"),
    sa.ForeignKeyConstraint(
        ["adapter_plugin_version_id"], ["plugin_versions.id"], ondelete="RESTRICT"
    ),
    sa.Index(
        "uq_ocr_runs_project_id_external_run_id",
        "project_id",
        "external_run_id",
        unique=True,
        postgresql_where=sa.text("external_run_id is not null"),
    ),
    sa.Index("ix_ocr_runs_document_id_created_at", "document_id", "created_at"),
    sa.Index("ix_ocr_runs_project_id_status_created_at", "project_id", "status", "created_at"),
    sa.Index("ix_ocr_runs_pipeline_version_id_created_at", "pipeline_version_id", "created_at"),
    sa.Index("ix_ocr_runs_adapter_plugin_version_id", "adapter_plugin_version_id"),
)

extracted_fields = sa.Table(
    "extracted_fields",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id"),
    id_column("document_id"),
    id_column("ocr_run_id"),
    id_column("page_id", nullable=True),
    required_text("field_key"),
    required_text("field_label"),
    sa.Column("value_text", sa.Text(), nullable=True),
    json_column("normalized_value", nullable=True),
    required_text("value_type", 32),
    sa.Column("confidence", sa.Numeric(5, 4), nullable=True),
    id_column("bbox_id", nullable=True),
    json_column("source_json", nullable=True),
    created_at(),
    enum_check(
        "value_type", ("string", "number", "currency", "date", "boolean", "address", "json")
    ),
    sa.CheckConstraint(
        "confidence is null or (confidence >= 0 and confidence <= 1)", name="confidence_range"
    ),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["ocr_run_id"], ["ocr_runs.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["page_id"], ["pages.id"], ondelete="CASCADE"),
    sa.Index("ix_extracted_fields_ocr_run_id_field_key", "ocr_run_id", "field_key"),
    sa.Index("ix_extracted_fields_project_id_field_key", "project_id", "field_key"),
)

bounding_boxes = sa.Table(
    "bounding_boxes",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id"),
    id_column("ocr_run_id"),
    id_column("page_id"),
    required_text("kind", 32),
    optional_text("label"),
    sa.Column("text", sa.Text(), nullable=True),
    sa.Column("confidence", sa.Numeric(5, 4), nullable=True),
    sa.Column("x", sa.Numeric(10, 6), nullable=False),
    sa.Column("y", sa.Numeric(10, 6), nullable=False),
    sa.Column("width", sa.Numeric(10, 6), nullable=False),
    sa.Column("height", sa.Numeric(10, 6), nullable=False),
    optional_text("source_ref"),
    created_at(),
    enum_check(
        "kind", ("word", "line", "paragraph", "field", "table_cell", "signature", "checkbox")
    ),
    sa.CheckConstraint(
        "confidence is null or (confidence >= 0 and confidence <= 1)", name="confidence_range"
    ),
    sa.CheckConstraint(
        "x >= 0 and y >= 0 and width > 0 and height > 0", name="bbox_dimensions_valid"
    ),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["ocr_run_id"], ["ocr_runs.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["page_id"], ["pages.id"], ondelete="CASCADE"),
    sa.Index("ix_bounding_boxes_ocr_run_id_page_id", "ocr_run_id", "page_id"),
    sa.Index("ix_bounding_boxes_page_id_kind", "page_id", "kind"),
)

tables = sa.Table(
    "tables",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id"),
    id_column("ocr_run_id"),
    id_column("page_id"),
    optional_text("label"),
    sa.Column("row_count", sa.Integer(), nullable=False),
    sa.Column("column_count", sa.Integer(), nullable=False),
    json_column("bbox_json", nullable=True),
    id_column("cells_artifact_id", nullable=True),
    sa.Column("confidence", sa.Numeric(5, 4), nullable=True),
    created_at(),
    non_negative("row_count"),
    non_negative("column_count"),
    sa.CheckConstraint(
        "confidence is null or (confidence >= 0 and confidence <= 1)", name="confidence_range"
    ),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["ocr_run_id"], ["ocr_runs.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["page_id"], ["pages.id"], ondelete="CASCADE"),
    sa.Index("ix_tables_ocr_run_id_page_id", "ocr_run_id", "page_id"),
)

datasets = sa.Table(
    "datasets",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id"),
    required_text("name"),
    sa.Column("description", sa.Text(), nullable=True),
    required_text("purpose", 32),
    id_column("created_by_user_id"),
    created_at(),
    updated_at(),
    enum_check(
        "purpose", ("golden", "regression", "production_sample", "stress", "synthetic", "custom")
    ),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
    sa.UniqueConstraint("project_id", "name"),
)

dataset_versions = sa.Table(
    "dataset_versions",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id"),
    id_column("dataset_id"),
    required_text("version_key"),
    json_column("selection_rule_json"),
    sa.Column("document_count", sa.Integer(), nullable=False),
    required_text("selection_hash", 256),
    sa.Column("frozen_at", sa.DateTime(timezone=True), nullable=False),
    id_column("created_by_user_id"),
    created_at(),
    non_negative("document_count"),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["dataset_id"], ["datasets.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
    sa.UniqueConstraint("dataset_id", "version_key"),
    sa.Index("ix_dataset_versions_project_id_frozen_at", "project_id", "frozen_at"),
)

dataset_version_documents = sa.Table(
    "dataset_version_documents",
    metadata,
    id_column("dataset_version_id", primary_key=True),
    id_column("document_id", primary_key=True),
    created_at(),
    sa.ForeignKeyConstraint(["dataset_version_id"], ["dataset_versions.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
    sa.Index("ix_dataset_version_documents_document_id", "document_id"),
)

ground_truth_sets = sa.Table(
    "ground_truth_sets",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id"),
    id_column("dataset_version_id"),
    required_text("version_key"),
    id_column("schema_version_id"),
    required_text("status", 32),
    json_column("coverage_json"),
    id_column("created_by_user_id"),
    sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
    created_at(),
    enum_check("status", ("draft", "locked", "archived")),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["dataset_version_id"], ["dataset_versions.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["schema_version_id"], ["schema_versions.id"], ondelete="RESTRICT"),
    sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
    sa.UniqueConstraint("dataset_version_id", "version_key"),
    sa.Index(
        "ix_ground_truth_sets_project_id_status_created_at", "project_id", "status", "created_at"
    ),
)

ground_truth_records = sa.Table(
    "ground_truth_records",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id"),
    id_column("ground_truth_set_id"),
    id_column("document_id"),
    id_column("page_id", nullable=True),
    required_text("field_key"),
    json_column("expected_value"),
    required_text("value_type", 32),
    json_column("bbox_json", nullable=True),
    required_text("source", 32),
    id_column("created_by_user_id"),
    created_at(),
    updated_at(),
    enum_check(
        "value_type", ("string", "number", "currency", "date", "boolean", "address", "json")
    ),
    enum_check("source", ("human", "imported", "synthetic")),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["ground_truth_set_id"], ["ground_truth_sets.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["page_id"], ["pages.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
    sa.UniqueConstraint("ground_truth_set_id", "document_id", "field_key"),
    sa.Index("ix_ground_truth_records_project_id_field_key", "project_id", "field_key"),
)

validators = sa.Table(
    "validators",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id"),
    required_text("name"),
    required_text("type", 64),
    required_text("scope", 32),
    required_text("severity", 32),
    json_column("config_json"),
    id_column("plugin_version_id", nullable=True),
    sa.Column("enabled", sa.Boolean(), nullable=False),
    sa.Column("version", sa.Integer(), nullable=False),
    created_at(),
    updated_at(),
    positive("version"),
    enum_check(
        "type",
        (
            "required_field",
            "regex",
            "date",
            "subtotal",
            "layout",
            "reading_order",
            "currency",
            "consistency",
            "duplicate",
            "integrity",
            "custom",
        ),
    ),
    enum_check("scope", ("field", "table", "page", "document", "run")),
    enum_check("severity", ("info", "warning", "error", "critical")),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["plugin_version_id"], ["plugin_versions.id"], ondelete="RESTRICT"),
    sa.Index("ix_validators_project_id_enabled_type", "project_id", "enabled", "type"),
    sa.Index("ix_validators_plugin_version_id", "plugin_version_id"),
)

business_rules = sa.Table(
    "business_rules",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id"),
    required_text("name"),
    required_text("rule_type", 64),
    json_column("config_json"),
    id_column("plugin_version_id", nullable=True),
    required_text("severity", 32),
    sa.Column("enabled", sa.Boolean(), nullable=False),
    sa.Column("version", sa.Integer(), nullable=False),
    id_column("created_by_user_id"),
    created_at(),
    updated_at(),
    positive("version"),
    enum_check(
        "rule_type",
        ("reconciliation", "required_section", "cross_document", "external_lookup", "escalation"),
    ),
    enum_check("severity", ("info", "warning", "error", "critical")),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["plugin_version_id"], ["plugin_versions.id"], ondelete="RESTRICT"),
    sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
    sa.Index(
        "ix_business_rules_project_id_enabled_rule_type", "project_id", "enabled", "rule_type"
    ),
)

experiments = sa.Table(
    "experiments",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id"),
    required_text("name"),
    sa.Column("hypothesis", sa.Text(), nullable=True),
    id_column("baseline_pipeline_version_id"),
    json_column("candidate_pipeline_version_ids_json"),
    id_column("dataset_version_id"),
    id_column("ground_truth_set_id"),
    required_text("status", 32),
    id_column("created_by_user_id"),
    created_at(),
    updated_at(),
    enum_check("status", ("draft", "running", "completed", "archived")),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(
        ["baseline_pipeline_version_id"], ["pipeline_versions.id"], ondelete="RESTRICT"
    ),
    sa.ForeignKeyConstraint(["dataset_version_id"], ["dataset_versions.id"], ondelete="RESTRICT"),
    sa.ForeignKeyConstraint(["ground_truth_set_id"], ["ground_truth_sets.id"], ondelete="RESTRICT"),
    sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
    sa.Index("ix_experiments_project_id_status_created_at", "project_id", "status", "created_at"),
)

metric_definitions = sa.Table(
    "metric_definitions",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id", nullable=True),
    id_column("project_id", nullable=True),
    required_text("name"),
    required_text("version_key"),
    id_column("formula_artifact_id", nullable=True),
    required_text("unit", 32),
    required_text("aggregation", 64),
    json_column("config_schema_json"),
    created_at(),
    enum_check("unit", ("percent", "count", "seconds", "cents", "score")),
    enum_check("aggregation", ("document_weighted", "field_weighted", "page_weighted", "custom")),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.UniqueConstraint("project_id", "name", "version_key"),
)

evaluation_runs = sa.Table(
    "evaluation_runs",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id"),
    required_text("name"),
    id_column("experiment_id", nullable=True),
    id_column("dataset_version_id"),
    id_column("ground_truth_set_id"),
    json_column("pipeline_versions_json"),
    json_column("metric_definition_version_ids_json"),
    json_column("metric_config_json"),
    required_text("status", 32),
    sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    id_column("created_by_user_id"),
    created_at(),
    enum_check("status", ("queued", "running", "succeeded", "failed", "canceled")),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["experiment_id"], ["experiments.id"], ondelete="SET NULL"),
    sa.ForeignKeyConstraint(["dataset_version_id"], ["dataset_versions.id"], ondelete="RESTRICT"),
    sa.ForeignKeyConstraint(["ground_truth_set_id"], ["ground_truth_sets.id"], ondelete="RESTRICT"),
    sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
    sa.Index(
        "ix_evaluation_runs_project_id_status_created_at", "project_id", "status", "created_at"
    ),
    sa.Index(
        "ix_evaluation_runs_dataset_version_id_created_at", "dataset_version_id", "created_at"
    ),
    sa.Index(
        "ix_evaluation_runs_ground_truth_set_id_created_at", "ground_truth_set_id", "created_at"
    ),
)

evaluation_items = sa.Table(
    "evaluation_items",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id"),
    id_column("evaluation_run_id"),
    id_column("document_id"),
    id_column("ocr_run_id"),
    required_text("status", 32),
    sa.Column("error_message", sa.Text(), nullable=True),
    created_at(),
    sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    enum_check("status", ("queued", "running", "succeeded", "failed", "skipped")),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["evaluation_run_id"], ["evaluation_runs.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["ocr_run_id"], ["ocr_runs.id"], ondelete="CASCADE"),
    sa.UniqueConstraint("evaluation_run_id", "document_id", "ocr_run_id"),
    sa.Index("ix_evaluation_items_document_id", "document_id"),
)

metrics = sa.Table(
    "metrics",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id"),
    id_column("document_id", nullable=True),
    id_column("ocr_run_id", nullable=True),
    id_column("evaluation_run_id", nullable=True),
    required_text("name"),
    id_column("metric_definition_version_id", nullable=True),
    sa.Column("value", sa.Numeric(18, 6), nullable=False),
    required_text("unit", 32),
    json_column("dimension_json", nullable=True),
    created_at(),
    enum_check("unit", ("percent", "count", "seconds", "cents", "score")),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["ocr_run_id"], ["ocr_runs.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["evaluation_run_id"], ["evaluation_runs.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(
        ["metric_definition_version_id"], ["metric_definitions.id"], ondelete="RESTRICT"
    ),
    sa.Index("ix_metrics_project_id_name_created_at", "project_id", "name", "created_at"),
    sa.Index("ix_metrics_evaluation_run_id_name", "evaluation_run_id", "name"),
    sa.Index("ix_metrics_ocr_run_id_name", "ocr_run_id", "name"),
)

error_categories = sa.Table(
    "error_categories",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id"),
    required_text("name"),
    sa.Column("description", sa.Text(), nullable=True),
    required_text("default_severity", 32),
    created_at(),
    enum_check("default_severity", ("info", "warning", "error", "critical")),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.UniqueConstraint("project_id", "name"),
)

validation_results = sa.Table(
    "validation_results",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id"),
    id_column("document_id"),
    id_column("ocr_run_id"),
    id_column("validator_id", nullable=True),
    id_column("business_rule_id", nullable=True),
    id_column("plugin_version_id", nullable=True),
    id_column("error_category_id", nullable=True),
    required_text("status", 32),
    required_text("severity", 32),
    sa.Column("message", sa.Text(), nullable=False),
    json_column("evidence_json"),
    created_at(),
    enum_check("status", ("passed", "failed", "skipped", "error")),
    enum_check("severity", ("info", "warning", "error", "critical")),
    sa.CheckConstraint(
        "validator_id is not null or business_rule_id is not null",
        name="has_validator_or_business_rule",
    ),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["ocr_run_id"], ["ocr_runs.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["validator_id"], ["validators.id"], ondelete="RESTRICT"),
    sa.ForeignKeyConstraint(["business_rule_id"], ["business_rules.id"], ondelete="RESTRICT"),
    sa.ForeignKeyConstraint(["plugin_version_id"], ["plugin_versions.id"], ondelete="RESTRICT"),
    sa.ForeignKeyConstraint(["error_category_id"], ["error_categories.id"], ondelete="SET NULL"),
    sa.Index(
        "ix_validation_results_ocr_run_id_status_severity", "ocr_run_id", "status", "severity"
    ),
    sa.Index(
        "ix_validation_results_project_id_status_created_at", "project_id", "status", "created_at"
    ),
    sa.Index("ix_validation_results_error_category_id", "error_category_id"),
    sa.Index("ix_validation_results_plugin_version_id", "plugin_version_id"),
)

comments = sa.Table(
    "comments",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id"),
    id_column("document_id", nullable=True),
    id_column("page_id", nullable=True),
    id_column("ocr_run_id", nullable=True),
    id_column("validation_result_id", nullable=True),
    id_column("author_user_id"),
    sa.Column("body", sa.Text(), nullable=False),
    sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    created_at(),
    updated_at(),
    non_empty("body"),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["page_id"], ["pages.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["ocr_run_id"], ["ocr_runs.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(
        ["validation_result_id"], ["validation_results.id"], ondelete="CASCADE"
    ),
    sa.ForeignKeyConstraint(["author_user_id"], ["users.id"], ondelete="RESTRICT"),
    sa.Index("ix_comments_project_id_created_at", "project_id", "created_at"),
    sa.Index("ix_comments_document_id_created_at", "document_id", "created_at"),
    sa.Index("ix_comments_validation_result_id", "validation_result_id"),
)

ai_analyses = sa.Table(
    "ai_analyses",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id"),
    id_column("document_id"),
    id_column("ocr_run_id", nullable=True),
    id_column("validation_result_id", nullable=True),
    id_column("prompt_version_id", nullable=True),
    required_text("model_name"),
    optional_text("model_version"),
    id_column("input_artifact_id"),
    id_column("output_artifact_id"),
    sa.Column("summary", sa.Text(), nullable=False),
    json_column("citations_json"),
    id_column("created_by_user_id"),
    created_at(),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["ocr_run_id"], ["ocr_runs.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(
        ["validation_result_id"], ["validation_results.id"], ondelete="CASCADE"
    ),
    sa.ForeignKeyConstraint(["prompt_version_id"], ["prompt_versions.id"], ondelete="RESTRICT"),
    sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
    sa.Index("ix_ai_analyses_ocr_run_id_created_at", "ocr_run_id", "created_at"),
    sa.Index(
        "ix_ai_analyses_validation_result_id_created_at", "validation_result_id", "created_at"
    ),
)

prompt_executions = sa.Table(
    "prompt_executions",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id"),
    id_column("prompt_version_id"),
    id_column("ocr_run_id", nullable=True),
    id_column("ai_analysis_id", nullable=True),
    required_text("model_name"),
    optional_text("model_version"),
    json_column("model_parameters_json"),
    id_column("input_artifact_id"),
    id_column("output_artifact_id"),
    json_column("token_usage_json", nullable=True),
    sa.Column("cost_cents", sa.Integer(), nullable=True),
    created_at(),
    non_negative("cost_cents"),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["prompt_version_id"], ["prompt_versions.id"], ondelete="RESTRICT"),
    sa.ForeignKeyConstraint(["ocr_run_id"], ["ocr_runs.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["ai_analysis_id"], ["ai_analyses.id"], ondelete="CASCADE"),
    sa.Index(
        "ix_prompt_executions_prompt_version_id_created_at", "prompt_version_id", "created_at"
    ),
    sa.Index("ix_prompt_executions_ocr_run_id_created_at", "ocr_run_id", "created_at"),
)

reports = sa.Table(
    "reports",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id"),
    required_text("name"),
    required_text("type", 64),
    required_text("status", 32),
    json_column("parameters_json"),
    id_column("artifact_id", nullable=True),
    id_column("created_by_user_id"),
    created_at(),
    enum_check("type", ("evaluation", "production_quality", "audit", "customer_summary")),
    enum_check("status", ("draft", "generating", "ready", "failed")),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
    sa.Index("ix_reports_project_id_type_created_at", "project_id", "type", "created_at"),
)

report_metrics = sa.Table(
    "report_metrics",
    metadata,
    id_column("report_id", primary_key=True),
    id_column("metric_id", primary_key=True),
    created_at(),
    sa.ForeignKeyConstraint(["report_id"], ["reports.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["metric_id"], ["metrics.id"], ondelete="CASCADE"),
    sa.Index("ix_report_metrics_metric_id", "metric_id"),
)

jobs = sa.Table(
    "jobs",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id"),
    required_text("job_type", 32),
    required_text("resource_type", 64),
    required_text("resource_id", ID_LENGTH),
    required_text("status", 32),
    sa.Column("attempt", sa.Integer(), nullable=False),
    sa.Column("max_attempts", sa.Integer(), nullable=False),
    optional_text("idempotency_key"),
    json_column("progress_json", nullable=True),
    required_text("correlation_id"),
    optional_text("error_code"),
    sa.Column("error_message", sa.Text(), nullable=True),
    created_at(),
    sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    enum_check(
        "job_type",
        ("rendering", "ingestion", "ocr", "validation", "evaluation", "ai_debug", "reporting"),
    ),
    enum_check("status", ("queued", "running", "succeeded", "failed", "canceled")),
    non_negative("attempt"),
    positive("max_attempts"),
    sa.CheckConstraint("attempt <= max_attempts", name="attempt_not_over_max"),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.Index("ix_jobs_project_id_status_created_at", "project_id", "status", "created_at"),
    sa.Index("ix_jobs_correlation_id", "correlation_id"),
    sa.Index(
        "uq_jobs_project_id_idempotency_key",
        "project_id",
        "idempotency_key",
        unique=True,
        postgresql_where=sa.text("idempotency_key is not null"),
    ),
)

outbox_events = sa.Table(
    "outbox_events",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id", nullable=True),
    required_text("event_type"),
    required_text("aggregate_type"),
    required_text("aggregate_id", ID_LENGTH),
    json_column("payload_json"),
    required_text("status", 32),
    sa.Column("attempt", sa.Integer(), nullable=False),
    created_at(),
    sa.Column("dispatched_at", sa.DateTime(timezone=True), nullable=True),
    enum_check("status", ("pending", "dispatched", "failed")),
    non_negative("attempt"),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.Index("ix_outbox_events_status_created_at", "status", "created_at"),
    sa.Index("ix_outbox_events_aggregate_type_aggregate_id", "aggregate_type", "aggregate_id"),
)

audit_logs = sa.Table(
    "audit_logs",
    metadata,
    id_column(primary_key=True),
    id_column("organization_id"),
    id_column("project_id", nullable=True),
    id_column("actor_user_id", nullable=True),
    id_column("api_key_id", nullable=True),
    required_text("action"),
    required_text("resource_type", 64),
    required_text("resource_id", ID_LENGTH),
    json_column("metadata_json"),
    created_at(),
    sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
    sa.ForeignKeyConstraint(["api_key_id"], ["api_keys.id"], ondelete="SET NULL"),
    sa.Index("ix_audit_logs_organization_id_created_at", "organization_id", "created_at"),
    sa.Index("ix_audit_logs_project_id_created_at", "project_id", "created_at"),
    sa.Index("ix_audit_logs_resource_type_resource_id", "resource_type", "resource_id"),
)

_LATE_FOREIGN_KEYS = (
    (documents, ["storage_artifact_id"], ["artifacts.id"]),
    (pages, ["image_artifact_id"], ["artifacts.id"]),
    (pages, ["thumbnail_artifact_id"], ["artifacts.id"]),
    (pages, ["text_layer_artifact_id"], ["artifacts.id"]),
    (artifacts, ["ocr_run_id"], ["ocr_runs.id"]),
    (prompt_versions, ["template_text_artifact_id"], ["artifacts.id"]),
    (schema_versions, ["schema_json_artifact_id"], ["artifacts.id"]),
    (plugin_versions, ["manifest_json_artifact_id"], ["artifacts.id"]),
    (plugin_versions, ["package_artifact_id"], ["artifacts.id"]),
    (ocr_runs, ["raw_output_artifact_id"], ["artifacts.id"]),
    (ocr_runs, ["normalized_output_artifact_id"], ["artifacts.id"]),
    (extracted_fields, ["bbox_id"], ["bounding_boxes.id"]),
    (tables, ["cells_artifact_id"], ["artifacts.id"]),
    (metric_definitions, ["formula_artifact_id"], ["artifacts.id"]),
    (ai_analyses, ["input_artifact_id"], ["artifacts.id"]),
    (ai_analyses, ["output_artifact_id"], ["artifacts.id"]),
    (prompt_executions, ["input_artifact_id"], ["artifacts.id"]),
    (prompt_executions, ["output_artifact_id"], ["artifacts.id"]),
    (reports, ["artifact_id"], ["artifacts.id"]),
)

for table, local_cols, remote_cols in _LATE_FOREIGN_KEYS:
    table.append_constraint(
        sa.ForeignKeyConstraint(local_cols, remote_cols, use_alter=True, ondelete="RESTRICT")
    )
