# R04 Experiment / Replay Workflow Closure

## Metadata

- ID: R04
- Name: Experiment / Replay Workflow Closure
- Status: PLANNED
- Audit findings: RR-004
- Dependencies: R03
- Risk: High
- Complexity: XL

## Problem

The audit found that public APIs can create experiment evaluation-run shells, but comparison, replay, and regression required direct mutation of evaluation-run status, evaluation items, and metrics.

## Why It Blocks Release

The MVP's experiment/replay story is incomplete as an integrated product journey unless a caller can execute the intended evaluation path and materialize items/metrics through documented public or application boundaries.

## Scope

- Inspect exactly which P10/P11 operations required direct DB manipulation.
- Close only the public workflow gaps required by the audit.
- Preserve P08 evaluation semantics.
- Preserve P09 immutable benchmark truth semantics.
- Preserve P10 experiment manifest semantics.
- Preserve P11 captured-artifact replay semantics.
- Add or document an evaluation execution path that produces evaluation items and metrics from immutable experiment references.

## Out of Scope

- Provider rerun.
- New experiment semantics.
- New regression semantics.
- Automatic release gates.
- AI autonomous remediation.
- General workflow engine redesign.

## Forbidden Work

- No provider rerun.
- No new benchmark semantics.
- No automatic release approval.
- No AI remediation system.
- No P14.
- No broad experiment/replay refactor unrelated to RR-004.

## Technical Approach

1. Inspect P10 experiment service boundaries and evaluation-run shell creation.
2. Inspect P11 replay/regression expectations and captured-artifact replay semantics.
3. Identify the minimum missing command/API/job boundary to materialize evaluation items and metrics.
4. Implement the narrow workflow with idempotency and immutable input references.
5. Replace direct DB mutation in an E2E-style test with public/application calls.

## Expected Files/Areas

- Experiment/evaluation application services.
- Replay/regression services only where the public workflow gap exists.
- API routes or worker tasks for execution boundary.
- Persistence repositories for evaluation items/metrics if existing methods are insufficient.
- Tests covering comparison, replay eligibility, replay, and regression without direct SQL mutation.

## Security Impact

Medium to high. Execution must be scoped to authenticated project access and must not allow callers to compare or replay another project's runs.

## Migration Impact

Unknown until services and schema are inspected. Prefer existing evaluation-run, item, metric, and artifact tables. Add migrations only if necessary to represent execution state safely.

## API Impact

Likely adds or completes an execution endpoint or application command for evaluation runs. Existing comparison/replay/regression contracts should remain compatible unless change control approves otherwise.

## Testing Strategy

- Integration test for creating and executing evaluation runs from experiment references.
- Regression test for comparison without direct evaluation item/metric SQL insertion.
- Regression test for replay/regression without direct status mutation.
- Authorization tests for project-scoped execution and replay.
- Idempotency tests for repeated execution requests where applicable.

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

- A caller can perform the intended experiment/comparison/replay/regression path through documented public/application boundaries.
- No direct SQL mutation is required for evaluation-run status, evaluation items, or metrics in the audited journey.
- P08, P09, P10, and P11 semantics are preserved.
- Regression tests prove the public workflow path.
- No provider rerun or new experiment semantics are introduced.

## Definition of Done

- RR-004 has validation evidence.
- R04 completion report records exact workflow closure, tests, and semantic preservation evidence.
- R05 can run a full release verification without assuming success.

## Rollback / Recovery

Revert the R04 branch if execution semantics drift from P08-P11. If migrations are added, document rollback constraints and compatibility in the completion report.

## Documentation Updates

- Update API/workflow docs for evaluation execution.
- Update remediation status and memory after review.

## Completion Evidence

Not started.

## Handoff Requirements

Future R04 implementation should occur on `release/r04-experiment-replay-workflow` after R03 is complete and R04 is marked `READY`.
