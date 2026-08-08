# P06 Canonical Trace Ingestion

## Phase Metadata

- Phase ID: P06.
- Phase name: Canonical Trace Ingestion.
- Milestone: M4 Trace Observability.
- Status: COMPLETE.
- Owner: Principal Engineer / Codex implementation agent.
- Dependencies: P02, P03, P04, P05.
- Risk level: Critical.
- Estimated complexity: XL.
- Architecture references: [../../04-backend/api-spec.md](../../04-backend/api-spec.md), [../../04-backend/ocr-engine.md](../../04-backend/ocr-engine.md), [../../02-system/replay-and-versioning.md](../../02-system/replay-and-versioning.md).
- ADR references: [../../11-adr/0001-platform-boundaries.md](../../11-adr/0001-platform-boundaries.md), [../../11-adr/0003-replay-semantics.md](../../11-adr/0003-replay-semantics.md).

## Objective

Implement canonical external trace ingestion that stores raw traces, normalized artifacts, OCR/VLM runs, fields, boxes, tables, lineage, idempotency records, and schema documentation.

## Why This Phase Exists

Trace ingestion is the primary MVP integration path. It comes after core platform phases because it depends on contracts, schema, artifacts, jobs, and outbox.

## Scope

- Define canonical trace request and response schemas.
- Implement `/api/v1/projects/{projectId}/traces`.
- Implement `/api/v1/projects/{projectId}/trace-schema`.
- Store raw trace artifact and normalized trace artifact.
- Persist OCR/VLM run, fields, boxes, tables, and lineage.
- Enforce idempotency behavior.
- Emit trace-ingested events through outbox.
- Add contract and failure-path tests.

## Out of Scope

- Internal OCR/VLM provider execution.
- Generic HTTP adapter.
- Signed adapter plugins.
- Trace explorer UI.
- Evaluation metrics.
- AI debugger.

## Forbidden Work

- No OCR provider integrations.
- No provider rerun behavior.
- No AI analysis.
- No arbitrary plugin execution.
- No undocumented trace fields that become de facto contracts.
- No accepting invalid traces by silently dropping data.

## Preconditions

- P02, P03, P04, and P05 are `COMPLETE`.
- Artifact storage and lineage are available.
- Job and outbox idempotency are available.

## Deliverables

- Canonical trace schema.
- Trace ingestion endpoint.
- Trace schema documentation endpoint.
- Trace normalization service.
- Raw and normalized artifact storage.
- OCR/VLM run persistence.
- Fields, boxes, and tables persistence.
- Contract tests and invalid-payload tests.

## Files and Areas Expected to Change

- Backend API/presentation layer.
- Application trace ingestion service.
- Domain trace contracts if needed.
- Persistence repositories for runs, fields, boxes, tables.
- Backend tests.
- API docs if contract corrections are required.

## Implementation Order

1. Define canonical trace schema in code from docs.
2. Add request validation and idempotency handling.
3. Store raw trace artifact.
4. Normalize trace into domain contracts.
5. Persist run and extracted artifacts.
6. Record artifact lineage.
7. Emit outbox event.
8. Add contract, integration, and failure tests.
9. Update docs and completion report.

## Technical Constraints

- Canonical contracts are owned by DocScope, not providers.
- Raw traces must be retained for replay subject to retention.
- Normalization must fail loudly on contract violations.
- Repeated idempotent request must not duplicate runs or artifacts.

## Data Contracts

Contracts: canonical trace schema, OCR/VLM run, extracted fields, bounding boxes, tables, artifacts, lineage, idempotency error format.

## Testing Strategy

- Unit tests: trace normalization.
- Integration tests: endpoint to persisted run and artifacts.
- Contract tests: valid and invalid canonical trace payloads.
- Migration tests: not applicable beyond dependencies.
- Failure-path tests: duplicate idempotency key, invalid schema, missing page refs, storage failure.
- Static analysis: yes.
- Linting: yes.
- Type checking: yes.

## Validation Commands

Use established backend test, contract-test, static-analysis, and lint commands. Exact commands must come from P01 tooling.

## Acceptance Criteria

- Valid canonical trace payload creates exactly one run with raw and normalized artifacts.
- Invalid payload returns documented error format and creates no partial run.
- Repeated idempotent request returns the same resource.
- Same idempotency key with different body returns conflict.
- Persisted fields, boxes, tables, and artifacts can be queried through repositories.
- Lineage connects normalized trace to raw trace and related artifacts.
- No provider execution exists.

## Definition of Done

- Trace ingestion deliverables complete.
- Contract and integration tests pass.
- Required docs and memory updated.
- Completion report produced.
- P07 and P08 remain unimplemented.

## Completion Evidence

Completed on 2026-08-08. P06 implemented the versioned canonical trace ingestion endpoint, trace schema endpoint, application validation and normalization service, SQL projection store, retained raw and normalized trace artifacts, table-cell artifacts, artifact lineage, idempotency conflict handling, and transactional outbox emission.

Validation passed with Ruff format/lint, mypy, focused P06 tests, full backend tests, Alembic head/current checks, Celery app loading, and Docker Compose config validation. See [../reports/P06_COMPLETION_REPORT.md](../reports/P06_COMPLETION_REPORT.md).

## Rollback and Recovery

Failed ingestion must leave no committed partial run, or mark the run failed with linked artifacts and error code. Contract changes require versioning and compatibility analysis.

## Risks

- Canonical schema instability: mitigate with contract tests and versioning.
- Partial writes: mitigate with transactional persistence and artifact cleanup.
- Provider leakage: mitigate by preserving provider metadata outside domain contracts.

## Documentation Updates Required

Every phase must update:

- [../MASTER_IMPLEMENTATION_PLAN.md](../MASTER_IMPLEMENTATION_PLAN.md)
- [../../memory/current-status.md](../../memory/current-status.md)
- [../../memory/completed-features.md](../../memory/completed-features.md)
- [../../memory/next-task.md](../../memory/next-task.md)

Phase-specific updates:

- [../../04-backend/api-spec.md](../../04-backend/api-spec.md) if endpoint contract changes.
- [../../04-backend/ocr-engine.md](../../04-backend/ocr-engine.md) if trace normalization rules change.

## Completion Report Requirements

Use [../COMPLETION_REPORT_TEMPLATE.md](../COMPLETION_REPORT_TEMPLATE.md). Include trace contract evidence and idempotency evidence.

## Exit Criteria

P06 can move to `COMPLETE` when external traces can be ingested reproducibly with stored artifacts, lineage, and tests.

## Next Phase Handoff

P07 can assume trace data exists for explorer UI/API work. P08 can assume normalized run artifacts exist for validators and metrics.
