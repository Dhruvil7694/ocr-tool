# Migrations

## Migration Strategy

Use versioned migrations committed with code. Each migration should be reversible where practical and include a short explanation of data impact.

## Applied Migrations

### `20260806_0001_empty_foundation`

Data impact: creates the Alembic foundation revision only. No product tables are created.

### `20260807_0002_core_persistence_schema`

Data impact: creates the P03 core persistence schema with 41 documented tables for identity, projects, documents, pages, artifacts, lineage, versioned entities, runs, datasets, ground truth, validation, metrics, jobs, outbox events, and audit logs.

The revision uses a frozen P03 schema snapshot so future runtime model changes cannot alter the historical migration behavior. It supports downgrade to `20260806_0001` and fresh-base upgrade through both revisions.

## Initial Migration Order

1. Users, organizations, sessions, and membership tables.
2. Projects, API keys, and project settings.
3. Documents, pages, artifacts, and artifact lineage.
4. Prompt versions, schema versions, plugin packages, and plugin versions.
5. Pipeline versions, OCR runs, extracted fields, bounding boxes, and tables.
6. Datasets, dataset versions, dataset-version documents, ground-truth sets, and ground-truth records.
7. Validators, business rules, validation results, and error categories.
8. Experiments, metric definitions, evaluation runs, evaluation items, and metrics.
9. Comments, AI analyses, prompt executions, reports, jobs, outbox events, and audit logs.

## Rules

- Never drop production columns without a staged migration.
- Backfill large tables with background jobs.
- Add indexes after measuring query patterns or before introducing known hot paths.
- Keep raw payloads in object storage rather than large database columns.
- Include tenant keys in indexes used by dashboard and list views.
- Add new nullable columns before backfilling and enforcing not-null constraints.
- Version validator and business-rule configuration changes rather than mutating historical evaluation meaning.
- Create dataset versions instead of mutating frozen dataset membership.
- Create ground-truth sets instead of editing locked labels in place.
- Create prompt versions and schema versions instead of editing referenced versions.

## Seed Data

Local development should include one organization, one user, one invoice project, one bank-statement project, sample documents, sample runs, validators, metrics, and comments.
