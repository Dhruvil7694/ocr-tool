# Implementation Protocol

## 1. Purpose

This file is the permanent execution contract for AI-assisted DocScope development. It defines the required workflow for all future implementation phases so individual prompts can stay concise while preserving scope control, architecture discipline, testing rigor, documentation synchronization, Git hygiene, and completion reporting.

Do not treat this protocol as a replacement for the rest of the execution system. It consolidates permanent rules and points to the authoritative documents that own detailed status, change-control, phase, and report behavior.

Instruction precedence is:

1. Accepted ADRs and architecture decisions.
2. Active phase document.
3. [MASTER_IMPLEMENTATION_PLAN.md](MASTER_IMPLEMENTATION_PLAN.md).
4. [IMPLEMENTATION_PROTOCOL.md](IMPLEMENTATION_PROTOCOL.md).
5. Ad-hoc implementation prompt.

If a lower-priority instruction conflicts with a higher-priority source, follow the higher-priority source and report the conflict. Do not silently resolve architectural contradictions.

## 2. Source-of-Truth Rules

Documentation is authoritative. Repository inspection is still required before assumptions are made because implementation state can drift from memory, prompts, or previous reports.

Every implementation session must read:

- [MASTER_IMPLEMENTATION_PLAN.md](MASTER_IMPLEMENTATION_PLAN.md).
- The current phase document under [phases/](phases/).
- [IMPLEMENTATION_PROTOCOL.md](IMPLEMENTATION_PROTOCOL.md).
- [../memory/AI_WORKING_AGREEMENT.md](../memory/AI_WORKING_AGREEMENT.md).
- [../memory/project-context.md](../memory/project-context.md).
- [../memory/decisions.md](../memory/decisions.md).
- [../memory/current-status.md](../memory/current-status.md).
- [../memory/next-task.md](../memory/next-task.md).
- Relevant architecture docs referenced by the active phase.
- Relevant ADRs referenced by the active phase.
- The previous phase completion report where applicable.

When documents disagree with current repository state, report the mismatch before implementing. Use [CHANGE_CONTROL.md](CHANGE_CONTROL.md) when resolving the mismatch changes architecture, scope, dependencies, canonical contracts, or completed-phase behavior.

## 3. Phase Preconditions

Before implementation begins, confirm:

- The current branch matches the active phase branch convention.
- The working tree is clean.
- Dependency phases are `COMPLETE`.
- The current phase is `READY`.
- Future phases remain `PLANNED` unless dependencies and human approval have made exactly one future phase `READY`.
- The previous phase checkpoint tag exists where applicable.
- `main` contains the previous completed phase baseline.
- No secrets, runtime data, generated artifacts, caches, virtual environments, local databases, or build outputs are tracked.

If any required precondition fails, stop. Do not modify implementation. Report the blocker with the exact failed check and the source document or repository evidence.

## 4. Phase Status Lifecycle

Use only these statuses:

- `PLANNED`
- `READY`
- `IN_PROGRESS`
- `BLOCKED`
- `IN_REVIEW`
- `COMPLETE`

Follow all transitions and evidence requirements in [PHASE_STATUS_MODEL.md](PHASE_STATUS_MODEL.md).

Implementation begins only after `READY -> IN_PROGRESS`. `COMPLETE` is allowed only after implementation, validation, documentation updates, completion reporting, and review or explicit self-verification when no reviewer is present.

## 5. Scope Control

Every implementation session must:

- Implement only the active phase.
- Obey the active phase `Scope`.
- Obey the active phase `Out of Scope`.
- Obey the active phase `Forbidden Work`.
- Avoid speculative abstractions.
- Avoid future-phase placeholders.
- Avoid opportunistic refactors.
- Preserve completed-phase behavior.
- Avoid changing architecture silently.

