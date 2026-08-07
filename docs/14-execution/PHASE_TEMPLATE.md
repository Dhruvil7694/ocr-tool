# Phase Template

## Phase Metadata

- Phase ID:
- Phase name:
- Milestone:
- Status:
- Owner:
- Dependencies:
- Risk level:
- Estimated complexity:
- Architecture references:
- ADR references:

## Objective

Describe exactly what capability this phase delivers.

## Why This Phase Exists

Explain why it is necessary and why it appears at this point in the sequence.

## Scope

- Included work item.

## Out of Scope

- Excluded work item.

## Forbidden Work

- Phase-specific forbidden work.

## Preconditions

- Required precondition.

## Deliverables

- Concrete artifact, service, migration, interface, test, documentation, or configuration.

## Files and Areas Expected to Change

- Expected folders or files when known.

## Implementation Order

1. Ordered implementation step.

## Technical Constraints

- Architecture or implementation rule.

## Data Contracts

- Referenced canonical contracts.

## Testing Strategy

- Unit tests:
- Integration tests:
- Contract tests:
- Migration tests:
- Failure-path tests:
- Static analysis:
- Linting:
- Type checking:

## Validation Commands

Commands must be finalized when tooling exists. Do not invent commands that are not present in the repository.

## Acceptance Criteria

- Verifiable acceptance criterion.

## Definition of Done

- Engineering deliverables complete.
- Tests and validation executed or explicitly blocked.
- Required documentation updated.
- Completion report produced.

## Rollback and Recovery

State how failed changes can be reverted or repaired.

## Risks

- Risk and mitigation.

## Documentation Updates Required

Every phase must update:

- [MASTER_IMPLEMENTATION_PLAN.md](MASTER_IMPLEMENTATION_PLAN.md)
- [../memory/current-status.md](../memory/current-status.md)
- [../memory/completed-features.md](../memory/completed-features.md)
- [../memory/next-task.md](../memory/next-task.md)

Also list phase-specific documentation updates.

## Completion Report Requirements

Use [COMPLETION_REPORT_TEMPLATE.md](COMPLETION_REPORT_TEMPLATE.md).

## Exit Criteria

Define exactly when the phase can move to `COMPLETE`.

## Next Phase Handoff

State what the following phase can safely assume.
