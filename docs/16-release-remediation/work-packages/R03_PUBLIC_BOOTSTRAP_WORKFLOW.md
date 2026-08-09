# R03 Public Bootstrap Workflow

## Metadata

- ID: R03
- Name: Public Bootstrap Workflow
- Status: PLANNED
- Audit findings: RR-003
- Dependencies: R02
- Risk: High
- Complexity: L

## Problem

The audit E2E could not start from an empty product through public/application boundaries. Direct SQL was required for user, organization, project, document, page, schema version, pipeline version, and source artifact setup.

## Why It Blocks Release

A legitimate caller must be able to establish the minimum DocScope state needed to ingest and inspect traces without direct database mutation. Otherwise the MVP is only operable with private fixtures.

## Scope

- Use the R02 access-control boundary.
- Identify every direct DB bootstrap step from the audit E2E.
- Design the minimum public or explicitly internal application workflow needed to create usable product state.
- Include only setup concepts proven necessary by the audit, such as organization/project bootstrap, document/page registration, pipeline/schema registration, and source artifact metadata setup.
- Document whether any bootstrap path is seeded-demo, local-only, internal admin, or public product API.

## Out of Scope

- Generic admin CRUD for every table.
- APIs merely because tables exist.
- New document processing features.
- Customer plugin execution.
- Provider OCR/VLM execution.
- R04 evaluation execution closure.

## Forbidden Work

- No generic table administration.
- No unaudited product roadmap expansion.
- No P14.
- No experiment/replay workflow implementation beyond bootstrap prerequisites.

## Technical Approach

1. Reconstruct the direct SQL bootstrap list from the E2E audit.
2. Inspect existing route and service boundaries for project, document, artifact, schema, and pipeline concepts.
3. Add the narrowest setup workflow that preserves P01-P13 semantics.
4. Ensure authorization constrains created resources to the caller's organization/project scope.
5. Replace direct SQL bootstrap in an E2E-style test with public/application calls.

## Expected Files/Areas

- API routes for approved bootstrap/setup concepts.
- Application services for bootstrap workflow.
- Persistence repositories only where existing boundaries are missing.
- Tests for clean setup without direct SQL.
- Documentation for setup path.

## Security Impact

High. Bootstrap creates or links tenant/project/document state and must be bound to authenticated actors from R02.

## Migration Impact

Unknown until current schema and repositories are inspected. Prefer using existing P03 tables. Add migrations only if an audited setup requirement cannot be represented safely.

## API Impact

Likely adds narrow setup endpoints or a documented internal bootstrap endpoint/CLI. Contracts must avoid exposing unrestricted database administration.

## Testing Strategy

- Integration tests for creating minimum usable state without direct SQL.
- Authorization tests for cross-organization/project bootstrap attempts.
- Idempotency tests where bootstrap calls can be retried.
- Regression test replacing the audit's direct SQL setup path.

## Validation Commands

```powershell
.\.venv\Scripts\python -m ruff format --check apps/api
.\.venv\Scripts\python -m ruff check apps/api
.\.venv\Scripts\python -m mypy apps/api
.\.venv\Scripts\python -m pytest apps/api/tests -q -rs
.\.venv\Scripts\python -m alembic -c infra/migrations/alembic.ini heads
.\.venv\Scripts\python -m alembic -c infra/migrations/alembic.ini current
```

## Acceptance Criteria

- The bootstrap/setup portion of the audited E2E journey runs without direct database mutation.
- Only audit-proven setup concepts are exposed.
- Created state is scoped to the authenticated actor's allowed organization/project boundary.
- Setup behavior is documented.
- Regression tests fail if direct SQL bootstrap becomes necessary again for the audited journey.

## Definition of Done

- RR-003 has validation evidence.
- R03 completion report records API scope, security model, migration impact, and E2E setup proof.
- R04 can rely on the setup workflow.

## Rollback / Recovery

If bootstrap API shape is wrong, revert R03 branch before dependent work. If a migration is involved, include forward-safe rollback notes in the completion report.

## Documentation Updates

- Update setup/development docs for the supported bootstrap path.
- Update remediation status and memory after review.

## Completion Evidence

Not started.

## Handoff Requirements

Future R03 implementation should occur on `release/r03-public-bootstrap-workflow` after R02 is complete and R03 is marked `READY`.
