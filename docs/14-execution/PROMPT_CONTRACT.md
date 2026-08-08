# Prompt Contract

## Purpose

This file defines the concise prompt shape for future DocScope implementation sessions. Permanent execution rules live in [IMPLEMENTATION_PROTOCOL.md](IMPLEMENTATION_PROTOCOL.md); prompts should reference that protocol instead of duplicating it.

## Required Prompt Elements

Every future implementation prompt should identify:

- The active phase ID and name.
- The active phase document.
- Any unusual phase-specific constraints or technical concerns.
- The instruction to follow [IMPLEMENTATION_PROTOCOL.md](IMPLEMENTATION_PROTOCOL.md).

## Standard Prompt Shape

```text
You are continuing DocScope implementation.

Active phase: PXX Phase Name.
Phase document: docs/14-execution/phases/PXX_PHASE_NAME.md.

Follow docs/14-execution/IMPLEMENTATION_PROTOCOL.md.
Implement only the active phase.
Do not implement future phases.
Do not commit, push, merge, or tag unless explicitly authorized.

Additional phase-specific notes:
- ...
```

## Required Behavior

Codex must follow [IMPLEMENTATION_PROTOCOL.md](IMPLEMENTATION_PROTOCOL.md), including required reading, repository inspection, phase preconditions, scope control, testing, failure handling, architecture-boundary verification, documentation synchronization, completion reporting, and Git separation.

## Contradictions

Instruction precedence is defined in [IMPLEMENTATION_PROTOCOL.md](IMPLEMENTATION_PROTOCOL.md). Contradictions that require architecture, scope, dependency, canonical contract, completed-phase, or public contract changes must follow [CHANGE_CONTROL.md](CHANGE_CONTROL.md).

## Completion Report

Every phase completion response must include or reference a report using [COMPLETION_REPORT_TEMPLATE.md](COMPLETION_REPORT_TEMPLATE.md).
