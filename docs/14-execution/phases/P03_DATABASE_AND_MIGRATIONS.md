# P03 Database and Migrations

## Phase Metadata

- Phase ID: P03.
- Phase name: Database and Migrations.
- Milestone: M3 Core Platform and Persistence.
- Status: COMPLETE.
- Owner: Principal Engineer / Codex implementation agent.
- Dependencies: P02.
- Risk level: High.
- Estimated complexity: XL.
- Architecture references: [../../03-database/schema.md](../../03-database/schema.md), [../../03-database/migrations.md](../../03-database/migrations.md), [../../02-system/security.md](../../02-system/security.md).
- ADR references: [../../11-adr/0003-replay-semantics.md](../../11-adr/0003-replay-semantics.md).

## Objective

Implement the Postgres schema and migration baseline for core DocScope entities, versioning, lineage, jobs, outbox events, and audit logs.

## Why This Phase Exists

All trace, artifact, evaluation, replay, and security guarantees depend on correct persistence. This phase follows domain contracts so table names and relationships match the architecture.

## Scope

- Add migrations for schema entities documented in `docs/03-database/schema.md`.
- Add ORM models or persistence mappings where required.
- Add migration tests and schema validation.
- Add indexes required for tenant-scoped hot paths.
- Add seed data only if local development needs safe synthetic fixtures.

## Out of Scope

- Object storage byte handling.
- API endpoints beyond migration health if skeleton requires it.
- Trace ingestion normalization.
- Frontend UI.
- Evaluation execution.
- AI analysis.

## Forbidden Work

- No destructive migrations without explicit approval.
- No undocumented tables.
- No mutable replacement for dataset versions or ground-truth sets.
- No raw document text logging tables.
- No future provider execution tables beyond documented plugin metadata.
- No application feature endpoints.

## Preconditions

- P02 is `COMPLETE`.
- Domain contracts map cleanly to schema docs.
- Migration tooling from P01 works.

## Deliverables

- Alembic migration baseline.
- ORM/persistence mappings for documented tables.
- Index definitions.
- Migration tests.
- Schema documentation update if implementation reveals a direct contradiction.

## Files and Areas Expected to Change

- Migration folder.
- Backend persistence/infrastructure folder.
- Database test folder.
- Database docs only if contract corrections are required.

## Implementation Order

1. Compare domain contracts to schema docs.
2. Implement migrations in documented order.
3. Implement persistence mappings.
4. Add migration upgrade/downgrade or forward-repair tests as tooling supports.
5. Validate tenant indexes and unique constraints.
6. Run database validation commands.
7. Update docs and completion report.

## Technical Constraints

- All tenant tables include `organization_id`; project-scoped tables include `project_id`.
- Immutable versioned entities must not expose update paths except allowed draft states.
- Indexes must support cursor pagination and tenant-scoped queries.

## Data Contracts

Primary contracts: schema tables, migration order, artifact lineage, dataset versions, ground-truth sets, prompt/schema/plugin/metric versions, jobs, outbox events.

## Testing Strategy

- Unit tests: persistence mapping helpers if present.
- Integration tests: migration apply and basic CRUD through repositories.
- Contract tests: schema names and required columns match docs.
- Migration tests: upgrade from empty database and rollback/repair strategy where safe.
- Failure-path tests: uniqueness, tenant-scope, immutable-state violations.
- Static analysis: yes.
- Linting: yes.
- Type checking: yes.

## Validation Commands

Use P01-established commands. Expected categories: migration upgrade, migration status, backend tests, static analysis. Exact commands must reflect actual tooling.

## Acceptance Criteria

- Migration baseline creates documented core tables.
- Required indexes and uniqueness constraints exist.
- Tenant-scoped tables include required tenant columns.
- Dataset versions and ground-truth sets are modeled separately.
- Artifact lineage and outbox events exist.
- Migration validation commands pass or failures are documented with blockers.
- No feature endpoints are implemented.

## Definition of Done

- Migrations and persistence mappings are complete.
- Migration and persistence tests are executed.
- Required docs and memory updated.
- Completion report produced.
- P04 and P05 remain unimplemented.

## Rollback and Recovery

Before production environments exist, failed migrations can be revised directly. After any environment consumes a migration, corrections must be forward-safe and documented.

## Risks

- Schema overreach: mitigate by matching documented tables only.
- Index gaps: mitigate with query-path review.
- Migration drift from docs: mitigate with contract tests.

## Documentation Updates Required

Every phase must update:

- [../MASTER_IMPLEMENTATION_PLAN.md](../MASTER_IMPLEMENTATION_PLAN.md)
- [../../memory/current-status.md](../../memory/current-status.md)
- [../../memory/completed-features.md](../../memory/completed-features.md)
- [../../memory/next-task.md](../../memory/next-task.md)

Phase-specific updates:

- [../../03-database/schema.md](../../03-database/schema.md) only for approved corrections.
- [../../03-database/migrations.md](../../03-database/migrations.md).

## Completion Report Requirements

Use [../COMPLETION_REPORT_TEMPLATE.md](../COMPLETION_REPORT_TEMPLATE.md). Include migration ids and validation evidence.

## Exit Criteria

P03 can move to `COMPLETE` when schema migrations are reproducible, tested, and aligned with domain contracts.

Completion evidence: revision `20260807_0002` creates the 41 documented P03 tables, uses a frozen schema snapshot for deterministic migration replay, preserves P02 domain/persistence separation, and passed downgrade/re-upgrade plus fresh-base upgrade validation on 2026-08-07. See [../reports/P03_COMPLETION_REPORT.md](../reports/P03_COMPLETION_REPORT.md).

## Next Phase Handoff

P04 can assume the artifact, lineage, document, and page tables exist. P05 can assume job and outbox tables exist.
