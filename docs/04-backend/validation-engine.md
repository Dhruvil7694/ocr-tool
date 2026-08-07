# Validation Engine

## Purpose

The validation engine checks extracted output for format, consistency, layout, business correctness, and document integrity.

## Execution Model

1. Load enabled validators for the project.
2. Select validators matching the run scope.
3. Resolve required artifacts such as fields, tables, boxes, pages, and metrics.
4. Execute deterministic validators.
5. Execute model-assisted validators only when configured.
6. Store validation results with evidence.
7. Emit completion events and metric updates.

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

The MVP should include a configuration DSL for common validators: regex, date, required field, numeric range, currency format, subtotal reconciliation, duplicate field, and document integrity. The DSL gives customers customization without arbitrary code execution.

## Plugin Runtime

Customer-provided validator plugins are disabled in hosted production until sandboxing, package signing, dependency scanning, resource limits, and tenant allowlists are implemented. Trusted internal plugins may run in isolated worker processes.

## Built-In Validators

- Subtotal Validator: checks line-item totals against subtotal.
- Date Validator: checks parseability, range, and chronology.
- Regex Validator: checks field values against configured patterns.
- Layout Validator: checks expected spatial relationships.
- Reading Order Validator: checks text sequence consistency.
- Currency Validator: checks symbols, codes, and decimal precision.
- Field Consistency Validator: checks values repeated across pages or sections.
- Duplicate Field Validator: detects duplicate extraction of the same field.
- Document Integrity Validator: checks missing pages, corrupted renderings, and required sections.

## Result States

- Passed.
- Failed.
- Skipped.
- Error.

## Business Rule Integration

Business rules are versioned project configuration that can invoke validators, arithmetic checks, cross-document checks, or approved external lookups. Business-rule results are stored in the same `validation_results` table with `business_rule_id` populated.

## Determinism

Deterministic validators must produce the same result for the same input bundle and configuration version. Model-assisted validators must store model name, prompt version, input artifact, output artifact, and citation evidence.

If a validator uses a model, it is classified as model-assisted and cannot participate in strict deterministic release gates unless its output is treated as advisory.
