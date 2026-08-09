# P08 Evaluation Foundation and Validator DSL

## Phase Metadata

- Phase ID: P08.
- Phase name: Evaluation Foundation and Validator DSL.
- Milestone: M5 Evaluation and Benchmarking.
- Status: COMPLETE.
- Owner: Principal Engineer / Codex implementation agent.
- Dependencies: P06.
- Risk level: High.
- Estimated complexity: L.
- Architecture references: [../../04-backend/validation-engine.md](../../04-backend/validation-engine.md), [../../13-evaluation/metrics-definition.md](../../13-evaluation/metrics-definition.md), [../../06-features/validators.md](../../06-features/validators.md).
- ADR references: [../../11-adr/0002-extension-model.md](../../11-adr/0002-extension-model.md), [../../11-adr/0003-replay-semantics.md](../../11-adr/0003-replay-semantics.md).

## Objective

Implement deterministic validator DSL, built-in validators, metric-definition records, validation execution over ingested runs, and validation result persistence.

## Why This Phase Exists

Evaluation requires deterministic checks before datasets and experiments can be meaningful. This phase is the corrected interpretation of P08: it establishes evaluation primitives, not full benchmark orchestration.

## Scope

- Validator configuration DSL.
- Built-in deterministic validators: required field, regex, date, currency, subtotal, duplicate field, document integrity baseline.
- Metric-definition persistence and lookup.
- Validation execution service over normalized run artifacts.
- Validation results with evidence references.
- Tests for deterministic behavior.

## Out of Scope

- Dataset versions.
- Ground-truth annotation.
- Full evaluation runs.
- Leaderboards.
- Model-assisted validators.
- Customer plugin execution.

## Forbidden Work

- No model-assisted validators.
- No arbitrary customer plugin execution.
- No experiments or leaderboard.
- No AI debugger.
- No external business-rule lookups.
- No mutation of OCR/VLM runs.

## Preconditions

- P06 is `COMPLETE`.
- Normalized run artifacts and fields exist.
- Plugin security docs have been read.

## Deliverables

- Validator DSL schema implemented in `docscope_api.application.evaluation`.
- Built-in deterministic validators implemented for required field, regex, date, currency, subtotal, duplicate field, and document integrity.
- Metric-definition seed/lookup implemented for `validator_pass_rate` and `critical_failure_rate`.
- Validation service and project-scoped API endpoints implemented over ingested P06 runs.
- Validation results persist to `validation_results` with field/page/artifact evidence references.
- Unit, API, boundary, migration, and PostgreSQL integration tests added.

## Files and Areas Expected to Change

- Backend validation application/domain modules.
- Backend metric-definition modules.
- Backend tests.
- API docs if validator endpoints are implemented in this phase.

## Implementation Order

1. Define validator DSL contract.
2. Implement deterministic validator execution interface.
3. Implement built-in validators.
4. Implement metric-definition records.
5. Persist validation results with evidence.
6. Add tests for each validator and failure mode.
7. Update docs and completion report.

## Technical Constraints

- Validators must be deterministic for same input and configuration.
- Validators receive read-only evidence bundles.
- Validation output must cite fields, boxes, pages, or artifacts.
- Model-assisted validators are advisory and deferred.

## Data Contracts

Contracts: validators, validation_results, metric_definitions, evidence_json, validator DSL config.

## Testing Strategy

- Unit tests: each built-in validator.
- Integration tests: run validation against persisted trace fixture.
- Contract tests: DSL config and validation result schema.
- Migration tests: P08 adds a minimal validator type check-constraint migration.
- Failure-path tests: invalid config, missing field, malformed value.
- Static analysis: yes.
- Linting: yes.
- Type checking: yes.

## Validation Commands

- `python -m pytest -q`: 121 passed, 0 skipped, 1 existing Starlette warning.
- `python -m pytest apps/api/tests/evaluation/test_evaluation_integration.py -q`: 2 passed, 0 skipped.
- `python -m ruff check .`: passed.
- `python -m mypy apps/api/docscope_api apps/api/docscope_domain`: passed.
- `$env:PYTHONPATH='apps/api'; python -m alembic -c infra\migrations\alembic.ini upgrade head`: passed.

## Acceptance Criteria

- Built-in validators produce deterministic results on fixed fixtures: satisfied by `test_required_field_passes_and_is_deterministic` and related validator tests.
- Validation results store evidence references: satisfied by API and PostgreSQL integration tests.
- Invalid validator configs are rejected: satisfied by regex DSL rejection tests and API 422 coverage.
- Metric definitions are versioned records: satisfied by SQL metric-definition seed/lookup and integration assertions.
- No datasets, experiments, replay gates, AI analysis, or plugins are implemented: satisfied by scoped file changes and review.

## Definition of Done

- Validator and metric foundation complete.
- Tests and validation executed.
- Required docs and memory updated.
- Completion report produced.
- P09 remains unimplemented.

## Rollback and Recovery

Validator DSL changes before public use can be revised; after use, changes require new config versions and compatibility notes.

## Risks

- DSL too broad: mitigate by supporting only MVP validators.
- Non-determinism: mitigate with fixed fixture tests.
- Evidence gaps: mitigate by failing validators when evidence references cannot be resolved.

## Documentation Updates Required

Every phase must update:

- [../MASTER_IMPLEMENTATION_PLAN.md](../MASTER_IMPLEMENTATION_PLAN.md)
- [../../memory/current-status.md](../../memory/current-status.md)
- [../../memory/completed-features.md](../../memory/completed-features.md)
- [../../memory/next-task.md](../../memory/next-task.md)

Phase-specific updates:

- [../../04-backend/validation-engine.md](../../04-backend/validation-engine.md).
- [../../13-evaluation/metrics-definition.md](../../13-evaluation/metrics-definition.md) if metric contracts change.

## Completion Report Requirements

Use [../COMPLETION_REPORT_TEMPLATE.md](../COMPLETION_REPORT_TEMPLATE.md). Include validator fixture evidence.

## Exit Criteria

P08 can move to `COMPLETE` when deterministic validation and metric-definition foundations are implemented and tested.

## Next Phase Handoff

P09 can assume deterministic validators and metric definitions exist for dataset and ground-truth evaluation preparation.
