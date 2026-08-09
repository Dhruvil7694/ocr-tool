# Master Implementation Plan

## Project Metadata

- Project name: DocScope.
- Architecture version: ADR-0001 through ADR-0003 accepted; trace-first MVP with captured-artifact replay.
- Documentation version: 0.0.19 P13 completion baseline.
- Current milestone: M6 AI Analysis and Production Readiness.
- Current phase ID: P13.
- Current phase name: Production Hardening.
- Current phase status: COMPLETE.
- Active branch: main after final P13 handoff; P13 Production Hardening is complete. No post-MVP implementation phase is active.
- Last updated timestamp policy: update this file with the local date whenever phase status, blocker state, dependency state, or completion evidence changes.
- Overall implementation progress: 100 percent implementation complete; P01 through P13 contribute all 112 planned implementation points.
- Current blocker summary: No active blocker.
- Pre-implementation inspection: workspace root contained only `docs`; no application implementation existed outside documentation; P01 was the only `READY` phase before implementation.
- P01 completion evidence: backend, frontend, migration, worker, Docker Compose, Docker image build, health, and readiness validation passed on 2026-08-06. See [reports/P01_COMPLETION_REPORT.md](reports/P01_COMPLETION_REPORT.md).
- P02 completion evidence: domain invariants, lifecycle transitions, repository protocols, and import-boundary checks passed on 2026-08-07. See [reports/P02_COMPLETION_REPORT.md](reports/P02_COMPLETION_REPORT.md).
- P03 completion evidence: 41 documented persistence tables, indexes, constraints, mapping helpers, frozen migration snapshot, migration downgrade/re-upgrade, fresh-base upgrade, and backend validation passed on 2026-08-07. See [reports/P03_COMPLETION_REPORT.md](reports/P03_COMPLETION_REPORT.md).
- P04 completion evidence: S3-compatible artifact storage, deterministic object keys, signed access boundary, artifact catalog and lineage persistence, MinIO round-trip, and backend validation passed on 2026-08-07. See [reports/P04_COMPLETION_REPORT.md](reports/P04_COMPLETION_REPORT.md).
- P05 completion evidence: idempotent SQL-backed jobs, retry and stale-running recovery, PostgreSQL `FOR UPDATE SKIP LOCKED` claiming, transactional outbox persistence, bounded dispatch failure handling, Redis/Celery queue routing, and backend validation passed on 2026-08-08. See [reports/P05_COMPLETION_REPORT.md](reports/P05_COMPLETION_REPORT.md).
- P06 completion evidence: versioned canonical trace API, validation and normalization service, idempotent trace ingestion, raw/normalized trace artifacts, table-cell artifacts, relational run/field/box/table projections, lineage, transactional outbox event emission, and backend validation passed on 2026-08-08. See [reports/P06_COMPLETION_REPORT.md](reports/P06_COMPLETION_REPORT.md).
- P07 completion evidence: project-scoped read APIs, cursor-paginated trace list, run/stage/field/box/table/artifact/lineage views, authorized signed artifact access, partial replay handling, frontend trace explorer route, and backend/frontend validation passed on 2026-08-08. See [reports/P07_COMPLETION_REPORT.md](reports/P07_COMPLETION_REPORT.md).
- P08 completion evidence: deterministic validator DSL, seven built-in validators, project-scoped validation APIs, validation result persistence, metric-definition seed/lookup, run-level metric persistence, and backend validation passed on 2026-08-09. See [reports/P08_COMPLETION_REPORT.md](reports/P08_COMPLETION_REPORT.md).
- P09 completion evidence: logical datasets, atomic frozen dataset versions, deterministic membership hashes, draft and locked ground-truth sets, record import/upsert validation, coverage computation, P09 API endpoints, and backend validation passed on 2026-08-09. See [reports/P09_COMPLETION_REPORT.md](reports/P09_COMPLETION_REPORT.md).
- P10 completion evidence: experiment service/API, deterministic evaluation-run shell creation, exact version compatibility checks, aggregate metric comparison API, frontend experiment comparison route, and backend/frontend validation passed on 2026-08-09. See [reports/P10_COMPLETION_REPORT.md](reports/P10_COMPLETION_REPORT.md).
- P11 completion evidence: exact captured-artifact replay, replay completeness reporting, deterministic metric recomputation, metric-aware regression policy evaluation, leaderboard eligibility API, project-scoped SQL persistence using existing evaluation tables, and backend validation passed on 2026-08-09. See [reports/P11_COMPLETION_REPORT.md](reports/P11_COMPLETION_REPORT.md).
- P12 completion evidence: evidence-pack builder, provider-neutral AI analysis port, prompt-version integration, prompt input/output artifact records, grounded citation validation, insufficient-evidence behavior, AI analysis APIs, and backend validation passed on 2026-08-09. See [reports/P12_COMPLETION_REPORT.md](reports/P12_COMPLETION_REPORT.md).
- P13 completion evidence: production config validation, request correlation and safe error middleware, signed artifact audit logging, retention-aware replay partiality, queue isolation/backpressure config, hardened Docker runtime defaults, deployment/security/observability runbooks, and full backend/frontend validation passed on 2026-08-09. See [reports/P13_COMPLETION_REPORT.md](reports/P13_COMPLETION_REPORT.md).
- Milestone numbering note: M1 is Documentation and Product Foundation from [../09-project-management/milestones.md](../09-project-management/milestones.md). Implementation execution begins at M2 intentionally.

