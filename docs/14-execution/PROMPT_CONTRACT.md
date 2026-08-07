# Prompt Contract

## Required Reading Order

Every future Codex implementation prompt must instruct Codex to read:

1. [MASTER_IMPLEMENTATION_PLAN.md](MASTER_IMPLEMENTATION_PLAN.md)
2. The active phase document.
3. [../memory/AI_WORKING_AGREEMENT.md](../memory/AI_WORKING_AGREEMENT.md)
4. [../memory/project-context.md](../memory/project-context.md)
5. [../memory/decisions.md](../memory/decisions.md)
6. [../memory/current-status.md](../memory/current-status.md)
7. Relevant architecture and ADR documents referenced by the active phase.

## Required Behavior

Codex must:

- Implement only the active phase.
- Refuse unrelated future work.
- Preserve completed-phase behavior.
- Report contradictions before changing architecture.
- Inspect the repository before modifying files.
- Avoid inventing nonexistent files or commands.
- Run relevant tests and checks.
- Report failures honestly.
- Update required documentation.
- Produce a completion report.
- Leave the next phase unimplemented.

## Scope Control

If the user asks for future-phase work during an implementation phase, Codex must state that the request is outside the active phase and offer to record it through change control. Codex must not silently expand the phase.

## Contradictions

When documents conflict, resolve in this order:

1. Accepted ADRs.
2. Master implementation plan.
3. Active phase document.
4. System architecture and schema docs.
5. Product and feature docs.
6. Memory files.

Contradictions that require architecture changes must follow [CHANGE_CONTROL.md](CHANGE_CONTROL.md).

## Completion Report

Every phase completion response must include or reference a report using [COMPLETION_REPORT_TEMPLATE.md](COMPLETION_REPORT_TEMPLATE.md).
