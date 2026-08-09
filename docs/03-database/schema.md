# Database Schema

## Design Principles

- Postgres is the system of record for identity, metadata, normalized entities, metrics, authorization, audit, and job state.
- Object storage holds large binary and JSON artifacts. The `artifacts` table is the catalog and access-control bridge.
- All tenant-scoped tables include `organization_id`; most product tables also include `project_id`.
- OCR runs, evaluation runs, raw traces, prompt versions, and normalized artifacts are immutable once completed.
- Hot list endpoints use cursor pagination and indexes that start with tenant and project identifiers.
- Benchmark reproducibility depends on explicit dataset versions, ground-truth sets, metric definitions, prompt versions, schema versions, plugin versions, and artifact lineage.
- P03 stores entity identifiers as bounded strings so persistence can round-trip the P02 typed identifier semantics exactly. A future UUID-only identifier strategy would require an ADR and migration plan.

## organizations

- `id`: primary key.
- `name`: organization display name.
- `slug`: globally unique slug.
- `plan`: free, team, enterprise.
- `created_at`, `updated_at`.

Indexes:

- Unique index on `slug`.

## users

- `id`: primary key.
- `email`: unique login identifier.
- `name`: display name.
- `status`: active, invited, disabled.
- `created_at`, `updated_at`.

Indexes:

- Unique index on lowercased `email`.

## memberships

- `id`: primary key.
- `organization_id`.
- `user_id`.
- `role`: owner, admin, engineer, reviewer, viewer.
- `created_at`, `updated_at`.

Indexes:

- Unique index on `organization_id, user_id`.
- Index on `user_id`.

## sessions

- `id`: primary key.
- `user_id`.
- `expires_at`.
- `ip_address_hash`.
- `user_agent_hash`.
- `created_at`, `revoked_at`.

Indexes:

- Index on `user_id, expires_at`.

## projects

- `id`: primary key.
- `organization_id`: tenant boundary.
- `name`: project name.
- `slug`: unique within organization.
- `document_type`: invoice, statement, contract, form, drawing, or custom.
- `description`: project purpose.
- `environment`: development, staging, production, benchmark.
- `created_by_user_id`: owner.
- `retention_policy_json`: retention settings.
- `created_at`, `updated_at`, `archived_at`.

Indexes:

- Unique index on `organization_id, slug`.
- Index on `organization_id, archived_at`.

## api_keys

- `id`: primary key.
- `organization_id`.
- `project_id`: nullable for organization-wide keys.
- `name`.
- `key_hash`: hashed secret.
- `scopes_json`: trace_ingest, read_reports, run_evaluations.
- `last_used_at`.
- `expires_at`.
- `created_by_user_id`.
- `created_at`, `revoked_at`.

Indexes:

- Index on `organization_id, project_id`.
- Index on `key_hash`.

## documents

- `id`: primary key.
- `organization_id`.
- `project_id`.
- `filename`: original filename.
- `mime_type`: file type.
- `storage_artifact_id`: original file artifact.
- `checksum`: duplicate detection.
- `page_count`: number of pages.
- `status`: uploaded, rendering, partially_ready, ready, failed, archived.
- `metadata_json`: customer-defined metadata.
- `created_at`, `updated_at`.

Indexes:

- Index on `project_id, created_at`.
- Index on `project_id, status`.
- Unique optional index on `project_id, checksum` when duplicate blocking is enabled.

## pages

- `id`: primary key.
- `organization_id`.
- `project_id`.
- `document_id`.
- `page_number`: one-based page number.
- `width`, `height`: rendered dimensions.
- `rotation`: detected or assigned rotation.
- `render_status`: queued, rendering, ready, failed.
- `image_artifact_id`.
- `thumbnail_artifact_id`.
- `text_layer_artifact_id`: optional extracted text layer.
- `created_at`.

Indexes:

- Unique index on `document_id, page_number`.
- Index on `project_id, render_status`.

## artifacts

