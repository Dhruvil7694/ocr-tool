# Remediation Protocol

## Purpose

This protocol adapts the P01-P13 implementation discipline to release-remediation work driven by the MVP release-readiness audit.

The source audit is immutable evidence. Do not edit the audit documents to make remediation appear complete.

## Instruction Precedence

1. Accepted ADRs and architecture decisions.
2. Active remediation work package under [work-packages/](work-packages/).
3. [MASTER_REMEDIATION_PLAN.md](MASTER_REMEDIATION_PLAN.md).
4. [REMEDIATION_PROTOCOL.md](REMEDIATION_PROTOCOL.md).
5. Ad-hoc prompt.

If remediation conflicts with completed P01-P13 semantics, stop and use change control unless the audited defect explicitly requires the change.

## Source Of Truth

Every remediation session must read:

- [MASTER_REMEDIATION_PLAN.md](MASTER_REMEDIATION_PLAN.md)
- The active RXX work package
- [REMEDIATION_PROTOCOL.md](REMEDIATION_PROTOCOL.md)
- [../15-release-readiness/RELEASE_READINESS_REPORT.md](../15-release-readiness/RELEASE_READINESS_REPORT.md)
- [../15-release-readiness/END_TO_END_VALIDATION.md](../15-release-readiness/END_TO_END_VALIDATION.md)
- [../15-release-readiness/REMEDIATION_BACKLOG.md](../15-release-readiness/REMEDIATION_BACKLOG.md)
- [../14-execution/IMPLEMENTATION_PROTOCOL.md](../14-execution/IMPLEMENTATION_PROTOCOL.md)
- [../14-execution/CHANGE_CONTROL.md](../14-execution/CHANGE_CONTROL.md)
- [../memory/current-status.md](../memory/current-status.md)
- [../memory/next-task.md](../memory/next-task.md)

Repository inspection is still required before assumptions are made.

## Remediation Preconditions

Before implementation begins:

- Current branch must be the package branch for the active RXX work.
- Working tree must be clean unless the prompt explicitly authorizes continuing existing remediation edits.
- Active RXX status must be `READY`.
- Earlier dependencies must be `COMPLETE`.
- Later RXX packages must remain `PLANNED`.
- No P14 may exist.
- Application changes must map to one or more RR findings.

If any precondition fails, stop and report it.

## Scope Control

Every code change must map to an audit finding. Do not perform unrelated cleanup, speculative refactoring, new roadmap features, or broad architecture reshaping.

Allowed work is the minimum work required to satisfy the active RXX acceptance criteria and regression evidence.

Forbidden for all remediation packages:

- Creating P14.
- Changing product direction outside audited defects.
- Marking audit findings resolved without validation evidence.
- Editing original audit evidence as a substitute for remediation.
- Combining unrelated RXX packages in one implementation task.

## Status Lifecycle

Use only:

- `PLANNED`
- `READY`
- `IN_PROGRESS`
- `BLOCKED`
- `IN_REVIEW`
- `COMPLETE`

Implementation begins only after `READY -> IN_PROGRESS`. A package becomes `COMPLETE` only after implementation, validation, documentation updates, completion evidence, and review or explicit self-verification.

## Change Control

Use [../14-execution/CHANGE_CONTROL.md](../14-execution/CHANGE_CONTROL.md) when remediation affects:

- Tenant isolation.
- Public API versioning.
- Database ownership of core entities.
- Canonical trace schema.
- Replay semantics.
- Evaluation reproducibility.
- Provider independence.
- Security boundary.
- Completed-phase behavior beyond the audited defect.

## Branches

Umbrella planning branch:

- `release/mvp-v1-remediation`

Suggested implementation branches:

- `release/r01-quality-gates`
- `release/r02-access-control`
- `release/r03-public-bootstrap-workflow`
- `release/r04-experiment-replay-workflow`
- `release/r05-release-verification`

Do not create package branches until the corresponding package is approved to start.

## Validation

Every remediation must run the validation commands listed in its RXX document. Commands must be actual repository commands, not touched-file-only checks unless the RXX explicitly permits them as supplementary evidence.

Do not claim a command passed unless it actually ran successfully.

## Completion Evidence

Resolved findings must reference:

- Commit or branch containing the remediation.
- Files changed.
- Tests/checks run.
- Acceptance criteria evidence.
- Any migration or API compatibility evidence.
- Remaining known limitations.

Use [REMEDIATION_COMPLETION_TEMPLATE.md](REMEDIATION_COMPLETION_TEMPLATE.md) for package completion reports.

## Git Handoff

Git handoff remains separate from implementation unless explicitly authorized.

Normal handoff:

1. Inspect worktree.
2. Stage intentionally.
3. Commit with an RXX-scoped message.
4. Push the RXX package branch.
5. Prepare human review.
6. Do not merge to `main` without explicit approval.

Never force push.

## Human Review Boundary

Human review occurs before handoff completion. A package marked `COMPLETE` means its evidence is ready and reviewed; it does not by itself approve release.