## Product Principles

- Trace-first: external canonical trace ingestion is the first integration path.
- Evaluation-first: deterministic evaluation, metrics, and benchmark reproducibility guide the product.
- Canonical data contracts: provider payloads are normalized into DocScope-owned contracts before use.
- Artifact lineage: source documents, rendered pages, traces, normalized outputs, fields, validations, metrics, AI outputs, and reports must be traceable.
- Reproducibility: replay uses retained artifacts and locked versions, not provider reruns.
- Versioned datasets and metrics: dataset versions, ground-truth sets, metric definitions, prompt versions, schema versions, plugin versions, and pipeline versions are explicit.
- Provider independence: DocScope must not become dependent on one OCR or VLM provider.
- Deterministic evaluation: release gates rely on deterministic validators and metrics.
- Evidence-based AI explanations: AI debugging must cite stored evidence.
- Insufficient-evidence behavior: AI must be allowed to say evidence is insufficient.
- No arbitrary hosted plugins in MVP: hosted customer plugins wait for sandboxing, signing, scanning, and allowlists.
- Clean Architecture dependency direction: Presentation -> Application -> Domain; Infrastructure implements interfaces and cannot define domain contracts.

## Execution Rules

- Never skip a phase dependency.
- Never implement future-phase functionality.
- Never silently change architecture.
- Never refactor completed phases without an ADR or approved change request.
- Never introduce a dependency without documenting why.
- Never change canonical contracts without migration and compatibility analysis.
- Every implementation must include relevant tests.
- Every phase must update project memory.
- Every phase must pass acceptance criteria before completion.
- Every blocker must be recorded.
- Every architectural deviation must be documented.
- Every phase completion must include a completion report.
- Every validation failure must be reported honestly.

## Milestones

### M2: Application Skeleton and Execution Baseline

- Objective: establish repository structure, tooling, health checks, and implementation guardrails without product feature depth.
- Included phases: P01.
- Entry criteria: execution plan approved; no application code exists.
- Exit criteria: skeleton, tooling, docs, and validation commands exist and pass.
- Product capability unlocked: future phases can add domain and persistence safely.

### M3: Core Platform and Persistence

