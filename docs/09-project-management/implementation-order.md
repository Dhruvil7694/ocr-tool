# Implementation Order

## Ordered Plan

1. Confirm stack and create application skeleton.
2. Add database migrations for identity, projects, documents, pages, artifacts, lineage, versions, jobs, and outbox events.
3. Implement project shell, authorization boundaries, audit logging, and API-key scopes.
4. Implement document upload, artifact catalog, page rendering, and lineage recording.
5. Build document viewer shell from retained artifacts.
6. Implement prompt versions, schema versions, pipeline versions, plugin metadata, and metric definitions.
7. Implement canonical trace ingestion API and trace schema documentation endpoint.
8. Store OCR/VLM runs, extracted fields, boxes, tables, normalized artifacts, and lineage.
9. Add viewer overlays, run inspector, and artifact lineage panel.
10. Implement validator DSL and built-in deterministic validators.
11. Implement datasets, dataset versions, annotation workflow, ground-truth sets, and lock semantics.
12. Add validation result UI and comments.
13. Implement experiments, evaluation runs, metric computation, and evaluation replay.
14. Build OCR/VLM comparison UI.
15. Add regression gates and leaderboard.
16. Build reports and exports.
17. Add AI debugger with cited evidence and insufficient-evidence handling.
18. Add trusted plugin worker support after core trace/evaluation flows are stable.
19. Harden security, deployment, observability, and retention policy behavior.

## Dependency Notes

Viewer overlays depend on page rendering and normalized bounding boxes. Evaluation depends on immutable OCR/VLM runs, frozen dataset versions, locked ground-truth sets, validators, plugin versions, prompt versions, schema versions, and metric definitions. AI debugger depends on stored evidence, prompt versions, and validation results. Internal OCR/VLM execution depends on plugin security and is intentionally later than trace ingestion.
