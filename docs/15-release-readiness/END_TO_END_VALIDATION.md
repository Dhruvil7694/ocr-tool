# End-to-End Validation

## Scenario

Synthetic release-readiness journey for a single invoice-like document.

Goal: exercise the integrated MVP from trace ingestion through explorer, validation, dataset/ground truth, experiment comparison, replay/regression, and AI analysis.

## Setup

Environment:

- Local Postgres, Redis, and MinIO were already running through Docker Compose and reported healthy.
- API was exercised in-process through FastAPI `TestClient` using `Settings(environment="local")`.
- Synthetic IDs used the `rr_*` prefix.

Direct bootstrap was required because no public API exists for:

- user creation
- organization creation
- project creation
- document/page bootstrap
- schema version creation
- pipeline version creation
- source artifact catalog bootstrap

Direct persistence mutation was also required to mark experiment evaluation-run shells as succeeded and attach evaluation items/metrics because no public workflow currently executes those shells.

## Commands

Validation commands relevant to this journey:

```powershell
.\.venv\Scripts\python -m alembic -c infra/migrations/alembic.ini current
.\.venv\Scripts\python -m pytest apps/api/tests -q -rs
```

The journey itself was executed with an inline Python script using:

```powershell
@'
# FastAPI TestClient + SQLAlchemy synthetic journey
'@ | .\.venv\Scripts\python -
```

## Synthetic Data

Seeded prerequisite records:

- organization: `rr_org`
- project: `rr_project`
- user: `rr_user`
- document: `rr_document`
- page: `rr_page_1`
- source artifact: `rr_artifact_source`
- baseline pipeline version: `rr_pipeline_base`
- candidate pipeline version: `rr_pipeline_candidate`
- schema version: `rr_schema_v1`

Trace payload:

- trace: `rr_trace_1`
- run: `rr_run_trace`
- stage: `rr_stage_ocr`
- field: `invoice_number = INV-001`
- one bounding box
- one table with one synthetic cell

## API Path Exercised

- `GET /healthz`
- `GET /readyz`
- `POST /api/v1/projects/rr_project/traces`
- `GET /api/v1/projects/rr_project/traces`
- `GET /api/v1/projects/rr_project/runs/rr_run_trace`
- `GET /api/v1/projects/rr_project/artifacts/{artifact_id}`
- `POST /api/v1/projects/rr_project/validators`
- `POST /api/v1/projects/rr_project/runs/rr_run_trace/validation-runs`
- `GET /api/v1/projects/rr_project/runs/rr_run_trace/validation-results`
- `GET /api/v1/projects/rr_project/metric-definitions`
- `POST /api/v1/projects/rr_project/datasets`
- `POST /api/v1/datasets/{dataset_id}/versions`
- `POST /api/v1/dataset-versions/{dataset_version_id}/ground-truth-sets`
- `PUT /api/v1/ground-truth-sets/{ground_truth_set_id}/records`
- `POST /api/v1/ground-truth-sets/{ground_truth_set_id}/lock`
- `POST /api/v1/projects/rr_project/experiments`
- `POST /api/v1/experiments/{experiment_id}/runs?project_id=rr_project`
- `POST /api/v1/projects/rr_project/experiment-comparisons`
- `GET /api/v1/evaluations/{evaluation_run_id}/replay-eligibility?project_id=rr_project`
- `POST /api/v1/evaluations/{evaluation_run_id}/replay?project_id=rr_project`
- `POST /api/v1/projects/rr_project/regression-comparisons`
- `POST /api/v1/runs/rr_run_trace/ai-analyses?project_id=rr_project`
- `GET /api/v1/ai-analyses/{analysis_id}?project_id=rr_project`

## Subsystems Reached

- Runtime hardening and readiness
- Database
- Redis readiness
- S3-compatible object storage readiness
- Trace ingestion
- Artifact catalog and lineage
- Trace explorer reads
- Deterministic validators
- Metric definitions and metrics
- Dataset versions
- Ground-truth records and locking
- Experiment records and evaluation-run records
- Experiment comparison
- Replay eligibility and replay execution
- Regression policy comparison
- AI analysis persistence and citation payloads

## Expected Result

The synthetic journey should complete through public API calls after minimal prerequisite bootstrap, and all synthetic records should be removed afterward.

## Actual Result

The API journey completed with these observed results:

```json
{
  "health": {
    "status": "ok",
    "service": "docscope-api",
    "environment": "local"
  },
  "readyz": {
    "status_code": 200,
    "body": {
      "status": "ready",
      "checks": {
        "configuration": true,
        "database": true,
        "redis": true,
        "object_storage": true,
        "ai_provider": true
      }
    }
  },
  "trace_ingest": {
    "trace_id": "rr_trace_1",
    "run_id": "rr_run_trace",
    "project_id": "rr_project",
    "document_id": "rr_document",
    "raw_artifact_id": "trace_raw_581699d440cf5bec116f5e5a",
    "normalized_artifact_id": "trace_normalized_0e4c18b53ac3d85447e48e67",
    "idempotent_replay": false
  },
  "trace_list_count": 1,
  "trace_detail": {
    "stages": 1,
    "fields": 1,
    "artifacts": 3,
    "lineage_edges": 3
  },
  "artifact_detail_id": "trace_normalized_0e4c18b53ac3d85447e48e67",
  "validation": {
    "result_count": 2,
    "statuses": [
      "failed",
      "passed"
    ],
    "metric_count": 2
  },
  "dataset": {
    "dataset_version_id": "dataset_version_dd5035fc6b1c46eeb0d87788",
    "ground_truth_status": "locked"
  },
  "experiment_compare": {
    "status": "comparable",
    "metric_comparisons": 1
  },
  "replay": {
    "eligibility": "replayable",
    "mode": "exact_replay",
    "regression_findings": 1
  },
  "ai_analysis": {
    "status": "failed",
    "provider": "docscope",
    "citations": 1,
    "first_citation": "ocr_run:rr_run_trace"
  },
  "cleanup_remaining_org_rows": 0
}
```

## Failures And Caveats

- The workflow cannot start from an empty product through public APIs because project/document/schema/pipeline/source-artifact bootstrap is missing.
- Experiment evaluation-run execution is incomplete as a public workflow. Direct SQL was required to mark runs succeeded and attach items/metrics.
- AI analysis returned `failed` because the default runtime provider is unavailable. The response remained structured and cited evidence, but it was not a useful diagnosis.
- The first cleanup attempt exposed cyclic FK cleanup complexity between `ocr_runs` and `artifacts`; final cleanup nulled cyclic references and verified zero remaining synthetic org rows.

## Cleanup

All `rr_*` synthetic rows were removed. Verification result:

```text
cleanup_remaining_org_rows = 0
```

