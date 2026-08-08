# P05 Jobs and Outbox

## Phase Metadata

- Phase ID: P05.
- Phase name: Jobs and Outbox.
- Milestone: M3 Core Platform and Persistence.
- Status: COMPLETE.
- Owner: Principal Engineer / Codex implementation agent.
- Dependencies: P03, P04.
- Risk level: High.
- Estimated complexity: L.
- Architecture references: [../../02-system/architecture.md](../../02-system/architecture.md), [../../04-backend/workers.md](../../04-backend/workers.md), [../../02-system/observability.md](../../02-system/observability.md).
- ADR references: [../../11-adr/0001-platform-boundaries.md](../../11-adr/0001-platform-boundaries.md).

## Objective

Implement the job model, Celery/Redis worker baseline, idempotency handling, and durable outbox event dispatch pattern.

## Why This Phase Exists

Trace ingestion, rendering, validation, evaluation, replay, and reports need reliable async orchestration. This phase follows persistence and artifact storage because jobs must reference durable resources.

## Scope

- Implement job repository/service.
- Implement Celery worker boot and queue configuration.
- Implement outbox event write and dispatch baseline.
- Implement idempotency-key handling for jobs.
- Add observability fields: correlation id, attempts, status, error code.
- Add tests for retry-safe behavior.

## Out of Scope

- Actual rendering jobs.
- Trace normalization jobs.
- Evaluation jobs.
- AI jobs.
- Plugin execution.
- Production alerting.

## Forbidden Work

- No OCR/VLM provider jobs.
- No fake progress timers.
- No feature-specific job payloads beyond test fixtures.
- No worker code that mutates domain state without application services.
- No bypassing outbox for durable domain events.

## Preconditions

- P03 and P04 are `COMPLETE`.
- Job and outbox tables exist.
- Storage service can record artifact references.

## Deliverables

- Worker boot baseline.
- Job service and repository.
- Outbox service and dispatcher.
- Idempotency handling.
- Retry and dead-letter conventions.
- Tests for duplicate prevention and retry behavior.

## Files and Areas Expected to Change

- Worker modules.
- Backend application job/outbox services.
- Backend infrastructure queue modules.
- Backend tests.
- Observability docs if event fields change.

## Implementation Order

1. Implement job status transitions.
2. Implement idempotency-key uniqueness behavior.
3. Wire Celery worker baseline.
4. Implement outbox write path.
5. Implement outbox dispatcher baseline.
6. Add retry/failure tests.
7. Run validation commands and update docs.

## Technical Constraints

- Jobs must be idempotent.
- Long-running progress must reflect real completed steps.
- Workers acknowledge events only after database and artifact writes complete.
- Outbox dispatch must be retryable.

## Data Contracts

Contracts: `jobs`, `outbox_events`, event names, correlation id, idempotency key, job status model.

## Testing Strategy

- Unit tests: job status transitions and idempotency.
- Integration tests: enqueue/execute minimal worker job if tooling supports.
- Contract tests: outbox event payload shape.
- Migration tests: not applicable beyond P03.
- Failure-path tests: duplicate idempotency key, failed dispatch retry.
- Static analysis: yes.
- Linting: yes.
- Type checking: yes.

## Validation Commands

Use P01-established commands. Worker-specific boot command must be finalized based on actual Celery setup.

## Acceptance Criteria

- Worker can boot without processing product jobs.
- Job records enforce documented status and idempotency behavior.
- Outbox events can be persisted and dispatched through a retryable path.
- Duplicate idempotency keys do not create duplicate jobs.
- Failure paths are test-covered.
- No product feature jobs are implemented.

## Definition of Done

- Job/outbox baseline complete.
- Relevant tests and validation pass.
- Required docs and memory updated.
- Completion report produced.
- P06 remains unimplemented.

## Rollback and Recovery

Failed queue configuration can be reverted without data loss before product jobs exist. Failed outbox dispatch must leave events retryable rather than lost.

## Risks

- Duplicate side effects: mitigate through idempotency tests.
- Worker coupling to domain internals: mitigate through application services.
- Event loss: mitigate with outbox persistence.

## Completion Evidence

Completed on 2026-08-08. Docker Desktop's Linux engine is reachable, the DocScope Postgres endpoint `localhost:15432` is healthy, and Alembic reports `20260807_0002 (head)`.

PostgreSQL-backed P05 integration tests ran with no skips. They validate idempotent job creation, `FOR UPDATE SKIP LOCKED` job and outbox claiming, other eligible-row claiming, rollback recovery, stale-running job recovery, transactional outbox rollback/commit visibility, dispatch success marking, bounded retry, and terminal failure behavior.

## Documentation Updates Required

Every phase must update:

- [../MASTER_IMPLEMENTATION_PLAN.md](../MASTER_IMPLEMENTATION_PLAN.md)
- [../../memory/current-status.md](../../memory/current-status.md)
- [../../memory/completed-features.md](../../memory/completed-features.md)
- [../../memory/next-task.md](../../memory/next-task.md)

Phase-specific updates:

- [../../04-backend/workers.md](../../04-backend/workers.md) if queue behavior changes.
- [../../02-system/observability.md](../../02-system/observability.md) if correlation fields change.

## Completion Report Requirements

Use [../COMPLETION_REPORT_TEMPLATE.md](../COMPLETION_REPORT_TEMPLATE.md). Include idempotency and outbox evidence.

## Exit Criteria

P05 can move to `COMPLETE` when the async foundation is reliable enough for trace ingestion.

## Next Phase Handoff

P06 can assume idempotent jobs, outbox events, artifact storage, and persistence are available.