- `id`: primary key.
- `organization_id`.
- `project_id`: nullable for organization artifacts.
- `document_id`: nullable.
- `page_id`: nullable.
- `ocr_run_id`: nullable.
- `kind`: original_document, page_image, thumbnail, raw_trace, normalized_trace, table_cells, report_export, prompt_input, ai_output.
- `storage_uri`.
- `content_type`.
- `byte_size`.
- `checksum`.
- `artifact_version`: monotonically increasing version within a logical artifact group when applicable.
- `producer_type`: upload, renderer, preprocessor, trace_ingestion, adapter_plugin, validator_plugin, ai_debugger, reporter.
- `producer_version`: code, plugin, or service version.
- `encryption_key_ref`: key reference, never the key material.
- `retention_expires_at`: nullable.
- `created_at`.

Indexes:

- Index on `project_id, kind, created_at`.
- Index on `document_id, kind`.
- Index on `ocr_run_id, kind`.

## artifact_lineage

- `parent_artifact_id`.
- `child_artifact_id`.
- `relationship`: rendered_from, preprocessed_from, normalized_from, extracted_from, validated_from, reported_from.
- `created_at`.

Indexes:

- Primary key on `parent_artifact_id, child_artifact_id, relationship`.
- Index on `child_artifact_id`.

## prompt_versions

- `id`: primary key.
- `organization_id`.
- `project_id`.
- `name`.
- `version_key`.
- `template_text_artifact_id`: stored prompt template.
- `template_hash`.
- `input_schema_json`.
- `model_defaults_json`: temperature, max tokens, response format, tool policy.
- `created_by_user_id`.
- `created_at`.

Indexes:

- Unique index on `project_id, version_key`.
- Index on `project_id, created_at`.

## schema_versions

- `id`: primary key.
- `organization_id`.
- `project_id`.
- `name`.
- `version_key`.
- `schema_json_artifact_id`.
- `schema_hash`.
- `created_by_user_id`.
- `created_at`.

Indexes:

- Unique index on `project_id, version_key`.

## plugin_packages

- `id`: primary key.
- `organization_id`: nullable for platform-provided packages.
- `name`.
- `package_type`: ocr_adapter, validator, metric, exporter, business_rule_template.
- `publisher`.
- `trust_level`: platform, organization, sandboxed_customer.
- `created_at`.

Indexes:

- Unique index on `organization_id, name`.

## plugin_versions

- `id`: primary key.
- `plugin_package_id`.
- `version`.
- `manifest_json_artifact_id`.
- `package_artifact_id`.
- `input_schema_version`.
- `output_schema_version`.
- `signature_status`: unsigned, signed, revoked.
- `enabled`.
- `created_at`.

Indexes:

- Unique index on `plugin_package_id, version`.
- Index on `plugin_package_id, enabled`.

## pipeline_versions

- `id`: primary key.
- `organization_id`.
- `project_id`.
- `name`: user-facing name.
- `version_key`: stable API identifier.
- `engine_name`.
- `engine_version`.
- `prompt_version_id`: nullable.
- `schema_version_id`: nullable.
- `adapter_plugin_version_id`: nullable.
- `code_version`: nullable git SHA or release id.
- `config_json`: normalized configuration.
- `created_at`.

Indexes:

- Unique index on `project_id, version_key`.
- Index on `prompt_version_id`.
- Index on `schema_version_id`.

## ocr_runs

- `id`: primary key.
- `organization_id`.
- `project_id`.
- `document_id`.
- `pipeline_version_id`: nullable for legacy imports.
- `external_run_id`: optional customer idempotency reference.
- `engine_name`.
- `engine_version`.
- `adapter_plugin_version_id`: nullable.
- `status`: queued, running, succeeded, failed, canceled.
- `started_at`, `completed_at`.
- `raw_output_artifact_id`.
- `normalized_output_artifact_id`.
- `cost_cents`.
- `latency_ms`.
- `error_code`: sanitized stable code.
- `error_message`: sanitized failure summary.
- `created_at`.

