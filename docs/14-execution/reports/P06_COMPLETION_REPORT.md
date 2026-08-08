# P06 Completion Report

## Phase ID

`P06`

## Final Status

`COMPLETE`

## Summary

P06 implemented canonical trace ingestion for external OCR/VLM pipelines. The backend now exposes a versioned trace ingestion endpoint and schema endpoint, validates provider-independent trace structure, enforces idempotency, stores raw and normalized trace artifacts, persists run/field/box/table projections, records artifact lineage, and emits a transactional outbox event.

P06 did not implement P07 explorer read APIs/UI, P08 evaluation, internal OCR/VLM execution, prompt execution, provider adapters, authentication, or production security hardening.

## Files Created

- `apps/api/docscope_api/api/__init__.py`
- `apps/api/docscope_api/api/traces.py`
- `apps/api/docscope_api/application/traces.py`
- `apps/api/docscope_api/infrastructure/database/traces.py`
- `apps/api/tests/traces/test_trace_api.py`
- `apps/api/tests/traces/test_trace_ingestion_integration.py`
- `apps/api/tests/traces/test_trace_ingestion_service.py`
- `docs/14-execution/reports/P06_COMPLETION_REPORT.md`

## Files Modified

- `apps/api/docscope_api/application/artifacts.py`
- `apps/api/docscope_api/main.py`
- `docs/04-backend/api-spec.md`
- `docs/04-backend/ocr-engine.md`
- `docs/14-execution/MASTER_IMPLEMENTATION_PLAN.md`
- `docs/14-execution/phases/P06_CANONICAL_TRACE_INGESTION.md`
- `docs/14-execution/phases/P07_TRACE_AND_ARTIFACT_EXPLORER.md`
- `docs/memory/completed-features.md`
- `docs/memory/current-status.md`
- `docs/memory/next-task.md`
- `docs/memory/project-context.md`

## Migrations Created

None. P06 intentionally uses the existing P03 tables: `ocr_runs`, `artifacts`, `artifact_lineage`, `bounding_boxes`, `extracted_fields`, `tables`, and `outbox_events`.

## Tests Added

- `apps/api/tests/traces/test_trace_api.py`
- `apps/api/tests/traces/test_trace_ingestion_integration.py`
- `apps/api/tests/traces/test_trace_ingestion_service.py`

## Tests Executed

- `.\.venv\Scripts\python -m ruff format apps/api infra/migrations`
- `.\.venv\Scripts\python -m ruff check apps/api infra/migrations`
- `.\.venv\Scripts\python -m mypy apps/api`
- `$env:DOCSCOPE_DATABASE_URL='postgresql+psycopg://docscope:docscope@localhost:15432/docscope?connect_timeout=2'; .\.venv\Scripts\python -m pytest apps/api/tests/traces -q -rs`
- `$env:DOCSCOPE_DATABASE_URL='postgresql+psycopg://docscope:docscope@localhost:15432/docscope?connect_timeout=2'; .\.venv\Scripts\python -m pytest apps/api/tests -q -rs`
- `.\.venv\Scripts\python -m alembic -c infra/migrations/alembic.ini heads`
- `$env:DOCSCOPE_DATABASE_URL='postgresql+psycopg://docscope:docscope@localhost:15432/docscope?connect_timeout=2'; .\.venv\Scripts\python -m alembic -c infra/migrations/alembic.ini current`
- `.\.venv\Scripts\python -m celery -A docscope_api.worker:celery_app report`
- `docker compose config --quiet`

## Test Results

- Ruff format: passed.
- Ruff lint: all checks passed.
- Mypy: no issues in 54 source files.
- Focused P06 trace tests: 12 passed, 0 skipped, 2 existing Starlette deprecation warnings.
- Full backend tests: 97 passed, 0 skipped, 2 existing Starlette deprecation warnings.
- Alembic heads: `20260807_0002 (head)`.
- Alembic current: `20260807_0002 (head)`.
- Celery report: app loads with default queue `foundation` and routes `docscope.jobs.* -> jobs`, `docscope.outbox.* -> outbox`.
- Docker Compose config: passed with the known local Docker config permission warning.

## Validation Commands

All required P06 backend static-analysis, contract-test, integration-test, migration, worker-load, and Compose validation commands passed.

## Architecture Deviations

None. P06 preserved the approved trace-first architecture. Canonical trace contracts live in the application layer, domain identifiers and value objects remain framework-independent, infrastructure implements the SQL persistence adapter, and raw provider details are retained in artifacts rather than leaking provider SDK objects into domain contracts.

## Dependencies Added

None.

## Security Considerations

Trace payload validation rejects unknown top-level request fields through Pydantic models and rejects invalid schema versions, malformed DAGs, invalid references, mismatched project scope, partial failure evidence, and idempotency conflicts.

Authentication and project-scoped API key enforcement remain future production-hardening work. The P06 endpoint follows the existing P01 skeleton security posture and must not be production-exposed without the later authentication/authorization phase.

## Known Limitations

- P06 stores stage DAG details inside retained raw and normalized trace artifacts; it does not add a separate relational `trace_stages` table.
- P06 provides ingestion and persistence only. P07 must add read APIs and UI for run, artifact, field, box, table, lineage, and replay inspection.
- P06 emits `trace.ingested` into the transactional outbox but does not add downstream event consumers.
- P06 does not execute OCR/VLM providers, adapters, prompts, validators, or evaluation jobs.

## Blockers

None.

## Documentation Updated

- `docs/04-backend/api-spec.md`
- `docs/04-backend/ocr-engine.md`
- `docs/14-execution/MASTER_IMPLEMENTATION_PLAN.md`
- `docs/14-execution/phases/P06_CANONICAL_TRACE_INGESTION.md`
- `docs/14-execution/phases/P07_TRACE_AND_ARTIFACT_EXPLORER.md`
- `docs/memory/completed-features.md`
- `docs/memory/current-status.md`
- `docs/memory/next-task.md`
- `docs/memory/project-context.md`

## Acceptance Criteria Evidence

- Valid canonical trace payload creates exactly one run with raw and normalized artifacts: covered by PostgreSQL integration test `test_trace_ingestion_persists_run_artifacts_lineage_outbox_and_idempotency`.
- Invalid payload returns documented error format and creates no partial run: covered by API validation tests and PostgreSQL rollback test `test_invalid_artifact_reference_rolls_back_without_partial_run`.
- Repeated idempotent request returns the same resource: covered by unit and PostgreSQL integration tests.
- Same idempotency key with different body returns conflict: covered by unit and API tests returning `IDEMPOTENCY_CONFLICT`.
- Persisted fields, boxes, tables, and artifacts can be queried through repositories: covered by SQL projection assertions in the PostgreSQL integration test.
- Lineage connects normalized trace to raw trace and related artifacts: covered by artifact lineage count and artifact persistence assertions.
- No provider execution exists: self-review found no OCR/VLM provider execution code, no adapter tasks, and no future-phase worker implementation.

## Definition-of-Done Checklist

- [x] Engineering deliverables complete.
- [x] Relevant tests added.
- [x] Relevant validation commands executed.
- [x] Required documentation updated.
- [x] Memory files updated.
- [x] Completion report finalized.
- [x] Next phase left unimplemented.

## Next Phase Readiness

P07 may move to `READY` because P06 now provides persisted trace data, retained artifacts, relational run projections, and lineage needed by explorer read APIs and UI. P08 remains `PLANNED` to preserve ordered execution and avoid two simultaneous ready phases.

## Recommended Next Action

Perform the P06 Git handoff.
