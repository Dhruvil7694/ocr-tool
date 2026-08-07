# Testing

## P01 Baseline

The P01 test suite covers only skeleton behavior:

- settings validation,
- API health and readiness response behavior,
- migration baseline discovery,
- Celery app bootstrap,
- frontend linting, formatting, type checking, build, and audit.

P01 intentionally does not test product workflows because no product feature behavior exists yet.

## Test Levels

- Unit tests for domain rules, validators, metric formulas, and utility functions.
- Integration tests for repositories, trace ingestion, storage, workers, and API contracts.
- End-to-end tests for upload, viewer, compare, evaluation, and reporting flows.
- Visual tests for document overlays and dense dashboard screens.

## Fixtures

Use synthetic invoices, statements, forms, and contracts. Fixtures should include rotated pages, low-confidence text, table extraction errors, duplicate fields, missing pages, and multi-currency examples.

## Evaluation Tests

Metric calculations must use fixed fixtures with expected values. Any metric definition change must update the expected output intentionally.

Regression thresholds, leaderboard rules, and ground-truth validation are specified in [../13-evaluation/regression-testing.md](../13-evaluation/regression-testing.md).

## Replay Tests

Replay tests must verify that a stored run view and an evaluation can be reconstructed from retained artifacts without calling OCR, VLM, or LLM providers.

## Plugin Tests

Plugin contract tests must validate manifest schema, input schema, output schema, timeout handling, deterministic fixture behavior, and rejection of disallowed network or database access.

## Security Tests

Verify tenant isolation, role permissions, API key scope, report access, and redaction behavior.
