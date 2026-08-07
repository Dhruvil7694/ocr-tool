# P02 Core Domain

## Phase Metadata

- Phase ID: P02.
- Phase name: Core Domain.
- Milestone: M3 Core Platform and Persistence.
- Status: COMPLETE.
- Owner: Principal Engineer / Codex implementation agent.
- Dependencies: P01.
- Risk level: High.
- Estimated complexity: L.
- Architecture references: [../../02-system/architecture.md](../../02-system/architecture.md), [../../02-system/coding-standards.md](../../02-system/coding-standards.md), [../../03-database/schema.md](../../03-database/schema.md).
- ADR references: [../../11-adr/0001-platform-boundaries.md](../../11-adr/0001-platform-boundaries.md), [../../11-adr/0003-replay-semantics.md](../../11-adr/0003-replay-semantics.md).

## Objective

Define core domain contracts, value objects, service interfaces, repository interfaces, and boundary rules required by persistence, artifacts, jobs, and trace ingestion.

## Why This Phase Exists

The database and APIs should implement domain-owned contracts, not provider payloads or framework shapes. P02 follows P01 so domain code can live inside a known skeleton.

## Scope

- Define domain models or contracts for identity, projects, documents, pages, artifacts, lineage, versions, runs, jobs, and audit concepts.
- Define repository interfaces for tenant-scoped reads/writes.
- Define application service boundaries without persistence implementation.
- Define error types and correlation-id conventions.
- Define shared identifiers and status enums.

## Out of Scope

- Database migrations.
- API endpoints.
- Object storage implementation.
- Queue implementation.
- Frontend UI.
- Trace ingestion behavior.
- Evaluation metrics.

## Forbidden Work

- No database table creation.
- No provider SDK imports in domain.
- No FastAPI or SQLAlchemy dependencies inside domain.
- No OCR/VLM provider execution.
- No AI debugger.
- No plugin runtime.
- No future-phase service orchestration.

## Preconditions

- P01 is `COMPLETE`.
- Skeleton validation commands exist.
- Architecture references have been reread.

## Deliverables

- Domain contracts for core entities and statuses.
- Repository interface definitions.
- Service interface definitions where needed.
- Domain error and result conventions.
- Unit tests for value-object validation and dependency direction where tooling supports it.

## Files and Areas Expected to Change

- Domain package/module.
- Shared contract package/module if established in P01.
- Backend test folders.
- Coding standards docs if implementation conventions become concrete.

## Implementation Order

1. Inspect skeleton from P01.
2. Map schema concepts to domain contracts without implementing persistence.
3. Add value objects and enums.
4. Add repository/service interfaces.
5. Add unit tests for domain invariants.
6. Run static analysis and tests.
7. Update required docs and completion report.

## Technical Constraints

- Domain must not import infrastructure, presentation, ORM, provider SDK, or queue libraries.
- Tenant and project scope must be explicit in repository interfaces.
- Contracts must distinguish mutable drafts from immutable completed artifacts and versions.

## Data Contracts

Relevant contracts: entity ids, status enums, version references, artifact lineage relationships, replay semantics.

## Testing Strategy

- Unit tests: value objects, enum transitions, domain invariants.
- Integration tests: not applicable.
- Contract tests: domain contract serialization if shared across app boundaries.
- Migration tests: not applicable.
- Failure-path tests: invalid status transitions and missing tenant scope.
- Static analysis: dependency direction.
- Linting: yes when tooling exists.
- Type checking: yes when tooling exists.

## Validation Commands

Use validation commands established in P01. If commands are missing, stop and update P01 artifacts through change control.

## Acceptance Criteria

- Domain contracts cover entities required by P03 through P06.
- Domain layer has no infrastructure imports.
- Repository interfaces require organization or project scope where applicable.
- Status enums include only documented states.
- Tests verify at least one invariant per major domain group.
- No persistence or API behavior is implemented.

## Definition of Done

- Domain deliverables complete.
- Relevant tests and static checks pass or failures are documented.
- Required docs and memory updated.
- Completion report produced.
- P03 remains unimplemented.

## Rollback and Recovery

Revert or adjust domain contracts before persistence depends on them. If a contract contradicts schema docs, resolve through change control before continuing.

## Risks

- Over-modeling: mitigate by adding only contracts needed by planned phases.
- Leaky infrastructure: mitigate with import checks and review.
- Missing tenant scope: mitigate with repository signatures.

## Documentation Updates Required

Every phase must update:

- [../MASTER_IMPLEMENTATION_PLAN.md](../MASTER_IMPLEMENTATION_PLAN.md)
- [../../memory/current-status.md](../../memory/current-status.md)
- [../../memory/completed-features.md](../../memory/completed-features.md)
- [../../memory/next-task.md](../../memory/next-task.md)

Phase-specific updates:

- [../../02-system/coding-standards.md](../../02-system/coding-standards.md) if conventions become concrete.
- [../../02-system/architecture.md](../../02-system/architecture.md) only through change control if boundaries change.

## Completion Report Requirements

Use [../COMPLETION_REPORT_TEMPLATE.md](../COMPLETION_REPORT_TEMPLATE.md). Include dependency-direction evidence.

## Exit Criteria

P02 can move to `COMPLETE` when core domain contracts are test-covered and ready for migrations and persistence.

## Next Phase Handoff

P03 can assume stable domain names, ids, statuses, and repository boundaries for migration mapping.

## Completion Evidence

- Completion report: [../reports/P02_COMPLETION_REPORT.md](../reports/P02_COMPLETION_REPORT.md).
- Completed on: 2026-08-07.
- Status transition: `READY` -> `IN_PROGRESS` -> `IN_REVIEW` -> `COMPLETE`.
- P03 status after completion: `READY`.
- Domain package: `apps/api/docscope_domain`.
- Domain tests: 31 passed.
- Backend test suite: 38 passed.
- Import-boundary test verifies the domain package cannot import framework, infrastructure, queue, storage, or HTTP dependencies.
