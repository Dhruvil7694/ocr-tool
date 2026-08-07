# DocScope Execution System

## Purpose

This folder controls all future DocScope implementation work. It exists so separate Codex sessions, human reviewers, and future engineers follow the same architecture, phase scope, dependency order, and documentation-update rules.

DocScope is trace-first and evaluation-first. Implementation must preserve canonical data contracts, artifact lineage, versioned replay, deterministic evaluation, and Clean Architecture dependency direction.

## Source of Truth

[MASTER_IMPLEMENTATION_PLAN.md](MASTER_IMPLEMENTATION_PLAN.md) is the execution source of truth. Phase documents under [phases/](phases/) define phase-level scope and acceptance criteria.

## Human Workflow

1. Open the master plan.
2. Confirm exactly one phase is `READY` or `IN_PROGRESS`.
3. Read the active phase document.
4. Review dependencies, forbidden work, acceptance criteria, and completion-report requirements.
5. Approve status transitions only when required evidence exists.

## Codex Workflow

Every implementation session must read:

1. [MASTER_IMPLEMENTATION_PLAN.md](MASTER_IMPLEMENTATION_PLAN.md)
2. The active phase document.
3. [../memory/AI_WORKING_AGREEMENT.md](../memory/AI_WORKING_AGREEMENT.md)
4. [../memory/project-context.md](../memory/project-context.md)
5. [../memory/decisions.md](../memory/decisions.md)
6. [../memory/current-status.md](../memory/current-status.md)
7. Relevant architecture and ADR documents.

Codex must implement only the active phase, refuse future-phase work, inspect the repository before modifying files, run relevant checks, update required docs, and produce a completion report.

## Phase Progression

Statuses and legal transitions are defined in [PHASE_STATUS_MODEL.md](PHASE_STATUS_MODEL.md). A phase can move to `COMPLETE` only after acceptance criteria, tests, documentation updates, and completion-report requirements are satisfied.

## Change Control

[CHANGE_CONTROL.md](CHANGE_CONTROL.md) defines how to handle architecture changes, scope changes, blockers, urgent fixes, schema changes, dependency upgrades, and completed-phase modifications. Silent architecture changes are forbidden.

## Verification

Completion is verified through objective phase acceptance criteria, validation commands, test results, updated memory files, master-plan status updates, and a phase completion report using [COMPLETION_REPORT_TEMPLATE.md](COMPLETION_REPORT_TEMPLATE.md).