- Objective: establish domain boundaries, schema contracts, migrations, artifact storage, jobs, and outbox.
- Included phases: P02, P03, P04, P05.
- Entry criteria: P01 complete.
- Exit criteria: domain contracts, migrations, storage abstractions, job model, and outbox are implemented and tested.
- Product capability unlocked: documents and traces can be persisted with lineage and durable async orchestration.

### M4: Trace Observability

- Objective: ingest canonical traces and expose runs, artifacts, fields, boxes, tables, and lineage for inspection.
- Included phases: P06, P07.
- Entry criteria: P02 through P05 complete.
- Exit criteria: canonical trace ingestion and trace/artifact explorer are implemented and tested.
- Product capability unlocked: DocScope can observe external Document AI pipelines.

### M5: Evaluation and Benchmarking

- Objective: implement deterministic validators, metric definitions, dataset versions, ground-truth sets, experiments, comparison, replay, and regression gates.
- Included phases: P08, P09, P10, P11.
- Entry criteria: P06 and P07 complete.
- Exit criteria: frozen benchmark workflows can compare pipeline versions reproducibly.
- Product capability unlocked: evaluation-first product loop is functional.

### M6: AI Analysis and Production Readiness

- Objective: add cited AI failure analysis after evidence exists, then harden security, observability, deployment, and retention behavior.
- Included phases: P12, P13.
- Entry criteria: P08 through P11 complete.
- Exit criteria: AI analysis and production hardening checks meet acceptance criteria.
- Product capability unlocked: production-readiness path for MVP.

## Structural Resolution

The requested `P08_EVALUATION_ENGINE` phase would conflict with existing architecture if interpreted as full evaluation before datasets and ground truth. The stable phase ID is preserved, but the phase scope is defined as evaluation foundation: validator DSL, deterministic validators, and metric-definition runtime. Dataset versions and ground-truth sets remain in P09, experiments in P10, and replay/regression in P11. This keeps dependencies acyclic and aligned with [../09-project-management/implementation-order.md](../09-project-management/implementation-order.md).

## Phase Registry

| Phase ID | Phase name | Milestone | Status | Dependencies | Primary deliverable | Risk level | Estimated complexity | Phase document |
|---|---|---|---|---|---|---|---|---|
| P01 | Foundation | M2 | COMPLETE | None | Application skeleton, tooling baseline, health checks, local docs | Medium | M | [P01_FOUNDATION.md](phases/P01_FOUNDATION.md) |
| P02 | Core Domain | M3 | COMPLETE | P01 | Domain contracts and Clean Architecture boundaries | High | L | [P02_CORE_DOMAIN.md](phases/P02_CORE_DOMAIN.md) |
| P03 | Database and Migrations | M3 | COMPLETE | P02 | Postgres schema and Alembic migration baseline | High | XL | [P03_DATABASE_AND_MIGRATIONS.md](phases/P03_DATABASE_AND_MIGRATIONS.md) |
| P04 | Artifact Storage | M3 | COMPLETE | P03 | Artifact catalog, storage abstraction, lineage primitives | High | L | [P04_ARTIFACT_STORAGE.md](phases/P04_ARTIFACT_STORAGE.md) |
| P05 | Jobs and Outbox | M3 | COMPLETE | P03, P04 | Celery job model, Redis queue wiring, durable outbox | High | L | [P05_JOBS_AND_OUTBOX.md](phases/P05_JOBS_AND_OUTBOX.md) |
| P06 | Canonical Trace Ingestion | M4 | COMPLETE | P02, P03, P04, P05 | Canonical trace API, idempotency, normalization | Critical | XL | [P06_CANONICAL_TRACE_INGESTION.md](phases/P06_CANONICAL_TRACE_INGESTION.md) |
| P07 | Trace and Artifact Explorer | M4 | COMPLETE | P06 | Viewer surfaces for runs, fields, boxes, tables, lineage | High | L | [P07_TRACE_AND_ARTIFACT_EXPLORER.md](phases/P07_TRACE_AND_ARTIFACT_EXPLORER.md) |
| P08 | Evaluation Foundation and Validator DSL | M5 | COMPLETE | P06 | Deterministic validators, metric definitions, validation results | High | L | [P08_EVALUATION_ENGINE.md](phases/P08_EVALUATION_ENGINE.md) |
| P09 | Datasets and Ground Truth | M5 | COMPLETE | P03, P08 | Dataset versions, ground-truth sets, annotation contracts | High | L | [P09_DATASETS_AND_GROUND_TRUTH.md](phases/P09_DATASETS_AND_GROUND_TRUTH.md) |
| P10 | Experiments and Comparison | M5 | COMPLETE | P07, P08, P09 | Experiments and pipeline comparison workflow | High | L | [P10_EXPERIMENTS_AND_COMPARISON.md](phases/P10_EXPERIMENTS_AND_COMPARISON.md) |
| P11 | Replay and Regression | M5 | COMPLETE | P10 | Evaluation replay, regression gates, leaderboard basis | Critical | XL | [P11_REPLAY_AND_REGRESSION.md](phases/P11_REPLAY_AND_REGRESSION.md) |
| P12 | AI Failure Analysis | M6 | COMPLETE | P07, P11 | Evidence-cited AI analysis with insufficient-evidence behavior | High | L | [P12_AI_FAILURE_ANALYSIS.md](phases/P12_AI_FAILURE_ANALYSIS.md) |
| P13 | Production Hardening | M6 | COMPLETE | P11, P12 | Security, observability, deployment, retention hardening | Critical | XL | [P13_PRODUCTION_HARDENING.md](phases/P13_PRODUCTION_HARDENING.md) |

