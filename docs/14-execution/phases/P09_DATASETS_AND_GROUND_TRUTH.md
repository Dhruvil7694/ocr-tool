# P09 Datasets and Ground Truth

## Phase Metadata

- Phase ID: P09.
- Phase name: Datasets and Ground Truth.
- Milestone: M5 Evaluation and Benchmarking.
- Status: COMPLETE.
- Owner: Principal Engineer / Codex implementation agent.
- Dependencies: P03, P08.
- Risk level: High.
- Estimated complexity: L.
- Architecture references: [../../13-evaluation/benchmark-datasets.md](../../13-evaluation/benchmark-datasets.md), [../../13-evaluation/ground-truth-format.md](../../13-evaluation/ground-truth-format.md), [../../13-evaluation/annotation-guidelines.md](../../13-evaluation/annotation-guidelines.md).
- ADR references: [../../11-adr/0003-replay-semantics.md](../../11-adr/0003-replay-semantics.md).

## Objective

Implement logical datasets, frozen dataset versions, locked ground-truth sets, ground-truth records, and annotation/import contracts.

## Why This Phase Exists

Benchmarks are not reproducible without frozen dataset membership and locked labels. This phase follows validation foundation so ground truth can be validated against known schema and metric needs.

## Scope

- Dataset creation and listing.
- Dataset-version creation and freeze semantics.
- Dataset-version document membership.
- Ground-truth set draft and lock lifecycle.
- Ground-truth record import/upsert while draft.
- Coverage calculation.
- Tests for immutability and import validation.

## Out of Scope

- Full evaluation run orchestration.
- Leaderboards.
- Regression gates.
- AI-assisted annotation.
- Synthetic data generation.
- Complex reviewer assignment workflows.

## Forbidden Work

- No mutable edits to frozen dataset versions.
- No mutation of locked ground-truth sets.
- No evaluation scoring.
- No AI labeling.
- No synthetic document generator.
- No leaderboard.

## Preconditions

- P03 and P08 are `COMPLETE`.
- Schema versions exist or are represented by contracts.
- Deterministic validators and metric definitions exist.

## Deliverables

- Dataset and dataset-version services/endpoints.
- Ground-truth set services/endpoints.
- Import validation for ground-truth records.
- Coverage computation.
- Tests for lock/freeze behavior.
- Annotation contract documentation updates if needed.

## Files and Areas Expected to Change

- Backend dataset/evaluation modules.
- Backend API modules for datasets and ground truth.
- Frontend routes if minimal dataset management UI is included.
- Backend tests.
- Evaluation docs if contract corrections are required.

## Implementation Order

1. Implement dataset service.
2. Implement dataset-version freeze behavior.
3. Implement ground-truth set draft lifecycle.
4. Implement ground-truth record validation and upsert.
5. Implement lock behavior.
6. Implement coverage calculation.
7. Add tests and validation.
8. Update docs and completion report.

## Technical Constraints

- Frozen dataset versions are immutable.
- Locked ground-truth sets are immutable.
- Ground-truth records must reference documents in the dataset version.
- Coverage must disclose missing required labels.

## Data Contracts

Contracts: datasets, dataset_versions, dataset_version_documents, ground_truth_sets, ground_truth_records, ground truth JSON format.

## Testing Strategy

- Unit tests: selection hash and coverage helpers.
- Integration tests: create dataset version, import labels, lock set.
- Contract tests: ground-truth JSON import.
- Migration tests: not applicable beyond P03.
- Failure-path tests: mutate frozen version, mutate locked set, label document outside dataset.
- Static analysis: yes.
- Linting: yes.
- Type checking: yes.

## Validation Commands

Use backend and frontend commands established in P01 where relevant.

P09 executed backend validation only because no frontend files changed:

- `python -m ruff check .`
- `python -m mypy apps/api/docscope_api apps/api/docscope_domain`
- `python -m pytest -q`
- `python -m pytest apps/api/tests/datasets -q`

## Implementation Notes

- Dataset versions are created and frozen atomically through `POST /api/v1/datasets/{datasetId}/versions`; P09 does not introduce mutable draft dataset-version membership.
- Dataset-version retry behavior is resource-key idempotent by `dataset_id`, `version_key`, `selection_hash`, and sorted document membership.
- Ground-truth sets are mutable only while `draft`; `locked` sets reject record mutation.
- Ground-truth records use the P03 field-level record contract: one record per `ground_truth_set_id`, `document_id`, and `field_key`.
- Table-level ground truth remains representable as JSON-valued field records until a later phase adds table-specific scoring.

## Acceptance Criteria

- Dataset versions can be frozen with stable membership.
- Ground-truth sets can be drafted, validated, and locked.
- Locked ground-truth sets reject mutation.
- Labels for documents outside the dataset version are rejected.
- Coverage is calculated and exposed.
- No evaluation run execution is implemented.

## Definition of Done

- Dataset and ground-truth deliverables complete.
- Tests and validation executed.
- Required docs and memory updated.
- Completion report produced.
- P10 remains unimplemented.

## Rollback and Recovery

Draft ground-truth data can be corrected before locking. Locked-set corrections require creating a new ground-truth set. Frozen dataset corrections require a new dataset version.

## Risks

- Broken reproducibility: mitigate through immutability tests.
- Ambiguous labels: mitigate through import validation and coverage state.
- Dataset selection drift: mitigate with selection hashes.

## Documentation Updates Required

Every phase must update:

- [../MASTER_IMPLEMENTATION_PLAN.md](../MASTER_IMPLEMENTATION_PLAN.md)
- [../../memory/current-status.md](../../memory/current-status.md)
- [../../memory/completed-features.md](../../memory/completed-features.md)
- [../../memory/next-task.md](../../memory/next-task.md)

Phase-specific updates:

- [../../13-evaluation/benchmark-datasets.md](../../13-evaluation/benchmark-datasets.md).
- [../../13-evaluation/ground-truth-format.md](../../13-evaluation/ground-truth-format.md).
- [../../13-evaluation/annotation-guidelines.md](../../13-evaluation/annotation-guidelines.md).

## Completion Report Requirements

Use [../COMPLETION_REPORT_TEMPLATE.md](../COMPLETION_REPORT_TEMPLATE.md). Include freeze/lock evidence.

## Exit Criteria

P09 can move to `COMPLETE` when dataset versions and locked ground-truth sets are usable for experiments.

## Next Phase Handoff

P10 can assume immutable dataset versions and locked ground-truth sets exist for comparison workflows.
