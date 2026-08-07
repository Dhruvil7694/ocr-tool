# P01 Foundation

## Phase Metadata

- Phase ID: P01.
- Phase name: Foundation.
- Milestone: M2 Application Skeleton and Execution Baseline.
- Status: COMPLETE.
- Owner: Principal Engineer / Codex implementation agent.
- Dependencies: none.
- Risk level: Medium.
- Estimated complexity: M.
- Architecture references: [../../02-system/tech-stack.md](../../02-system/tech-stack.md), [../../02-system/folder-structure.md](../../02-system/folder-structure.md), [../../08-development/setup.md](../../08-development/setup.md).
- ADR references: [../../11-adr/0001-platform-boundaries.md](../../11-adr/0001-platform-boundaries.md).

## Objective

Create the initial repository skeleton, toolchain baseline, health checks, local development documentation, and validation-command foundation without implementing product features.

## Why This Phase Exists

Every later phase depends on consistent project structure, repeatable local setup, and known validation commands. This phase comes first because no application code or tooling exists yet.

## Scope

- Establish top-level app structure for FastAPI, Celery, Next.js, shared contracts, migrations, and docs.
- Add minimal backend and frontend shells only as needed to verify tooling.
- Add health-check endpoints without domain behavior.
- Add migration framework initialization without product tables beyond bootstrap if required by tooling.
- Define local development commands and validation commands.
- Update setup and local-development docs to match the actual skeleton.

## Out of Scope

- Domain model implementation.
- Product UI screens.
- Authentication.
- Trace ingestion.
- Artifact storage.
- Database schema tables from later phases.
- OCR, VLM, AI, validation, evaluation, reports, plugins, or replay.

## Forbidden Work

- No OCR provider integrations.
- No AI debugger.
- No authentication or authorization implementation.
- No future-phase database tables.
- No canonical trace contract implementation.
- No speculative abstractions beyond skeleton boundaries.
- No dependency additions without documented reason.

## Preconditions

- Execution plan exists and P01 is `READY`.
- Repository state has been inspected.
- No active application implementation phase is already in progress.

## Deliverables

- Repository structure matching documented stack.
- Backend shell with health endpoint.
- Frontend shell with minimal boot page.
- Worker shell that can start without processing jobs.
- Migration framework baseline.
- Local development documentation matching actual commands.
- Initial static analysis, linting, type checking, and test command definitions where tooling exists.

## Files and Areas Expected to Change

- Top-level application folders.
- Backend app folder.
- Frontend app folder.
- Worker folder.
- Migration folder.
- Development docs under `docs/08-development/`.
- Execution and memory docs.

## Implementation Order

1. Inspect repository and confirm no application code exists.
2. Create skeleton folders.
3. Initialize backend shell.
4. Initialize frontend shell.
5. Initialize worker shell.
6. Initialize migration framework.
7. Define validation commands based on actual tooling.
8. Update development docs.
9. Run available validation commands.
10. Produce completion report.

## Technical Constraints

- Use FastAPI, Celery, Postgres, Redis, S3-compatible storage, Next.js, and TypeScript as documented.
- Keep code minimal and reversible.
- Do not implement domain behavior.
- Preserve Clean Architecture folders even if only minimal boot modules exist.

## Data Contracts

No product data contracts are implemented in P01. Only health-check and skeleton validation contracts may exist.

## Testing Strategy

- Unit tests: health-check or skeleton-level tests only.
- Integration tests: verify app boot if tooling supports it.
- Contract tests: not applicable.
- Migration tests: verify migration framework can report baseline state.
- Failure-path tests: health endpoint failure behavior if implemented.
- Static analysis: configure baseline where practical.
- Linting: configure baseline where practical.
- Type checking: configure baseline where practical.

## Validation Commands

Commands must be finalized during this phase after tooling is initialized. Expected categories: backend tests, frontend build/type check, linting, migration status, and worker import/boot check.

## Acceptance Criteria

- Repository has a documented backend, frontend, worker, and migration skeleton.
- Health endpoint can be executed or tested through the selected backend tooling.
- Frontend shell can be built or type-checked through the selected frontend tooling.
- Migration framework is initialized and can report baseline state.
- Validation commands are documented in development docs.
- No product feature behavior is implemented.
- Required memory and master-plan updates are completed.

## Definition of Done

- Skeleton deliverables exist.
- Validation commands have been run or documented as blocked with reason.
- Development docs match actual tooling.
- Completion report is produced.
- P02 remains unimplemented.

## Rollback and Recovery

Because P01 creates the initial skeleton, failed changes should be reverted by removing only newly created skeleton files or correcting generated configuration. Do not delete docs or unrelated files.

## Risks

- Tooling overreach: mitigate by adding only dependencies required to boot the skeleton.
- Hidden environment issue: mitigate by documenting failed commands honestly.
- Premature feature work: mitigate by enforcing forbidden work.

## Documentation Updates Required

Every phase must update:

- [../MASTER_IMPLEMENTATION_PLAN.md](../MASTER_IMPLEMENTATION_PLAN.md)
- [../../memory/current-status.md](../../memory/current-status.md)
- [../../memory/completed-features.md](../../memory/completed-features.md)
- [../../memory/next-task.md](../../memory/next-task.md)

Phase-specific updates:

- [../../08-development/setup.md](../../08-development/setup.md)
- [../../08-development/local-development.md](../../08-development/local-development.md)

## Completion Report Requirements

Use [../COMPLETION_REPORT_TEMPLATE.md](../COMPLETION_REPORT_TEMPLATE.md). Include exact tooling initialized and validation commands discovered.

## Exit Criteria

P01 can move to `COMPLETE` only when skeleton, docs, validation commands, and completion report are done, and no future-phase functionality exists.

## Next Phase Handoff

P02 can assume the repository has stable skeleton folders, bootable tooling, and documented validation commands.

## Completion Evidence

- Completion report: [../reports/P01_COMPLETION_REPORT.md](../reports/P01_COMPLETION_REPORT.md).
- Completed on: 2026-08-06.
- Status transition: `READY` -> `IN_PROGRESS` -> `IN_REVIEW` -> `COMPLETE`.
- P02 status after completion: `READY`.
