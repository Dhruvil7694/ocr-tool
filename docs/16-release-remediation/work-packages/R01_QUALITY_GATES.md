# R01 Quality Gates

## Metadata

- ID: R01
- Name: Quality Gates
- Status: COMPLETE
- Audit findings: RR-001
- Dependencies: None
- Risk: Medium
- Complexity: M

## Problem

The release audit found that mandatory repository quality gates fail.

Audit evidence:

- `.\.venv\Scripts\python -m ruff format --check apps/api` failed because 9 files would be reformatted.
- `.\.venv\Scripts\python -m mypy apps/api` failed with 21 errors across tests.
- `npm.cmd run format:check` failed because 9 frontend files had Prettier issues.

Backend Ruff format failing files:

- `apps/api/docscope_api/application/datasets.py`
- `apps/api/docscope_api/application/evaluation.py`
- `apps/api/docscope_api/application/experiments.py`
- `apps/api/docscope_api/infrastructure/database/datasets.py`
- `apps/api/docscope_api/infrastructure/database/experiments.py`
- `apps/api/tests/datasets/test_dataset_integration.py`
- `apps/api/tests/evaluation/test_evaluation_integration.py`
- `apps/api/tests/experiments/test_experiment_boundaries.py`
- `apps/api/tests/experiments/test_experiment_service.py`

Repository-level mypy failing files and error classes:

- `apps/api/tests/experiments/test_experiment_service.py`: fake store protocol incompatibilities and test typing drift.
- `apps/api/tests/evaluation/test_deterministic_validators.py`: missing return annotations.
- `apps/api/tests/ai_analysis/test_ai_analysis_service.py`: missing return annotations.
- `apps/api/tests/experiments/test_experiment_integration.py`: missing return annotations and typed object/indexing issues.
- `apps/api/tests/evaluation/test_evaluation_integration.py`: missing return annotations.
- `apps/api/tests/replay/test_replay_integration.py`: missing return annotations.

Frontend Prettier failing files:

- `apps/web/app/lib/experiment-types.ts`
- `apps/web/app/lib/explorer-state.ts`
- `apps/web/app/lib/explorer-types.ts`
- `apps/web/app/page.tsx`
- `apps/web/app/projects/[projectId]/experiments/experiments-client.tsx`
- `apps/web/app/projects/[projectId]/experiments/page.tsx`
- `apps/web/app/projects/[projectId]/traces/page.tsx`
- `apps/web/app/projects/[projectId]/traces/trace-explorer-client.tsx`
- `apps/web/package.json`

## Why It Blocks Release

The release baseline cannot be considered ready while required quality commands are known to fail. Later remediation work needs a trustworthy quality floor so security and workflow changes do not pile onto existing known gate failures.

## Scope

- Investigate the exact backend Ruff format deltas.
- Investigate the exact repository-level mypy failures.
- Investigate the exact frontend Prettier failures.
- Apply the minimum corrections needed for mandatory quality gates to pass.
- Align CI quality-gate scope only if the current command scope is demonstrably inconsistent with documented release policy.
- Add or adjust regression coverage only where a type or config correction changes behavior or test semantics.

## Out of Scope

- Authentication or API-key work.
- Bootstrap APIs.
- Experiment/replay feature work.
- Product UX changes.
- Runtime infrastructure changes unrelated to quality gates.
- General refactors.

## Forbidden Work

- No product feature changes.
- No auth implementation.
- No bootstrap APIs.
- No experiment/replay workflow implementation.
- No unrelated refactoring.
- No broad lint/type suppressions.
- No P14.

## Technical Approach

1. Run the failing commands and capture current output.
2. Use formatters only for files covered by the failing format checks.
3. Fix mypy failures by typing test helpers, fake stores, fixtures, or configuration deliberately.
4. If CI scope is wrong, document why and align the command with existing release policy instead of hiding failures.
5. Re-run the full quality gate set.

## Expected Files/Areas

- Backend application files listed in the Ruff format evidence.
- Backend test files listed in the mypy and Ruff evidence.
- Frontend files listed in the Prettier evidence.
- Possible CI/config files only if command scope alignment is required.

## Security Impact

Expected direct security impact is low. The main security value is preventing later release changes from shipping with failing quality gates.

## Migration Impact

No database migration is expected.

## API Impact

No API contract change is expected.

## Testing Strategy

- Re-run repository formatting checks.
- Re-run backend lint.
- Re-run repository-level mypy.
- Re-run app-only mypy for continuity with P13 evidence.
- Re-run backend tests.
- Re-run frontend lint, format, typecheck, and build.

## Validation Commands

```powershell
.\.venv\Scripts\python -m ruff format --check apps/api
.\.venv\Scripts\python -m ruff check apps/api
.\.venv\Scripts\python -m mypy apps/api
.\.venv\Scripts\python -m mypy apps/api/docscope_api apps/api/docscope_domain
.\.venv\Scripts\python -m pytest apps/api/tests -q -rs
npm.cmd run lint
npm.cmd run format:check
npm.cmd run typecheck
npm.cmd run build
```

Run frontend commands from `apps/web`.

## Acceptance Criteria

- Backend Ruff format check passes for `apps/api`.
- Backend Ruff lint passes for `apps/api`.
- Repository-level mypy passes for `apps/api`, or CI/documented scope is intentionally changed with evidence and review.
- App-only mypy still passes for `apps/api/docscope_api apps/api/docscope_domain`.
- Full backend tests pass.
- Frontend lint passes.
- Frontend Prettier format check passes.
- Frontend typecheck passes.
- Frontend production build passes.
- No application behavior changes are introduced beyond type/config corrections proven necessary for the quality gates.

## Definition of Done

- R01 status moved through `IN_PROGRESS` and `IN_REVIEW`.
- RR-001 resolution evidence is recorded.
- Validation commands and outputs are recorded in an R01 completion report.
- No RR-002, RR-003, or RR-004 remediation is implemented.

## Rollback / Recovery

Revert the R01 commit if formatting or type changes introduce regressions. If CI scope is changed incorrectly, restore the previous command and fix the underlying type errors instead.

## Documentation Updates

- Update R01 completion evidence.
- Update remediation master plan status.
- Update memory current status and next task after R01 is reviewed.

## Completion Evidence

RR-001 is resolved. Backend Ruff format, backend Ruff lint, repository-level mypy, app-only mypy, full backend pytest, frontend lint, frontend Prettier, frontend typecheck, frontend production build, and `git diff --check` all passed after R01 corrections. See [../reports/R01_COMPLETION_REPORT.md](../reports/R01_COMPLETION_REPORT.md).

## Handoff Requirements

R01 is ready for review and Git handoff when approved. R02 may begin only as a separate task.
