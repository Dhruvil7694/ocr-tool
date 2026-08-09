# Completed Features

Application features and platform foundations implemented so far:

Completed planning work:

- Product vision.
- Product requirements.
- Roadmap.
- Clean architecture plan.
- Database schema design.
- Backend service design.
- Frontend screen and component inventory.
- Feature specifications.
- Markdown wireframes.
- Development process.
- Project milestones and implementation order.
- Independent architecture review hardening.
- ADRs for platform boundaries, extension model, and replay semantics.
- Research note for the Document AI observability wedge.
- Plugin architecture and replay/versioning documentation.
- Execution planning system under `docs/14-execution/`.
- AI working agreement for future implementation sessions.
- P01 Foundation application skeleton and execution baseline.
- P02 Core Domain framework-independent domain model and repository protocol baseline.
- P03 Database and Migrations persistence schema, frozen Alembic migration, indexes, constraints, lineage tables, version tables, jobs/outbox/audit structures, and domain mapping helpers.
- P04 Artifact Storage storage contracts, S3-compatible adapter, deterministic object keys, checksum validation, artifact catalog persistence, lineage operations, signed access boundary, and MinIO integration validation.
- P05 Jobs and Outbox SQL-backed idempotent job service, bounded retry and terminal failure handling, stale-running recovery, PostgreSQL `FOR UPDATE SKIP LOCKED` claim behavior, transactional outbox store, retryable dispatcher baseline, and Celery/Redis queue routing.
- P06 Canonical Trace Ingestion versioned trace API, trace schema endpoint, canonical trace validation, provider-independent normalization, idempotent replay detection, raw and normalized trace artifact retention, table-cell artifacts, artifact lineage, relational run/field/box/table projection, and `trace.ingested` outbox event emission.
- P07 Trace and Artifact Explorer project-scoped read API, cursor-paginated trace list, run/stage/field/box/table/artifact/lineage views, authorized signed artifact access, missing-artifact partial replay handling, and frontend `/projects/[projectId]/traces` explorer.
- P08 Evaluation Foundation deterministic validator DSL, built-in validators, project-scoped validator and validation APIs, validation result evidence persistence, metric-definition seed/lookup, run-level validator metrics, and Alembic migration `20260809_0003`.
- P09 Datasets and Ground Truth project-scoped dataset APIs, atomic frozen dataset versions, deterministic selection hashes, immutable document membership, draft and locked ground-truth set lifecycle, field-level ground-truth record import/upsert validation, page/document scope validation, coverage computation, and PostgreSQL lifecycle tests.
- P10 Experiments and Comparison experiment service/API, baseline/candidate pipeline selection, frozen dataset and locked ground-truth compatibility checks, deterministic idempotent evaluation-run shell manifests, aggregate metric comparison with explicit compatibility issues, field/table evidence diffs through evaluation items, and frontend `/projects/[projectId]/experiments` comparison route.
- P11 Replay and Regression exact captured-artifact replay service/API, replay completeness model, immutable source manifest/version resolution, artifact catalog integrity checks, deterministic P08 validator reuse, aggregate replay metrics, explicit metric-aware regression policy evaluation, evaluation item/metric read APIs, leaderboard eligibility rows, and PostgreSQL replay fixtures with zero skipped tests.
- P12 AI Failure Analysis project-scoped evidence-pack builder, provider-neutral analysis port, deterministic prompt-version integration, prompt input/output artifact catalog records, structured observed-vs-inferred analysis payloads, citation validation, insufficient-evidence outcome, idempotent AI-analysis creation, and P12 API endpoints with mocked-provider test coverage.
- P13 Production Hardening production settings validation, request correlation and safe error envelopes, request body limits, optional in-process rate limiting, configured database pool/timeouts, signed artifact audit logging, retention-aware replay partiality, Celery queue isolation/backpressure settings, hardened API/web Docker runtime defaults, production runbooks, and release-readiness validation gates.
- R01 Quality Gates remediation repository-wide Ruff formatting, repository-level mypy, frontend Prettier, backend tests, and frontend lint/typecheck/build gates restored without CI weakening, suppressions, migrations, new dependencies, or product behavior changes.

Completion scope note:

Documentation architecture, execution planning, planning readiness, the P01 runtime skeleton, the P02 core domain, the P03 persistence model, the P04 artifact storage layer, the P05 jobs/outbox foundation, the P06 external trace ingestion path, the P07 trace/artifact explorer, the P08 evaluation foundation, P09 datasets/ground truth, P10 experiments/comparison, P11 replay/regression foundation, P12 AI failure-analysis foundation, P13 production-hardening baseline, and R01 quality-gate remediation are complete. The product can now ingest provider-independent traces into retained artifacts and queryable run projections, inspect runs, extraction evidence, artifacts, lineage, and partial replay status, run deterministic validators with persisted evidence and run-level validation metrics, prepare reproducible benchmark inputs through frozen dataset versions and locked ground-truth sets, create experiment-scoped evaluation-run shells, compare compatible runs through metric and evidence diffs, replay retained evaluation evidence without provider calls, classify replay completeness including expired retained artifacts, recompute deterministic aggregate metrics, evaluate metric-aware regression policies, expose leaderboard eligibility data, create evidence-cited AI failure analyses that distinguish observed facts from inference and return insufficient evidence instead of fabricated diagnoses, and run with production-oriented configuration, request safety, audit, queue, Docker, and passing repository quality gates. Internal OCR execution, report exports, automatic release gates, concrete external AI provider calls, enterprise authentication, distributed rate limiting, hosted arbitrary plugins, and deployed monitoring dashboards remain post-MVP work.
