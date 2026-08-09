# P13 Production Hardening

## Phase Metadata

- Phase ID: P13.
- Phase name: Production Hardening.
- Milestone: M6 AI Analysis and Production Readiness.
- Status: COMPLETE.
- Owner: Principal Engineer / Codex implementation agent.
- Dependencies: P11, P12.
- Risk level: Critical.
- Estimated complexity: XL.
- Architecture references: [../../02-system/security.md](../../02-system/security.md), [../../02-system/deployment.md](../../02-system/deployment.md), [../../02-system/observability.md](../../02-system/observability.md), [../../02-system/scalability.md](../../02-system/scalability.md).
- ADR references: [../../11-adr/0001-platform-boundaries.md](../../11-adr/0001-platform-boundaries.md), [../../11-adr/0002-extension-model.md](../../11-adr/0002-extension-model.md), [../../11-adr/0003-replay-semantics.md](../../11-adr/0003-replay-semantics.md).

## Objective

Harden the MVP for production readiness across security, tenancy, observability, deployment, retention, backup, queue isolation, and operational checks.

## Why This Phase Exists

Production hardening must validate the complete trace/evaluation/AI loop after core behavior exists. It is last because hardening depends on actual flows.

## Scope

- Tenant isolation verification.
- API key scope enforcement review.
- Upload and artifact access security checks.
- Observability traces, logs, metrics, and alerts.
- Queue isolation and backpressure configuration.
- Retention and partial replay behavior.
- Deployment and rollback documentation.
- Security test suite expansion.

## Out of Scope

- New product features.
- Arbitrary hosted customer plugins.
- Enterprise SSO/SCIM unless explicitly approved.
- Marketplace.
- New OCR/VLM provider execution.

## Forbidden Work

- No new feature scope disguised as hardening.
- No hosted arbitrary customer plugins.
- No destructive data retention behavior without explicit approval.
- No unreviewed dependency upgrades.
- No production deployment claim without actual deployment evidence.
- No bypassing tenant isolation for convenience.

## Preconditions

- P11 and P12 are `COMPLETE`.
- Core user flows exist for trace ingestion, exploration, evaluation, replay, regression, and AI analysis.
- Validation commands exist.

## Deliverables

- Security test coverage.
- Observability instrumentation and dashboards/alert definitions.
- Deployment runbook.
- Backup and rollback procedures.
- Retention policy behavior and partial replay tests.
- Queue isolation/backpressure configuration.
- Production readiness checklist.

## Files and Areas Expected to Change

- Backend security and middleware modules.
- Infrastructure/deployment docs and configuration.
- Observability configuration.
- Test suites.
- Development/release docs.

## Implementation Order

1. Audit tenant and project authorization paths.
2. Add security tests for sensitive flows.
3. Add observability instrumentation for critical paths.
4. Configure queue isolation and backpressure.
5. Implement or document retention behavior and partial replay checks.
6. Update deployment and rollback docs.
7. Run full validation suite.
8. Update docs and completion report.

## Technical Constraints

- Production readiness requires evidence, not claims.
- Sensitive document, prompt, and AI artifacts follow same access rules.
- Retention cannot silently break replay without partial-state disclosure.
- Plugins remain restricted according to ADR-0002.

## Data Contracts

Contracts: authorization context, audit logs, artifact access, retention fields, replay completeness, job status, observability correlation ids.

## Testing Strategy

- Unit tests: authorization helpers and retention state helpers.
- Integration tests: tenant isolation, artifact access, API key scopes.
- Contract tests: audit log and error response shape.
- Migration tests: retention-related migrations if any.
- Failure-path tests: unauthorized access, expired artifact, queue failure.
- Static analysis: yes.
- Linting: yes.
- Type checking: yes.

## Validation Commands

Use the full project validation suite established across prior phases. Deployment validation commands must reflect actual infrastructure tooling if present.

## Acceptance Criteria

- Tenant isolation tests cover core sensitive resources.
- Artifact signed URL flow rejects unauthorized users.
- Audit logs exist for sensitive actions.
- Critical path logs/traces include correlation ids.
- Queue backpressure rules are documented and configured.
- Retention behavior produces partial replay status when artifacts expire.
- Deployment and rollback docs match actual deployable shape.
- No new feature behavior is introduced.

## Definition of Done

- Hardening deliverables complete.
- Full validation suite executed.
- Required docs and memory updated.
- Completion report produced.
- MVP readiness can be assessed.

## Rollback and Recovery

Security and deployment changes require rollback instructions. Retention changes must be reversible or gated until explicit approval.

## Risks

- Late security discovery: mitigate with comprehensive tests.
- Observability gaps: mitigate with correlation-id tracing.
- Retention data loss: mitigate with staged policies and explicit approval.

## Documentation Updates Required

Every phase must update:

- [../MASTER_IMPLEMENTATION_PLAN.md](../MASTER_IMPLEMENTATION_PLAN.md)
- [../../memory/current-status.md](../../memory/current-status.md)
- [../../memory/completed-features.md](../../memory/completed-features.md)
- [../../memory/next-task.md](../../memory/next-task.md)

Phase-specific updates:

- [../../02-system/security.md](../../02-system/security.md).
- [../../02-system/deployment.md](../../02-system/deployment.md).
- [../../02-system/observability.md](../../02-system/observability.md).
- [../../08-development/release-process.md](../../08-development/release-process.md).

## Completion Report Requirements

Use [../COMPLETION_REPORT_TEMPLATE.md](../COMPLETION_REPORT_TEMPLATE.md). Include security and full-suite validation evidence.

## Exit Criteria

P13 can move to `COMPLETE` when hardening acceptance criteria are satisfied and MVP readiness can be evaluated from evidence.

## Next Phase Handoff

The next planning cycle can define post-MVP phases such as enterprise SSO, hosted plugin sandboxing, adapter marketplace, production monitors, or advanced reporting.
