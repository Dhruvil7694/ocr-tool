# P12 AI Failure Analysis

## Phase Metadata

- Phase ID: P12.
- Phase name: AI Failure Analysis.
- Milestone: M6 AI Analysis and Production Readiness.
- Status: COMPLETE.
- Owner: Principal Engineer / Codex implementation agent.
- Dependencies: P07, P11.
- Risk level: High.
- Estimated complexity: L.
- Architecture references: [../../04-backend/ai-engine.md](../../04-backend/ai-engine.md), [../../06-features/ai-debugger.md](../../06-features/ai-debugger.md), [../../02-system/security.md](../../02-system/security.md).
- ADR references: [../../11-adr/0001-platform-boundaries.md](../../11-adr/0001-platform-boundaries.md), [../../11-adr/0003-replay-semantics.md](../../11-adr/0003-replay-semantics.md).

## Objective

Implement evidence-cited AI failure analysis over existing trace, validation, metric, and regression evidence with prompt versioning and insufficient-evidence behavior.

## Why This Phase Exists

AI explanations are only trustworthy after evidence, replay, and deterministic evaluation exist. This phase intentionally follows P11.

## Scope

- Prompt version records for AI analysis.
- Evidence pack builder.
- AI provider abstraction for analysis calls.
- AI analysis records and prompt executions.
- Citation validation.
- Insufficient-evidence outcome.
- Tests for evidence filtering, citation validation, and failure paths.

## Out of Scope

- Model-assisted validators in release gates.
- Auto-fixing traces or labels.
- Training/fine-tuning.
- Arbitrary agent workflows.
- Report generation.

## Forbidden Work

- No mutation of ground truth or validation results from AI output.
- No unsupported explanation claims.
- No provider call without prompt version and artifact record.
- No AI analysis before authorization check.
- No hidden prompt changes.
- No model-assisted release gate enforcement.

## Preconditions

- P07 and P11 are `COMPLETE`.
- Evidence navigation exists.
- Replay/regression evidence exists.
- Prompt/version schema exists.

## Deliverables

- AI analysis service.
- Evidence pack builder.
- Prompt version and prompt execution integration.
- Citation validator.
- AI analysis APIs and UI entry point if scoped.
- Tests for insufficient evidence and citation failures.

## Files and Areas Expected to Change

- Backend AI application/infrastructure modules.
- Backend prompt execution modules.
- Backend API modules.
- Frontend AI analysis panel if implemented.
- Tests.

## Implementation Order

1. Implement prompt version usage for AI analysis.
2. Build evidence pack selection.
3. Implement provider abstraction.
4. Implement AI analysis persistence.
5. Validate citations against artifacts.
6. Add insufficient-evidence behavior.
7. Add tests and validation.
8. Update docs and completion report.

## Technical Constraints

- AI output is explanatory, not authoritative.
- Prompt inputs and outputs are sensitive artifacts.
- Every factual claim must cite stored evidence or be marked uncertain.
- Regeneration creates a new analysis record.

## Data Contracts

Contracts: ai_analyses, prompt_versions, prompt_executions, artifacts, citations_json, insufficient-evidence status.

## Testing Strategy

- Unit tests: evidence pack selection, citation validation.
- Integration tests: analysis creation with mocked provider.
- Contract tests: AI analysis API response.
- Migration tests: not applicable.
- Failure-path tests: provider failure, insufficient evidence, invalid citation.
- Static analysis: yes.
- Linting: yes.
- Type checking: yes.

## Validation Commands

Use established backend/frontend commands. Provider calls must be mocked in automated tests unless explicitly configured.

## Acceptance Criteria

- AI analysis stores prompt version, input artifact, output artifact, model metadata, and citations.
- Invalid citations are rejected or marked uncertain.
- Insufficient evidence produces a first-class outcome.
- AI output cannot mutate labels, validation results, or metrics.
- Tests use mocked provider behavior.
- No future agent workflows are implemented.

## Definition of Done

- AI analysis deliverables complete.
- Tests and validation executed.
- Required docs and memory updated.
- Completion report produced.
- P13 remains unimplemented.

## Rollback and Recovery

Failed AI analyses are stored as failed records with sanitized errors. Prompt changes create new versions rather than mutating prior prompts.

## Risks

- Hallucinated explanations: mitigate with citation validation.
- Sensitive prompt leakage: mitigate with artifact access controls.
- Provider cost spikes: mitigate with mocked tests and cost tracking.

## Documentation Updates Required

Every phase must update:

- [../MASTER_IMPLEMENTATION_PLAN.md](../MASTER_IMPLEMENTATION_PLAN.md)
- [../../memory/current-status.md](../../memory/current-status.md)
- [../../memory/completed-features.md](../../memory/completed-features.md)
- [../../memory/next-task.md](../../memory/next-task.md)

Phase-specific updates:

- [../../04-backend/ai-engine.md](../../04-backend/ai-engine.md).
- [../../06-features/ai-debugger.md](../../06-features/ai-debugger.md).

## Completion Report Requirements

Use [../COMPLETION_REPORT_TEMPLATE.md](../COMPLETION_REPORT_TEMPLATE.md). Include citation and insufficient-evidence test results.

## Exit Criteria

P12 can move to `COMPLETE` when AI failure analysis is evidence-cited, auditable, and unable to mutate authoritative data.

## Next Phase Handoff

P13 can assume AI analysis exists and can be included in production hardening checks.
