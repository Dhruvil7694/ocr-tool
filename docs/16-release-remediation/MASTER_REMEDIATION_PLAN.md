# Master Remediation Plan

## Baseline

- MVP baseline SHA: `5e136d9b2f98b443553fc9927e29166ffea86fea`
- Audit commit SHA: `c4a4953c0e94a496b9737ea2ad968b9ad539d957`
- Audit tag: `docscope-mvp-v1-audit`
- Audit tag meaning: MVP implementation baseline was audited and the release recommendation was `NOT READY`.
- Audit tag does not mean release approval.
- Release recommendation: `NOT READY`

## Objective

Move DocScope from:

`NOT READY`

to either:

`READY`

or:

`READY WITH REMEDIATIONS`

based on a fresh release-readiness verification.

## Rules

- No P14.
- Remediation IDs are not product phase IDs.
- No new product features unless required to close an audited release blocker.
- Every remediation must map to one or more RR findings.
- No unrelated cleanup.
- Every behavioral fix must include regression coverage.
- Existing P01-P13 semantics remain authoritative unless an audited defect requires change control.
- Audit findings cannot be marked resolved without evidence.
- R05 performs full-system verification; it must not assume R01-R04 succeeded merely because they are marked `COMPLETE`.

## Status Model

Use only:

- `PLANNED`
- `READY`
- `IN_PROGRESS`
- `BLOCKED`
- `IN_REVIEW`
- `COMPLETE`

Exactly one remediation work package is initially `READY`.

## Work Package Registry

| ID | Name | Status | Audit findings addressed | Dependencies | Release-blocking? | Expected outcome | Complexity | Document link |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R01 | Quality Gates | COMPLETE | RR-001 | None | YES | Repository mandatory quality gates pass without weakening configured release checks. | M | [work-packages/R01_QUALITY_GATES.md](work-packages/R01_QUALITY_GATES.md) |
| R02 | Access Control | READY | RR-002 | R01 | YES | MVP release has the smallest appropriate actor/authentication boundary for the intended deployment model. | XL | [work-packages/R02_ACCESS_CONTROL.md](work-packages/R02_ACCESS_CONTROL.md) |
| R03 | Public Bootstrap Workflow | PLANNED | RR-003 | R02 | YES | A legitimate caller can establish minimum usable product state without direct SQL mutation. | L | [work-packages/R03_PUBLIC_BOOTSTRAP_WORKFLOW.md](work-packages/R03_PUBLIC_BOOTSTRAP_WORKFLOW.md) |
| R04 | Experiment / Replay Workflow Closure | PLANNED | RR-004 | R03 | YES | Experiment comparison, replay, and regression journey can complete through documented public/application boundaries. | XL | [work-packages/R04_EXPERIMENT_REPLAY_WORKFLOW.md](work-packages/R04_EXPERIMENT_REPLAY_WORKFLOW.md) |
| R05 | Release Verification | PLANNED | RR-001, RR-002, RR-003, RR-004, RR-005, RR-006, RR-007, RR-008, RR-009, RR-010, RR-011 | R01, R02, R03, R04 | YES | Fresh release-readiness verification produces `READY`, `READY WITH REMEDIATIONS`, or `NOT READY` with evidence. | L | [work-packages/R05_RELEASE_VERIFICATION.md](work-packages/R05_RELEASE_VERIFICATION.md) |

## Dependency Graph

```text
R01 Quality Gates
  |
  v
R02 Access Control
  |
  v
R03 Public Bootstrap Workflow
  |
  v
R04 Experiment / Replay Workflow Closure
  |
  v
R05 Release Verification
```

## Dependency Challenge

The requested order is technically sound for this baseline.

R01 comes first because failing mandatory checks make later behavioral work harder to trust and may mask regressions. R02 precedes R03 because public bootstrap workflows need a server-side actor and organization/project trust boundary. R03 precedes R04 because experiment and replay workflows depend on project, document, artifact, schema, pipeline, dataset, and ground-truth state being established through approved boundaries. R05 must remain last because it is a verification package, not a feature implementation package.

## Release Blocker Mapping

| Release blocker | Remediation package | Notes |
| --- | --- | --- |
| RR-001 | R01 | Covers backend Ruff format, repository-level mypy, frontend Prettier, and directly related CI quality-gate alignment. |
| RR-002 | R02 | Covers authentication/API-key authorization and prevention of caller impersonation by request parameters. |
| RR-003 | R03 | Covers missing public/product bootstrap path that forced direct SQL in the audit E2E. |
| RR-004 | R04 | Covers missing public evaluation execution path that forced direct mutation for comparison/replay/regression. |

## Non-Blocking Finding Routing

RR-005 through RR-011 are not initially assigned standalone implementation packages. They are verified in R05 and may be addressed only if required by blocker closure, release verification, or explicit change control.

## Branch Plan

Current umbrella branch:

- `release/mvp-v1-remediation`

Suggested implementation branches, created only when each package starts:

- `release/r01-quality-gates`
- `release/r02-access-control`
- `release/r03-public-bootstrap-workflow`
- `release/r04-experiment-replay-workflow`
- `release/r05-release-verification`

## Current State

R01 is complete. R02 is ready to begin. R03-R05 remain planned.