If future work appears necessary, record it in the appropriate documentation or completion report rather than implementing it. If the future work blocks the active phase, use [CHANGE_CONTROL.md](CHANGE_CONTROL.md) or mark the phase `BLOCKED` according to [PHASE_STATUS_MODEL.md](PHASE_STATUS_MODEL.md).

## 6. Change Control

Stop implementation and invoke [CHANGE_CONTROL.md](CHANGE_CONTROL.md) when work encounters:

- An architecture contradiction.
- A canonical contract change.
- A database redesign.
- A dependency change with architectural impact.
- A completed-phase modification.
- A security boundary change.
- A phase dependency change.
- A destructive migration.
- A public contract break.
- Any change requiring an ADR under [CHANGE_CONTROL.md](CHANGE_CONTROL.md).

Do not silently resolve architectural contradictions. Record the contradiction, affected documents, implementation impact, and required owner decision.

## 7. Implementation Discipline

Implementation work must follow these rules:

- Inspect before editing.
- Make minimal changes.
- Keep boundaries explicit.
- Do not create fake implementations.
- Do not report fake test results.
- Do not add TODO, TBD, or placeholder behavior unless explicitly approved.
- Do not use broad lint, type, or test suppressions.
- Do not add unnecessary dependencies.
- Do not introduce hidden global state.
- Do not leak vendor SDK objects or concepts across architecture boundaries.
- Do not rewrite unrelated files.

Prefer reversible changes. Preserve established repository patterns unless the active phase or approved change control requires a different design.

## 8. Dependency Policy

New dependencies require:

- A technical reason.
- An explanation of why the standard library or current dependencies are insufficient.
- Security and license awareness where applicable.
- Lockfile updates where tooling uses lockfiles.
- Documentation in the phase completion report.

Do not introduce dependencies for convenience alone. If a dependency affects architecture, public contracts, provider independence, deployment, or security posture, stop and follow [CHANGE_CONTROL.md](CHANGE_CONTROL.md) before adopting it.

## 9. Testing Protocol

Each phase must run every mandatory check defined in its phase document. Relevant checks may include:

- Unit tests.
- Integration tests.
- Contract tests.
- Migration tests.
- Architecture tests.
- Type checking.
- Linting.
- Formatting.
- Docker or runtime checks.

Only relevant checks need to run, but mandatory phase checks cannot be skipped. Do not invent commands that are not present in the repository. Never claim a command passed unless it actually ran successfully.

If a check is not applicable, explain why in the completion report. If a required check cannot run because of an external condition, report the exact blocker and do not mark the phase `COMPLETE`.

## 10. Failure Handling

If a required command fails:

- Record the exact command and failure.
- Determine whether the failure is related to the active phase.
- Fix the failure if the fix is within active-phase scope.
- Do not hide the failure.
- Do not suppress the failure without a documented reason and review.
- Do not mark the phase `COMPLETE` while mandatory checks fail.

Use `BLOCKED` when resolution requires external action or work outside the approved phase scope.

## 11. Architecture Boundary Verification

Every phase must explicitly verify that it did not violate previously established boundaries. Boundary checks should be automated where practical and documented in the completion report.

Examples include:

- Domain independence.
- Persistence separation.
- Infrastructure isolation.
- API boundary.
- Storage boundary.
- Worker boundary.
- Vendor SDK containment.
- Clean Architecture dependency direction.

If no automated check exists for a relevant boundary, inspect imports, file placement, and data contracts manually and record the evidence.

## 12. Documentation Synchronization

Every completed phase must update:

- [MASTER_IMPLEMENTATION_PLAN.md](MASTER_IMPLEMENTATION_PLAN.md).
- The active phase document.
- [../memory/current-status.md](../memory/current-status.md).
- [../memory/completed-features.md](../memory/completed-features.md).
- [../memory/next-task.md](../memory/next-task.md).
- [../memory/decisions.md](../memory/decisions.md) when required.
- Affected technical docs.
- The phase completion report.

Do not rewrite unrelated documentation. If a document is stale but outside the active phase, update it only when it would otherwise mislead the next phase or contradict the source-of-truth order.

