# Phase Status Model

## Valid Statuses

- `PLANNED`: phase exists but dependencies or approval are not ready.
- `READY`: phase dependencies are complete and implementation may begin.
- `IN_PROGRESS`: implementation work has started.
- `BLOCKED`: implementation cannot proceed without resolving a recorded blocker.
- `IN_REVIEW`: implementation is complete enough for verification and review.
- `COMPLETE`: acceptance criteria, tests, docs, memory updates, and completion report are finished.

## Allowed Transitions

### PLANNED -> READY

- Trigger: human approval or completion of all dependencies.
- Required evidence: dependency phases are `COMPLETE`; no unresolved blocker prevents start.
- Required document updates: master phase registry, active pointer when this becomes the active phase, phase document status, memory next task.
- Rollback behavior: return to `PLANNED` if a dependency was marked complete incorrectly.

### READY -> IN_PROGRESS

- Trigger: Codex or engineer begins implementation after reading required docs.
- Required evidence: repository inspection summary and confirmed active phase.
- Required document updates: master plan, phase document, current-status memory.
- Rollback behavior: return to `READY` only if no code or implementation docs changed.

### IN_PROGRESS -> BLOCKED

- Trigger: blocker prevents meaningful progress.
- Required evidence: blocker description, attempted resolution, impacted acceptance criteria.
- Required document updates: master blocker summary, phase document risks/blockers, current-status memory, next-task memory if user action is required.
- Rollback behavior: move to `IN_PROGRESS` when blocker is resolved and evidence is recorded.

### BLOCKED -> IN_PROGRESS

- Trigger: blocker resolved.
- Required evidence: resolution note and validation that blocked work can continue.
- Required document updates: master blocker summary, phase document, current-status memory.
- Rollback behavior: return to `BLOCKED` if the same blocker recurs.

### IN_PROGRESS -> IN_REVIEW

- Trigger: implementation work and self-checks are complete.
- Required evidence: tests/checks run, acceptance criteria evidence, docs updated, completion report draft.
- Required document updates: master phase registry, phase document status, current-status memory.
- Rollback behavior: return to `IN_PROGRESS` when review finds missing work.

### IN_REVIEW -> IN_PROGRESS

- Trigger: reviewer or validation finds defects.
- Required evidence: review findings or failed validation command.
- Required document updates: phase status, blocker or finding notes if applicable.
- Rollback behavior: return to `IN_REVIEW` after fixes and validation.

### IN_REVIEW -> COMPLETE

- Trigger: reviewer approval or explicit self-verification when no reviewer is present.
- Required evidence: all acceptance criteria satisfied, validation commands reported, completion report finalized, required docs and memory updated.
- Required document updates: master plan, phase document, current-status memory, completed-features memory, next-task memory.
- Rollback behavior: completed phases may be reopened only through [CHANGE_CONTROL.md](CHANGE_CONTROL.md).

## Disallowed Transitions

- `PLANNED -> COMPLETE`.
- `READY -> COMPLETE`.
- `BLOCKED -> COMPLETE`.
- `COMPLETE -> IN_PROGRESS` without approved reopen.
- Any transition that skips required evidence.