Indexes:

- Unique partial index on `project_id, external_run_id` where `external_run_id` is not null.
- Index on `document_id, created_at`.
- Index on `project_id, status, created_at`.
- Index on `pipeline_version_id, created_at`.
- Index on `adapter_plugin_version_id`.

## extracted_fields

- `id`: primary key.
- `organization_id`.
- `project_id`.
- `document_id`.
- `ocr_run_id`.
- `page_id`: nullable for document-level fields.
- `field_key`: canonical schema key.
- `field_label`: display label.
- `value_text`.
- `normalized_value`.
- `value_type`: string, number, currency, date, boolean, address, json.
- `confidence`.
- `bbox_id`: nullable primary evidence box.
- `source_json`: provider-specific references.
- `created_at`.

Indexes:

- Index on `ocr_run_id, field_key`.
- Index on `project_id, field_key`.

## bounding_boxes

- `id`: primary key.
- `organization_id`.
- `project_id`.
- `ocr_run_id`.
- `page_id`.
- `kind`: word, line, paragraph, field, table_cell, signature, checkbox.
- `label`: optional field or structure label.
- `text`: extracted text when applicable.
- `confidence`: provider confidence.
- `x`, `y`, `width`, `height`: normalized coordinates.
- `source_ref`: raw provider reference.
- `created_at`.

Indexes:

- Index on `ocr_run_id, page_id`.
- Index on `page_id, kind`.

## tables

- `id`: primary key.
- `organization_id`.
- `project_id`.
- `ocr_run_id`.
- `page_id`.
- `label`: table label.
- `row_count`, `column_count`.
- `bbox_json`: table bounds.
- `cells_artifact_id`: large cell payload.
- `confidence`.
- `created_at`.

Indexes:

- Index on `ocr_run_id, page_id`.

## datasets

- `id`: primary key.
- `organization_id`.
- `project_id`.
- `name`.
- `description`.
- `purpose`: golden, regression, production_sample, stress, synthetic, custom.
- `created_by_user_id`.
- `created_at`, `updated_at`.

Indexes:

- Unique index on `project_id, name`.

## dataset_versions

- `id`: primary key.
- `organization_id`.
- `project_id`.
- `dataset_id`.
- `version_key`.
- `selection_rule_json`: tag, metadata, upload batch, or explicit document list rule.
- `document_count`.
- `selection_hash`.
- `frozen_at`.
- `created_by_user_id`.
- `created_at`.

Indexes:

- Unique index on `dataset_id, version_key`.
- Index on `project_id, frozen_at`.

## dataset_version_documents

- `dataset_version_id`.
- `document_id`.
- `created_at`.

Indexes:

- Primary key on `dataset_version_id, document_id`.
- Index on `document_id`.

## ground_truth_sets

- `id`: primary key.
- `organization_id`.
- `project_id`.
- `dataset_version_id`.
- `version_key`.
- `schema_version_id`.
- `status`: draft, locked, archived.
- `coverage_json`: field, table, page, and document coverage.
- `created_by_user_id`.
- `locked_at`: nullable.
- `created_at`.

Indexes:

- Unique index on `dataset_version_id, version_key`.
- Index on `project_id, status, created_at`.

## ground_truth_records

- `id`: primary key.
- `organization_id`.
- `project_id`.
- `ground_truth_set_id`.
- `document_id`.
- `page_id`: nullable.
- `field_key`.
- `expected_value`.
- `value_type`.
- `bbox_json`: optional expected location.
- `source`: human, imported, synthetic.
- `created_by_user_id`.
- `created_at`, `updated_at`.

Indexes:

- Unique index on `ground_truth_set_id, document_id, field_key`.
- Index on `project_id, field_key`.

## validators

- `id`: primary key.
- `organization_id`.
- `project_id`.
- `name`: validator name.
- `type`: required_field, regex, date, subtotal, layout, reading_order, currency, consistency, duplicate, integrity, custom.
- `scope`: field, table, page, document, run.
- `severity`: info, warning, error, critical.
- `config_json`: validator configuration.
- `plugin_version_id`: nullable.
- `enabled`.
- `version`: monotonically increasing configuration version.
- `created_at`, `updated_at`.