## 13. Completion Workflow

The standard implementation flow is:

1. `READY`.
2. Move the active phase to `IN_PROGRESS`.
3. Implement only active-phase deliverables.
4. Run required validation.
5. Move the phase to `IN_REVIEW`.
6. Perform self-review and address findings.
7. Move the phase to `COMPLETE` only when all required evidence exists.

After `COMPLETE`, the next phase may become `READY` only if dependencies permit. Do not implement the next phase in the same task unless explicitly approved.

## 14. Mandatory Self-Review

Before `COMPLETE`, verify:

- No future-phase work was implemented.
- No architecture drift occurred.
- No unnecessary abstraction was introduced.
- No dependency was added without explanation.
- Required tests and checks pass.
- No hidden generated files are staged or tracked.
- Documentation reflects the actual implementation.
- Known limitations are recorded.
- The next phase can safely rely on delivered contracts.

Findings from self-review must be fixed when they are in scope. Out-of-scope findings must be documented and routed through change control when necessary.

## 15. Completion Report

Every implementation phase must create:

`docs/14-execution/reports/PXX_COMPLETION_REPORT.md`

Use [COMPLETION_REPORT_TEMPLATE.md](COMPLETION_REPORT_TEMPLATE.md). The report must include concrete evidence, command results, files changed, acceptance-criteria mapping, architecture deviations, dependency changes, security considerations, known limitations, blockers, and next-phase readiness.

Do not use vague claims such as "everything works" as evidence.

## 16. Git Policy During Implementation

Implementation phases must:

- Work on a phase-specific feature branch.
- Not commit unless the prompt explicitly authorizes commit.
- Not push unless the prompt explicitly authorizes push.
- Not merge into `main` during implementation.
- Leave Git handoff as a separate controlled operation.

This separation is intentional. Implementation work produces validated changes and a completion report; handoff freezes an approved checkpoint.

## 17. Git Handoff Protocol

After phase approval, the handoff task should:

- Inspect the working tree.
- Verify intended changes.
- Verify `.gitignore`.
- Stage intentionally.
- Commit with the approved phase message.
- Create the annotated phase tag.
- Fast-forward `main` where possible.
- Push `main`.
- Push the phase branch.
- Push the tag.
- Create the next phase branch.
- Verify a clean working tree.
- Ensure no next-phase implementation occurred.

Never force push. If fast-forward is impossible, stop and report the divergence rather than creating an unapproved merge strategy.

## 18. Tagging Convention

Use stable annotated tags:

- `p01-foundation`
- `p02-core-domain`
- `p03-database-and-migrations`
- `p04-artifact-storage`

Continue using the phase slug convention for future phases:

`pXX-phase-slug`

Tags are immutable historical checkpoints. `main` advances only after approved phases.

## 19. Branch Convention

Use:

`main`

and:

`feature/<phase-id>-<phase-slug>`

Examples:

- `feature/p05-jobs-and-outbox`
- `feature/p06-canonical-trace-ingestion`

Do not reuse completed phase branches for later implementation.

## 20. Prompt Contract

Future implementation prompts should be concise. A normal future prompt should only need to specify:

- The active phase.
- Relevant technical concerns.
- Unusual phase-specific constraints.
- The instruction to follow [IMPLEMENTATION_PROTOCOL.md](IMPLEMENTATION_PROTOCOL.md).

Do not repeat the entire permanent execution protocol in every prompt. [PROMPT_CONTRACT.md](PROMPT_CONTRACT.md) defines the concise prompt shape and must reference this protocol rather than duplicating it.

## 21. Human Review Boundary

AI agents must not assume completion automatically means approval.

The normal boundary is:

1. Completion report.
2. Human or architect review.
3. Git handoff.
4. Next phase.

Do not combine implementation and handoff unless explicitly requested. Do not begin the next phase until the master plan, active phase document, and memory files agree that it is the active approved phase.
