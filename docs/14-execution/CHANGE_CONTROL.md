# Change Control

## Purpose

Change control prevents silent scope drift, unstable contracts, and architecture changes disguised as implementation details.

## When An ADR Is Required

Create or update an ADR when a change affects:

- Clean Architecture dependency direction.
- Bounded contexts.
- Canonical trace schema.
- Replay semantics.
- Plugin execution model.
- Tenant isolation.
- Provider independence.
- Evaluation reproducibility.
- Database ownership of core entities.
- Public API versioning.

## Master Plan Update Required

Update [MASTER_IMPLEMENTATION_PLAN.md](MASTER_IMPLEMENTATION_PLAN.md) when:

- Phase status changes.
- Dependencies change.
- Scope changes.
- A blocker appears or is resolved.
- A phase is reopened.
- A new milestone or phase is added.
- Progress calculation changes.

## Phase Scope Changes

Phase scope may change only when:

- Existing docs contain a direct contradiction.
- A dependency is discovered that blocks acceptance criteria.
- Security or data-loss risk requires reordering.
- A human explicitly approves the change.

The phase document and master plan must both be updated.

## Newly Discovered Dependencies

Record dependency, reason, affected phases, acceptance criteria impact, and whether the dependency changes the DAG. If the DAG would become cyclic, the change is rejected until phases are restructured.

## Blockers

Blockers must include:

- Blocking condition.
- Impacted phase and acceptance criteria.
- Attempts made.
- Required decision or external action.
- Owner.

## Urgent Fixes

Urgent fixes to completed phases require:

- Explicit reason.
- Minimal scope.
- Regression check.
- Completion report addendum.
- Master plan update if status changes.

## Completed-Phase Modifications

A completed phase may be reopened only when:

- A defect breaks a later dependency.
- A security issue exists.
- A canonical contract is incorrect.
- A migration/data integrity issue is found.

Reopening requires status change from `COMPLETE` to `IN_PROGRESS` through an approved change request.

## Canonical Schema Changes

Canonical schema changes require:

- Compatibility analysis.
- Migration plan.
- Versioning plan.
- Contract tests.
- API documentation update.
- Replay impact analysis.

## Database Migration Corrections

Migration corrections require forward-safe repair unless no environment has consumed the migration. Destructive migrations require explicit approval.

## Dependency Upgrades

Dependency additions or upgrades require:

- Justification.
- Security review.
- Lockfile update if tooling exists.
- Test evidence.
- Documentation update when operationally relevant.

## Security Issues

Security issues override phase order only for containment. Permanent fixes must still update architecture, phase docs, and memory.