Indexes:

- Index on `project_id, enabled, type`.
- Index on `plugin_version_id`.

## business_rules

- `id`: primary key.
- `organization_id`.
- `project_id`.
- `name`.
- `rule_type`: reconciliation, required_section, cross_document, external_lookup, escalation.
- `config_json`.
- `plugin_version_id`: nullable for custom integrations.
- `severity`.
- `enabled`.
- `version`.
- `created_by_user_id`.
- `created_at`, `updated_at`.

Indexes:

- Index on `project_id, enabled, rule_type`.

## evaluation_runs

- `id`: primary key.
- `organization_id`.
- `project_id`.
- `name`: benchmark name.
- `experiment_id`: nullable.
- `dataset_version_id`.
- `ground_truth_set_id`.
- `pipeline_versions_json`: compared versions.
- `metric_definition_version_ids_json`.
- `metric_config_json`.
- `status`: queued, running, succeeded, failed, canceled.
- `started_at`, `completed_at`.
- `created_by_user_id`.
- `created_at`.

Indexes:

- Index on `project_id, status, created_at`.
- Index on `dataset_version_id, created_at`.
- Index on `ground_truth_set_id, created_at`.

## experiments

- `id`: primary key.
- `organization_id`.
- `project_id`.
- `name`.
- `hypothesis`.
- `baseline_pipeline_version_id`.
- `candidate_pipeline_version_ids_json`.
- `dataset_version_id`.
- `ground_truth_set_id`.
- `status`: draft, running, completed, archived.
- `created_by_user_id`.
- `created_at`, `updated_at`.

Indexes:

- Index on `project_id, status, created_at`.

## evaluation_items

- `id`: primary key.
- `organization_id`.
- `project_id`.
- `evaluation_run_id`.
- `document_id`.
- `ocr_run_id`.
- `status`: queued, running, succeeded, failed, skipped.
- `error_message`: nullable sanitized failure summary.
- `created_at`, `completed_at`.

Indexes:

- Unique index on `evaluation_run_id, document_id, ocr_run_id`.
- Index on `document_id`.

## metrics

- `id`: primary key.
- `organization_id`.
- `project_id`.
- `document_id`: nullable for aggregate metrics.
- `ocr_run_id`: nullable for evaluation aggregates.
- `evaluation_run_id`: nullable.
- `name`: metric name.
- `metric_definition_version_id`: nullable for legacy imports.
- `value`: numeric value.
- `unit`: percent, count, seconds, cents, score.
- `dimension_json`: document type, field, engine, version.
- `created_at`.

Indexes:

- Index on `project_id, name, created_at`.
- Index on `evaluation_run_id, name`.
- Index on `ocr_run_id, name`.

## metric_definitions

- `id`: primary key.
- `organization_id`: nullable for platform metrics.
- `project_id`: nullable for platform metrics.
- `name`.
- `version_key`.
- `formula_artifact_id`: optional artifact for executable or documented formula.
- `unit`.
- `aggregation`: document_weighted, field_weighted, page_weighted, custom.
- `config_schema_json`.
- `created_at`.

Indexes:

- Unique index on `project_id, name, version_key`.

## validation_results

- `id`: primary key.
- `organization_id`.
- `project_id`.
- `document_id`.
- `ocr_run_id`.
- `validator_id`: nullable for business-rule results.
- `business_rule_id`: nullable.
- `plugin_version_id`: nullable.
- `error_category_id`: nullable.
- `status`: passed, failed, skipped, error.
- `severity`: inherited or escalated severity.
- `message`: reviewer-facing explanation.
- `evidence_json`: field ids, box ids, page ids, and values.
- `created_at`.

Indexes:

