# Validation Engine

## Purpose

The validation engine checks extracted output for format, consistency, layout, business correctness, and document integrity.

## Execution Model

1. Load enabled validators for the project.
2. Select validators matching the run scope.
3. Resolve required artifacts such as fields, tables, boxes, pages, and metrics.
4. Execute deterministic validators.
5. Store validation results with evidence.
6. Create or reuse versioned metric definitions.
7. Store run-level validation metrics.

P08 implements synchronous deterministic execution only. Model-assisted validators, asynchronous validation jobs, business-rule execution, and plugin execution remain deferred.

## Validator Contract

Each validator defines:

- `type`: stable validator identifier.
- `scope`: field, table, page, document, or run.
- `config_schema`: allowed configuration.
- `execute(input, config)`: result-producing function.
- `severity`: default severity.
- `evidence`: references to artifacts that justify the result.

Plugins must not query the database, call external services, mutate artifacts, or depend on global process state. External lookups belong in business-rule services with explicit credentials, rate limits, and audit logs. Every plugin result stores `plugin_version_id`.

## Validator DSL

The P08 DSL is JSON configuration stored in `validators.config_json`. It supports only deterministic built-in validators; arbitrary expressions and customer code are not accepted.

Supported validator types:

- `required_field`: `field_key`.
- `regex`: `field_key`, `pattern`, optional `full_match`, optional `ignore_case`.
- `date`: `field_key`, optional `formats`, optional `min`, optional `max`, optional `before_field_key`, optional `after_field_key`.
- `currency`: `field_key`, optional `decimal_places`, optional `allow_negative`.
- `subtotal`: `total_field_key`, `component_field_keys`, optional `tolerance`.
- `duplicate`: `field_key`, optional `fail_on_any_duplicate_key`.
- `integrity`: no required config.

Invalid DSL config is rejected before persistence through the validator creation API. If invalid validator configuration already exists in storage, execution records an `error` result instead of running unsafe or ambiguous logic.

## Plugin Runtime

Customer-provided validator plugins are disabled in hosted production until sandboxing, package signing, dependency scanning, resource limits, and tenant allowlists are implemented. Trusted internal plugins may run in isolated worker processes.

## Built-In Validators

- Required Field Validator: checks that a configured field exists and has a non-empty value.
- Subtotal Validator: checks configured component fields against a total field within tolerance.
- Date Validator: checks parseability, range, and chronology.
- Regex Validator: checks field values against configured patterns.
- Currency Validator: checks symbols, codes, and decimal precision.
- Duplicate Field Validator: detects duplicate extraction of the same field.
- Document Integrity Validator: checks terminal run status, page presence, and normalized trace artifact presence.

Layout, reading-order, field-consistency, model-assisted, and plugin-backed validators remain future work.

## Result States

- `passed`: the validator condition was satisfied.
- `failed`: evidence was present and the validator condition was not satisfied.
- `skipped`: required optional evidence was unavailable. P08 records `evidence_json.reason = "insufficient_evidence"` for this case.
- `error`: validator configuration or execution failed deterministically.

Validation results cite field, page, box, and artifact references in `evidence_json.references` wherever available. P08 result IDs are deterministic per run, validator, and validator version so rerunning validation does not duplicate rows for the same validator version.

## API Surface

- `GET /api/v1/projects/{projectId}/validators`: list project validators.
- `POST /api/v1/projects/{projectId}/validators`: create a deterministic built-in validator.
- `GET /api/v1/projects/{projectId}/metric-definitions`: list or seed P08 metric definitions.
- `POST /api/v1/projects/{projectId}/runs/{runId}/validation-runs`: synchronously execute enabled validators for an ingested run.
- `GET /api/v1/projects/{projectId}/runs/{runId}/validation-results`: list persisted validation results for a run.

## Business Rule Integration

Business rules are versioned project configuration that can invoke validators, arithmetic checks, cross-document checks, or approved external lookups. Business-rule results are stored in the same `validation_results` table with `business_rule_id` populated.

## Determinism

Deterministic validators must produce the same result for the same input bundle and configuration version. Model-assisted validators must store model name, prompt version, input artifact, output artifact, and citation evidence.

If a validator uses a model, it is classified as model-assisted and cannot participate in strict deterministic release gates unless its output is treated as advisory.
