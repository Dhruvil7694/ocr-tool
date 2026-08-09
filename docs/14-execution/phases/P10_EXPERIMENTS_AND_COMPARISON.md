# P10 Experiments and Comparison

## Phase Metadata

- Phase ID: P10.
- Phase name: Experiments and Comparison.
- Milestone: M5 Evaluation and Benchmarking.
- Status: COMPLETE.
- Owner: Principal Engineer / Codex implementation agent.
- Dependencies: P07, P08, P09.
- Risk level: High.
- Estimated complexity: L.
- Architecture references: [../../13-evaluation/evaluation-methodology.md](../../13-evaluation/evaluation-methodology.md), [../../06-features/ocr-comparison.md](../../06-features/ocr-comparison.md), [../../05-frontend/routing.md](../../05-frontend/routing.md).
- ADR references: [../../11-adr/0001-platform-boundaries.md](../../11-adr/0001-platform-boundaries.md), [../../11-adr/0003-replay-semantics.md](../../11-adr/0003-replay-semantics.md).

## Objective

Implement experiments and comparison workflows for baseline and candidate pipeline versions over frozen dataset versions and locked ground-truth sets.

## Why This Phase Exists

DocScope must compare multiple experiments and pipeline versions before replay and regression gates can be meaningful. It follows explorer, validators, and datasets because comparison needs all three.

## Scope

- Experiment creation and listing.
- Baseline and candidate pipeline version selection.
- Evaluation run creation shell using dataset version and ground-truth set.
- Field/table/run comparison APIs.
- Comparison UI for selected pipeline versions.
- Tests for experiment constraints.

P10 implemented run-level aggregate metric comparison plus deterministic field/table diff inputs when evaluation items link evaluation runs to OCR runs. P10 does not implement release gates, replay, leaderboard ranking, or AI-assisted failure analysis.

## Out of Scope

- Regression gate enforcement.
- Leaderboard ranking.
- AI failure analysis.
- Report export generation.
- Provider reruns.

## Forbidden Work

- No provider execution.
- No AI debugger.
- No leaderboard.
- No regression pass/fail gates.
- No mutation of completed runs.
- No changing metric definitions inside experiments.

## Preconditions

- P07, P08, and P09 are `COMPLETE`.
- At least two pipeline versions can be represented.
- Dataset version and ground-truth set selection works.

## Deliverables

- Experiment model/service/API.
- Evaluation run creation path for experiments.
- Comparison query APIs.
- Comparison UI route/panels.
- Tests for version, dataset, and ground-truth compatibility.

Delivered implementation:

- Application-layer experiment service with Clean Architecture ports.
- SQL experiment store using the existing P03 `experiments`, `evaluation_runs`, `metric_definitions`, and `metrics` tables.
- FastAPI endpoints for experiment creation/listing/detail, experiment run shell creation/listing, evaluation run listing/detail, and run comparison.
- Frontend `/projects/[projectId]/experiments` route with experiment/runs rail, baseline/candidate selection, compatibility issue display, metric delta table, and trace explorer links.
- Focused unit, API, architecture-boundary, and PostgreSQL integration tests.

## Files and Areas Expected to Change

- Backend experiment/evaluation modules.
- Backend comparison query modules.
- Frontend experiment and comparison routes.
- Backend/frontend tests.

## Implementation Order

1. Implement experiment service and constraints.
2. Implement evaluation run creation shell.
3. Implement comparison queries.
4. Build comparison UI using existing explorer evidence.
5. Add compatibility and failure tests.
6. Update docs and completion report.

## Technical Constraints

- Experiments must reference dataset versions and ground-truth sets, not mutable dataset names.
- Comparison must use immutable runs and pipeline versions.
- UI must preserve run, document, page, and field context.

## Data Contracts

Contracts: experiments, evaluation_runs, evaluation_items, pipeline_versions, dataset_versions, ground_truth_sets, comparison response shapes.

## Testing Strategy

- Unit tests: experiment compatibility rules.
- Integration tests: create experiment and evaluation shell.
- Contract tests: comparison response shape.
- Migration tests: not applicable.
- Failure-path tests: incompatible ground-truth set, missing baseline, mutable dataset reference.
- Static analysis: yes.
- Linting: yes.
- Type checking: yes.

## Validation Commands

Use established backend and frontend validation commands.

P10 completion validation executed on 2026-08-09:

- `python -m ruff check apps/api/docscope_api/application/experiments.py apps/api/docscope_api/infrastructure/database/experiments.py apps/api/docscope_api/api/experiments.py apps/api/tests/experiments`: passed.
- `python -m pytest apps/api/tests/experiments -q`: 13 passed, 0 skipped, 1 existing Starlette `python_multipart` deprecation warning.
- `python -m ruff check apps/api`: passed.
- `python -m mypy apps/api/docscope_api apps/api/docscope_domain`: passed.
- `python -m pytest apps/api/tests -q`: 148 passed, 0 skipped, 1 existing Starlette `python_multipart` deprecation warning.
- `npm.cmd run lint` in `apps/web`: passed.
- `npm.cmd run typecheck` in `apps/web`: passed.
- `npm.cmd run build` in `apps/web`: passed after rerunning with elevated filesystem permission because sandboxed Next.js trace-file creation failed with Windows `EPERM`.

## Acceptance Criteria

- Experiment references baseline, candidates, dataset version, and ground-truth set.
- Incompatible selections are rejected.
- Comparison APIs return deterministic diff inputs.
- Comparison UI links back to trace evidence.
- No regression gates or AI behavior are implemented.

## Definition of Done

- Experiment and comparison deliverables complete.
- Tests and validation executed.
- Required docs and memory updated.
- Completion report produced.
- P11 remains unimplemented.

## Rollback and Recovery

Experiment drafts can be deleted if no evaluation run references them. Completed evaluation references must remain auditable.

## Risks

- Version mismatch: mitigate with compatibility validation.
- UI complexity: mitigate by reusing explorer components.
- Evaluation shell overreach: mitigate by deferring regression gates to P11.

## Documentation Updates Required

Every phase must update:

- [../MASTER_IMPLEMENTATION_PLAN.md](../MASTER_IMPLEMENTATION_PLAN.md)
- [../../memory/current-status.md](../../memory/current-status.md)
- [../../memory/completed-features.md](../../memory/completed-features.md)
- [../../memory/next-task.md](../../memory/next-task.md)

Phase-specific updates:

- [../../13-evaluation/evaluation-methodology.md](../../13-evaluation/evaluation-methodology.md) if experiment semantics change.
- [../../06-features/ocr-comparison.md](../../06-features/ocr-comparison.md) if UI behavior changes.

## Completion Report Requirements

Use [../COMPLETION_REPORT_TEMPLATE.md](../COMPLETION_REPORT_TEMPLATE.md). Include experiment compatibility evidence.

## Exit Criteria

P10 can move to `COMPLETE` when experiments and comparison workflows can prepare reproducible evaluation inputs.

Exit criteria status: met.

## Next Phase Handoff

P11 can assume experiments, comparison inputs, validators, dataset versions, and ground-truth sets exist.
