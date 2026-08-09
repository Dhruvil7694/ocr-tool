# R02 Access Control

## Metadata

- ID: R02
- Name: Access Control
- Status: READY
- Audit findings: RR-002
- Dependencies: R01
- Risk: High
- Complexity: XL

## Problem

The audit found that authentication and actor authorization remain deferred. API routes accept caller-supplied project IDs and request bodies may accept `created_by_user_id`, so a hosted/shared caller can impersonate actors or target known project IDs.

## Why It Blocks Release

For any hosted, shared, or customer-facing deployment, DocScope needs a server-side trust boundary. Honest project scoping is not enough because callers can choose identifiers in request parameters.

## Scope

- Inspect the intended deployment model recorded by the audit.
- Define the smallest release-appropriate trust boundary.
- Prefer API-key authentication if it satisfies the MVP release model.
- Resolve actor identity server-side instead of trusting request body identity fields.
- Enforce organization/project authorization on protected endpoints.
- Define revoked, missing, malformed, and invalid key semantics.
- Integrate request identity with audit logging and rate-limit identity where applicable.
- Add secret-safe key creation/bootstrap mechanics only as needed for release use.
- Challenge whether schema support already exists before proposing a migration.

## Out of Scope

- SSO.
- OAuth provider integrations.
- Enterprise RBAC.
- User management portal.
- Billing.
- Permissions marketplace.
- Non-MVP identity administration.

## Forbidden Work

- No broad enterprise IAM platform.
- No unaudited product features.
- No generic permissions marketplace.
- No P14.
- No R03 or R04 workflow work.

## Technical Approach

1. Inspect P03 schema and current user/session/API-key related tables or absence of them.
2. Inspect current FastAPI dependency and middleware patterns.
3. Define a minimal actor context model.
4. Add authentication/authorization only at release-required boundaries.
5. Ensure callers cannot override actor identity through `created_by_user_id` or project ID parameters.
6. Add negative and positive authorization tests.

## Expected Files/Areas

- API dependencies and route protection.
- Application actor context or authorization ports.
- Persistence schema/repository only if existing schema cannot support API keys or actor binding.
- Tests for route authorization and impersonation prevention.
- Documentation/runbook updates for key provisioning.

## Security Impact

High. This package creates the release trust boundary for hosted/shared use.

## Migration Impact

Unknown until schema inspection. If API-key storage is not already modeled, a forward-safe migration may be required. Do not assume a migration is required before inspecting P03/P13 schema.

## API Impact

Protected endpoints may require an authentication header. Error semantics must distinguish missing/invalid credentials without leaking sensitive details.

## Testing Strategy

- Unit tests for key validation and actor context.
- Integration tests for protected routes.
- Negative tests proving callers cannot access unauthorized projects.
- Negative tests proving request bodies cannot impersonate arbitrary users.
- Audit logging tests where actor identity is recorded.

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

- A release-appropriate authentication mechanism is documented and implemented.
- Actor identity is resolved server-side.
- Protected endpoints enforce organization/project authorization.
- Missing, invalid, malformed, and revoked credentials produce deterministic safe responses.
- A caller cannot impersonate arbitrary `created_by_user_id` values.
- A caller cannot access a project merely by changing request parameters.
- Any migration is forward-safe and covered by Alembic validation.
- Regression tests prove allowed and denied access paths.

## Definition of Done

- RR-002 has validation evidence.
- R02 completion report records security model, tests, migration impact, and residual risk.
- R03 can rely on the access-control boundary.

## Rollback / Recovery

If rollout breaks legitimate local testing, use documented local/dev credentials rather than disabling authorization globally. Revert the R02 branch if the trust boundary is wrong.

## Documentation Updates

- Update API authentication docs.
- Update release runbooks for key creation and secret handling.
- Update remediation status and memory after review.

## Completion Evidence

Not started.

## Handoff Requirements

Future R02 implementation should occur on `release/r02-access-control` after R01 is complete and R02 is marked `READY`.