## Dependency Graph

```mermaid
graph TD
  P01["P01 Foundation"] --> P02["P02 Core Domain"]
  P02 --> P03["P03 Database and Migrations"]
  P03 --> P04["P04 Artifact Storage"]
  P03 --> P05["P05 Jobs and Outbox"]
  P04 --> P05
  P02 --> P06["P06 Canonical Trace Ingestion"]
  P03 --> P06
  P04 --> P06
  P05 --> P06
  P06 --> P07["P07 Trace and Artifact Explorer"]
  P06 --> P08["P08 Evaluation Foundation and Validator DSL"]
  P03 --> P09["P09 Datasets and Ground Truth"]
  P08 --> P09
  P07 --> P10["P10 Experiments and Comparison"]
  P08 --> P10
  P09 --> P10
  P10 --> P11["P11 Replay and Regression"]
  P07 --> P12["P12 AI Failure Analysis"]
  P11 --> P12
  P11 --> P13["P13 Production Hardening"]
  P12 --> P13
```

## Progress Rules

Overall implementation progress is weighted by phase complexity:

- M complexity: 5 points.
- L complexity: 8 points.
- XL complexity: 13 points.

Total planned implementation weight: 112 points. A phase contributes weight only when `COMPLETE`. `IN_REVIEW` contributes no completion weight, but may be reported separately as review progress. Documentation-only planning work does not count as product implementation progress.

## Current Execution Pointer

- Exact current phase: P13 Production Hardening.
- Exact next action: perform a whole-system release-readiness review when explicitly requested. Do not begin post-MVP implementation without a new approved planning cycle.
- Exact phase document Codex must read: [phases/P13_PRODUCTION_HARDENING.md](phases/P13_PRODUCTION_HARDENING.md).
- Files that must be updated when work completes:
  - [MASTER_IMPLEMENTATION_PLAN.md](MASTER_IMPLEMENTATION_PLAN.md)
  - [../memory/current-status.md](../memory/current-status.md)
  - [../memory/completed-features.md](../memory/completed-features.md)
  - [../memory/next-task.md](../memory/next-task.md)
  - The completed phase document.
  - A phase completion report based on [COMPLETION_REPORT_TEMPLATE.md](COMPLETION_REPORT_TEMPLATE.md).