- Index on `ocr_run_id, status, severity`.
- Index on `project_id, status, created_at`.
- Index on `error_category_id`.
- Index on `plugin_version_id`.

## error_categories

- `id`: primary key.
- `organization_id`.
- `project_id`.
- `name`: category name.
- `description`: category meaning.
- `default_severity`.
- `created_at`.

Indexes:

- Unique index on `project_id, name`.

## comments

- `id`: primary key.
- `organization_id`.
- `project_id`.
- `document_id`: nullable.
- `page_id`: nullable.
- `ocr_run_id`: nullable.
- `validation_result_id`: nullable.
- `author_user_id`.
- `body`: comment text.
- `resolved_at`: nullable.
- `created_at`, `updated_at`.

Indexes:

- Index on `project_id, created_at`.
- Index on `document_id, created_at`.
- Index on `validation_result_id`.

## ai_analyses

- `id`: primary key.
- `organization_id`.
- `project_id`.
- `document_id`.
- `ocr_run_id`: nullable.
- `validation_result_id`: nullable.
- `prompt_version_id`: nullable.
- `model_name`.
- `model_version`: nullable provider-reported model version.
- `input_artifact_id`.
- `output_artifact_id`.
- `summary`.
- `citations_json`.
- `created_by_user_id`.
- `created_at`.

Indexes:

- Index on `ocr_run_id, created_at`.
- Index on `validation_result_id, created_at`.

## prompt_executions

- `id`: primary key.
- `organization_id`.
- `project_id`.
- `prompt_version_id`.
- `ocr_run_id`: nullable.
- `ai_analysis_id`: nullable.
- `model_name`.
- `model_version`: nullable.
- `model_parameters_json`.
- `input_artifact_id`.
- `output_artifact_id`.
- `token_usage_json`.
- `cost_cents`.
- `created_at`.

Indexes:

- Index on `prompt_version_id, created_at`.
- Index on `ocr_run_id, created_at`.

## reports

- `id`: primary key.
- `organization_id`.
- `project_id`.
- `name`: report name.
- `type`: evaluation, production_quality, audit, customer_summary.
- `status`: draft, generating, ready, failed.
- `parameters_json`: filters and sections.
- `artifact_id`: exported file.
- `created_by_user_id`.
- `created_at`.

Indexes:

- Index on `project_id, type, created_at`.

## report_metrics

- `report_id`.
- `metric_id`.
- `created_at`.

Indexes:

- Primary key on `report_id, metric_id`.
- Index on `metric_id`.

## jobs

- `id`: primary key.
- `organization_id`.
- `project_id`.
- `job_type`: rendering, ingestion, ocr, validation, evaluation, ai_debug, reporting.
- `resource_type`.
- `resource_id`.
- `status`: queued, running, succeeded, failed, canceled.
- `attempt`.
- `max_attempts`.
- `idempotency_key`: nullable.
- `progress_json`.
- `correlation_id`.
- `error_code`.
- `error_message`.
- `created_at`, `started_at`, `completed_at`.

Indexes:

- Index on `project_id, status, created_at`.
- Index on `correlation_id`.
- Unique partial index on `project_id, idempotency_key` where `idempotency_key` is not null.

## outbox_events

- `id`: primary key.
- `organization_id`.
- `project_id`: nullable.
- `event_type`.
- `aggregate_type`.
- `aggregate_id`.
- `payload_json`.
- `status`: pending, dispatched, failed.
- `attempt`.
- `created_at`, `dispatched_at`.

Indexes:

- Index on `status, created_at`.
- Index on `aggregate_type, aggregate_id`.

## audit_logs

- `id`: primary key.
- `organization_id`.
- `project_id`: nullable.
- `actor_user_id`: nullable for API key actions.
- `api_key_id`: nullable.
- `action`: stable action name.
- `resource_type`.
- `resource_id`.
- `metadata_json`: sanitized context.
- `created_at`.

Indexes:

- Index on `organization_id, created_at`.
- Index on `project_id, created_at`.
- Index on `resource_type, resource_id`.
