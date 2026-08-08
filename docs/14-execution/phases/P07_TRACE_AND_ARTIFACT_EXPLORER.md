# P07 Trace and Artifact Explorer

## Phase Metadata

- Phase ID: P07.
- Phase name: Trace and Artifact Explorer.
- Milestone: M4 Trace Observability.
- Status: COMPLETE.
- Owner: Principal Engineer / Codex implementation agent.
- Dependencies: P06.
- Risk level: High.
- Estimated complexity: L.
- Architecture references: [../../05-frontend/ui-overview.md](../../05-frontend/ui-overview.md), [../../05-frontend/routing.md](../../05-frontend/routing.md), [../../06-features/document-viewer.md](../../06-features/document-viewer.md), [../../06-features/ocr-comparison.md](../../06-features/ocr-comparison.md).
- ADR references: [../../11-adr/0001-platform-boundaries.md](../../11-adr/0001-platform-boundaries.md), [../../11-adr/0003-replay-semantics.md](../../11-adr/0003-replay-semantics.md).

## Objective

Expose ingested traces, artifacts, fields, boxes, tables, run metadata, and artifact lineage through read APIs and a focused viewer/explorer UI.

## Why This Phase Exists

Trace ingestion only proves value when users can inspect evidence. This phase follows P06 because it needs real normalized trace data.

## Scope

- Read endpoints for runs, fields, boxes, tables, artifacts, lineage, and replay view data.
- Document/run viewer shell for ingested trace evidence.
- Bounding-box and artifact-lineage inspection.
- Run status and sanitized error display.
- Viewer tests for query state and evidence navigation.

## Out of Scope

- New ingestion behavior.
- Evaluation workflows.
- Dataset annotation.
- OCR provider execution.
- AI debugger.
- Report generation.

## Forbidden Work

- No mutation endpoints except comments if already approved by scope; default is read-only explorer.
- No evaluation metrics.
- No AI-generated summaries.
- No provider integrations.
- No arbitrary raw artifact exposure without authorization.
- No custom plugin UI.

## Preconditions

- P06 is `COMPLETE`.
- Trace fixture data exists through ingestion tests or safe seed data.
- Artifact access authorization boundary exists.

## Deliverables

- Read APIs for run detail, fields, boxes, tables, artifacts, and lineage.
- Frontend routes/components for trace and artifact exploration.
- Evidence navigation from list to page/box/artifact.
- Tests for authorized access and missing artifact behavior.

## Files and Areas Expected to Change

- Backend read API modules.
- Frontend app/routes/components.
- Frontend state/query modules.
- Backend and frontend tests.
- UI docs if route names change.

## Implementation Order

1. Add read API queries for trace artifacts.
2. Add authorized artifact access flow.
3. Build viewer/explorer route.
4. Add field/box/table panels.
5. Add lineage panel.
6. Add tests for access and rendering states.
7. Update docs and completion report.

## Technical Constraints

- Viewer must read canonical normalized artifacts, not raw provider payloads by default.
- Artifact download URLs require authorization.
- URL state should preserve document/run/page context.
- UI must show missing retained artifacts as partial replay, not blank success.

## Data Contracts

Contracts: run detail, fields, boxes, tables, artifact metadata, lineage graph, replay-view response.

## Testing Strategy

- Unit tests: UI state helpers, lineage formatting.
- Integration tests: read APIs with tenant scope.
- Contract tests: read response shapes.
- Migration tests: not applicable.
- Failure-path tests: unauthorized artifact, missing artifact, run not found.
- Static analysis: yes.
- Linting: yes.
- Type checking: yes.

## Validation Commands

Use backend and frontend validation commands established in P01.

## Acceptance Criteria

- User can inspect a previously ingested run without mutating it.
- Fields, boxes, tables, and artifacts are linked to the correct run/page context.
- Artifact lineage is visible through API and UI.
- Unauthorized access to artifacts is rejected.
- Missing artifacts are shown as partial replay state.
- No evaluation or AI behavior is implemented.

## Definition of Done

- Explorer deliverables complete.
- Backend/frontend tests and validation executed.
- Required docs and memory updated.
- Completion report produced.
- P10 and P12 remain unimplemented.

## Completion Evidence

- Project-scoped P07 read endpoints exist for traces, run detail, stages, fields, boxes, tables, artifacts, run lineage, artifact lineage, and signed artifact access.
- Explorer service reads normalized trace artifacts for replay/stage context and reports partial replay when retained normalized artifacts are missing or unavailable.
- Artifact metadata responses exclude storage locators; object access is isolated behind the authorized signed URL endpoint.
- Frontend route `/projects/[projectId]/traces` provides trace list filtering, cursor loading, run detail, stage selection, extraction panels, lineage inspection, artifact inspector, and URL state for `runId`, `stageId`, and `artifactId`.
- Backend validation passed: ruff format/check, mypy, P07 explorer tests, and full API test suite.
- Frontend validation passed: lint, Prettier check, typecheck, and Next production build.

## Rollback and Recovery

Explorer changes can be reverted without changing ingestion data. If read API contracts are wrong, add compatibility adapters or versioned fixes.

## Risks

- UI drift from artifact model: mitigate with contract tests.
- Unauthorized raw data exposure: mitigate with access tests.
- Large page rendering performance: mitigate with lazy loading.

## Documentation Updates Required

Every phase must update:

- [../MASTER_IMPLEMENTATION_PLAN.md](../MASTER_IMPLEMENTATION_PLAN.md)
- [../../memory/current-status.md](../../memory/current-status.md)
- [../../memory/completed-features.md](../../memory/completed-features.md)
- [../../memory/next-task.md](../../memory/next-task.md)

Phase-specific updates:

- [../../05-frontend/routing.md](../../05-frontend/routing.md) if routes change.
- [../../06-features/document-viewer.md](../../06-features/document-viewer.md) if viewer behavior changes.

## Completion Report Requirements

Use [../COMPLETION_REPORT_TEMPLATE.md](../COMPLETION_REPORT_TEMPLATE.md). Include API/UI evidence and authorization test evidence.

## Exit Criteria

P07 can move to `COMPLETE` when ingested trace evidence can be inspected with lineage and access controls.

## Next Phase Handoff

P10 can assume run and artifact views exist for comparison. P12 can assume evidence navigation exists for AI citations.
