# Remediation Backlog

## RR-001

Severity: HIGH

Release blocker? YES

Area: testing

Problem: Mandatory quality gates fail.

Evidence: Backend Ruff format check fails on 9 files; CI-configured `mypy apps/api` fails with 21 errors; frontend Prettier check fails on 9 files.

Recommended fix: Apply formatting and resolve strict typing drift, or align CI and documented mypy scope intentionally.

Dependencies: None.

Estimated complexity: M

## RR-002

Severity: HIGH

Release blocker? YES

Area: security

Problem: Authentication and actor authorization are deferred.

Evidence: API routes accept caller-supplied project IDs and `created_by_user_id`; docs describe full user/session/API-key authorization as post-MVP.

Recommended fix: Add API-key or session authentication and enforce server-side actor/project authorization before hosted release.

Dependencies: Deployment model decision.

Estimated complexity: XL

## RR-003

Severity: HIGH

Release blocker? YES

Area: product

Problem: Product cannot be operated from scratch through application boundaries.

Evidence: E2E required direct SQL for user/org/project/document/page/schema/pipeline/source-artifact bootstrap.

Recommended fix: Provide supported bootstrap CLI/fixtures or product/internal APIs for setup.

Dependencies: Auth/deployment model.

Estimated complexity: L

## RR-004

Severity: HIGH

Release blocker? YES

Area: product

Problem: Experiment/replay workflow lacks public evaluation execution.

Evidence: Public APIs create evaluation-run shells, but comparison/replay/regression required direct status/item/metric mutation.

Recommended fix: Implement or document an evaluation execution path that materializes evaluation items and metrics from immutable experiment references.

Dependencies: Worker/job orchestration.

Estimated complexity: XL

## RR-005

Severity: MEDIUM

Release blocker? NO

Area: frontend

Problem: Landing page links to a hardcoded test project.

Evidence: `apps/web/app/page.tsx` uses `/projects/project_p07_test/traces`.

Recommended fix: Add project selection, configured default project, or explicit seeded demo mode.

Dependencies: Project/bootstrap story.

Estimated complexity: S

## RR-006

Severity: MEDIUM

Release blocker? NO

Area: documentation

Problem: Root/setup/memory docs are stale.

Evidence: Root README and setup docs still describe P01; project-context memory says P11 is next.

Recommended fix: Update release-facing docs for P13 MVP usage, exact setup, and known limitations.

Dependencies: Final deployment model decision.

Estimated complexity: S

## RR-007

Severity: MEDIUM

Release blocker? NO

Area: operations

Problem: Operational introspection is too thin.

Evidence: Readiness exists, but no endpoint/dashboard exposes job backlog, outbox backlog, queue age, or stuck jobs.

Recommended fix: Add minimal operator status endpoints or documented probes.

Dependencies: Metrics/logging approach.

Estimated complexity: M

## RR-008

Severity: MEDIUM

Release blocker? NO

Area: performance

Problem: Multiple list APIs are unbounded.

Evidence: Trace list is paginated; dataset, experiment, evaluation, replay, AI analysis, and leaderboard lists do not consistently expose limit/cursor controls.

Recommended fix: Add pagination contracts and tests to every list route family.

Dependencies: API contract decision.

Estimated complexity: M

## RR-009

Severity: MEDIUM

Release blocker? NO

Area: ai

Problem: Runtime AI provider path is safe but not useful by default.

Evidence: Synthetic AI journey returned status `failed`, provider `docscope`, because the default provider is unavailable.

Recommended fix: Document this as optional, configure a real provider, or add a deterministic runtime provider mode.

Dependencies: AI data-transfer policy and secrets handling.

Estimated complexity: L

## RR-010

Severity: MEDIUM

Release blocker? NO

Area: ci-cd

Problem: CI does not enforce all release checks.

Evidence: CI lacks Docker builds, npm audit, dependency/security checks, and migration smoke against service containers.

Recommended fix: Extend CI with release matrix checks.

Dependencies: CI service-container setup.

Estimated complexity: M

## RR-011

Severity: LOW

Release blocker? NO

Area: developer-experience

Problem: Docker commands emit local config warnings in restricted agent environments.

Evidence: `docker compose config --quiet` passed but warned about inaccessible `C:\Users\Dhruvil\.docker\config.json`.

Recommended fix: Document as local noise or configure agent Docker credential access.

Dependencies: Local environment policy.

Estimated complexity: XS
