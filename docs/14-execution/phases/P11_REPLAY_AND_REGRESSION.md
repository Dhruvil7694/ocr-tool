# P11 Replay and Regression

## Phase Metadata

- Phase ID: P11.
- Phase name: Replay and Regression.
- Milestone: M5 Evaluation and Benchmarking.
- Status: COMPLETE.
- Owner: Principal Engineer / Codex implementation agent.
- Dependencies: P10.
- Risk level: Critical.
- Estimated complexity: XL.
- Architecture references: [../../02-system/replay-and-versioning.md](../../02-system/replay-and-versioning.md), [../../13-evaluation/regression-testing.md](../../13-evaluation/regression-testing.md), [../../13-evaluation/leaderboard.md](../../13-evaluation/leaderboard.md).
- ADR references: [../../11-adr/0003-replay-semantics.md](../../11-adr/0003-replay-semantics.md).

## Objective

Implement evaluation replay, deterministic metric recomputation, regression gate evaluation, replay completeness reporting, and leaderboard-ready benchmark records.

## Why This Phase Exists

Reproducibility is the platform's trust claim. This phase comes after experiments because replay and regression need complete benchmark inputs.

## Scope

- Evaluation execution over immutable runs and locked versions.
- Evaluation replay without provider calls.
- Regression gate calculation.
- Replay completeness status.
- Leaderboard eligibility data.
- Tests for reproducibility and partial replay.

## Out of Scope

- AI failure analysis.
- Report export formatting beyond benchmark records.
- Production alerting.
- Synthetic data generation.
- Provider reruns.

## Forbidden Work

- No OCR/VLM/LLM provider calls during replay.
- No mutation of locked dataset or ground-truth inputs.
- No AI-generated regression explanation.
- No arbitrary metric formulas without versioned metric definition.
- No report export polish beyond required records.

## Preconditions

- P10 is `COMPLETE`.
- Experiments can identify baseline and candidate versions.
- Metrics and validators are deterministic.
- Required artifacts are retained in test fixtures.

## Deliverables

- Evaluation execution service.
- Replay service for evaluations.
- Regression gate engine.
- Replay completeness reporting.
- Leaderboard eligibility calculation.
- Reproducibility tests using fixed fixtures.

## Files and Areas Expected to Change

- Backend evaluation/replay modules.
- Backend metric computation modules.
- Backend API modules for replay/regression.
- Frontend regression/leaderboard-readiness UI if included.
- Backend tests.

## Implementation Order

1. Implement evaluation item execution.
2. Compute metrics using locked definitions.
3. Implement replay recomputation from retained artifacts.
4. Implement replay completeness status.
5. Implement regression gate evaluation.
6. Implement leaderboard eligibility data.
7. Add fixed-fixture reproducibility tests.
8. Update docs and completion report.

## Technical Constraints

- Replay cannot call external providers.
- Metric definitions and validator versions must be recorded with results.
- Partial replay must be explicit.
- Regression overrides require audit trail.

## Data Contracts

Contracts: evaluation_runs, evaluation_items, metrics, metric_definitions, replay response, regression gate result, leaderboard eligibility.

## Testing Strategy

- Unit tests: metric formulas and regression gates.
- Integration tests: evaluation run and replay on fixtures.
- Contract tests: replay and regression API responses.
- Migration tests: not applicable.
- Failure-path tests: missing artifact, expired artifact, incompatible metric version.
- Static analysis: yes.
- Linting: yes.
- Type checking: yes.

## Validation Commands

Use backend validation commands plus fixed-fixture evaluation tests defined during implementation.

## Acceptance Criteria

- Evaluation can compute metrics from locked versions.
- Replay recomputes same deterministic metrics from retained artifacts.
- Missing artifacts produce partial replay status.
- Regression gates classify pass/fail using documented thresholds.
- Leaderboard eligibility requires frozen dataset version, locked ground-truth set, metric versions, and immutable pipeline versions.
- No provider calls occur during replay.

## Definition of Done

- Replay/regression deliverables complete.
- Fixed-fixture reproducibility tests pass.
- Required docs and memory updated.
- Completion report produced.
- P12 remains unimplemented.

## Rollback and Recovery

Incorrect metric results require new metric-definition versions or corrected code with replay impact analysis. Historical results must remain auditable.

## Risks

- False reproducibility claims: mitigate with partial replay states.
- Metric drift: mitigate with versioned definitions and fixtures.
- Gate misclassification: mitigate with explicit threshold tests.

## Documentation Updates Required

Every phase must update:

- [../MASTER_IMPLEMENTATION_PLAN.md](../MASTER_IMPLEMENTATION_PLAN.md)
- [../../memory/current-status.md](../../memory/current-status.md)
- [../../memory/completed-features.md](../../memory/completed-features.md)
- [../../memory/next-task.md](../../memory/next-task.md)

Phase-specific updates:

- [../../02-system/replay-and-versioning.md](../../02-system/replay-and-versioning.md).
- [../../13-evaluation/regression-testing.md](../../13-evaluation/regression-testing.md).
- [../../13-evaluation/leaderboard.md](../../13-evaluation/leaderboard.md).

## Completion Report Requirements

Use [../COMPLETION_REPORT_TEMPLATE.md](../COMPLETION_REPORT_TEMPLATE.md). Include replay reproducibility evidence.

## Exit Criteria

P11 can move to `COMPLETE` when evaluations are reproducible and regression results are objective.

## Next Phase Handoff

P12 can assume rich evidence, validations, metrics, and regression context exist for AI failure analysis.
