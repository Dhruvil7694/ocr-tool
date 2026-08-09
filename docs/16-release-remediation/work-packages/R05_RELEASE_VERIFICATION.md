# R05 Release Verification

## Metadata

- ID: R05
- Name: Release Verification
- Status: PLANNED
- Audit findings: RR-001, RR-002, RR-003, RR-004, RR-005, RR-006, RR-007, RR-008, RR-009, RR-010, RR-011
- Dependencies: R01, R02, R03, R04
- Risk: High
- Complexity: L

## Problem

DocScope needs a fresh whole-system release-readiness verification after remediation. R05 must verify outcomes, not assume them from package statuses.

## Why It Blocks Release

The original audit recommendation was `NOT READY`. Release status can change only after a new evidence-based verification reruns the full story and evaluates known limitations.

## Scope

- Rerun mandatory quality gates.
- Verify clean clone/setup as far as practical.
- Verify the complete E2E journey.
- Verify authentication/access control.
- Verify no direct DB bootstrap is required.
- Verify experiment/replay workflow closure.
- Verify frontend/backend contract coherence.
- Verify migrations.
- Verify security posture.
- Verify Docker/runtime readiness.
- Run a production-like smoke test where practical.
- Verify documentation and known limitations.
- Produce a new recommendation: `READY`, `READY WITH REMEDIATIONS`, or `NOT READY`.

## Out of Scope

- Feature implementation.
- Remediation implementation for R01-R04.
- Pre-deciding release outcome.
- Rewriting audit history.

## Forbidden Work

- No product feature changes.
- No automatic approval.
- No P14.
- No marking blockers resolved without evidence.

## Technical Approach

1. Confirm R01-R04 completion evidence exists.
2. Rebuild the release-readiness command matrix.
3. Execute backend, frontend, database, Docker, security, and E2E checks.
4. Compare results against the original RR findings.
5. Record unresolved, new, or downgraded findings.
6. Produce the final release recommendation with evidence.

## Expected Files/Areas

- New release verification report under a future release-verification docs directory.
- Possible checklist updates.
- No application source files unless a separate remediation package is reopened through change control.

## Security Impact

High. R05 verifies whether the implemented security boundary is sufficient for the intended release model.

## Migration Impact

R05 verifies migration state and should include fresh-database upgrade evidence when practical.

## API Impact

R05 verifies API contracts rather than changing them.

## Testing Strategy

- Full backend test suite.
- Full frontend quality/build suite.
- Migration validation.
- Docker image build/runtime smoke.
- Auth negative/positive tests.
- E2E product journey without direct SQL bootstrap or evaluation mutation.

## Validation Commands

Final command list must be refreshed from the repository at R05 start. Minimum expected commands:

```powershell
.\.venv\Scripts\python -m ruff format --check apps/api
.\.venv\Scripts\python -m ruff check apps/api
.\.venv\Scripts\python -m mypy apps/api
.\.venv\Scripts\python -m pytest apps/api/tests -q -rs
.\.venv\Scripts\python -m alembic -c infra/migrations/alembic.ini heads
.\.venv\Scripts\python -m alembic -c infra/migrations/alembic.ini current
npm.cmd run lint
npm.cmd run format:check
npm.cmd run typecheck
npm.cmd run build
npm.cmd audit --audit-level=high
docker compose config --quiet
docker compose build api web
```

Run frontend commands from `apps/web`.

## Acceptance Criteria

- Full verification produces a documented recommendation of `READY`, `READY WITH REMEDIATIONS`, or `NOT READY`.
- RR-001 through RR-004 are evaluated with fresh evidence.
- RR-005 through RR-011 are evaluated with fresh evidence.
- E2E does not require direct database bootstrap or direct evaluation mutation.
- Authentication prevents request-parameter impersonation.
- Known limitations are explicit and do not hide blockers.

## Definition of Done

- R05 report is complete.
- Final release recommendation is evidence-based.
- Remediation master plan and memory docs reflect final status.
- No implementation is performed inside R05 except through approved reopened remediation work.

## Rollback / Recovery

If verification uncovers new blockers, mark R05 `BLOCKED` or `IN_REVIEW` with findings and route any required implementation through the appropriate RXX package or change control.

## Documentation Updates

- Add release verification report.
- Update release checklist.
- Update remediation status and memory.

## Completion Evidence

Not started.

## Handoff Requirements

Future R05 verification should occur on `release/r05-release-verification` after R01-R04 are complete and R05 is marked `READY`.
