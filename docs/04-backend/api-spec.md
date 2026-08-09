# API Specification

## API Style

DocScope exposes a JSON REST API for product workflows and a trace-ingestion API for external pipelines. REST is the implementation contract for MVP; GraphQL is intentionally deferred until dashboard query patterns prove that REST is insufficient.

All production endpoints are versioned under `/api/v1`. Unversioned routes are reserved for health checks and static assets.

## Authentication

All endpoints require an authenticated user or scoped API key. Trace ingestion can use project-scoped API keys with limited permissions.

Authorization is checked at organization and project scope for every request. API keys can never access user-management endpoints.

## Pagination, Filtering, and Sorting

List endpoints use cursor pagination:

- Request: `?limit=50&cursor=opaque_cursor`.
- Response: `items`, `nextCursor`, and `hasMore`.

Filtering uses explicit query parameters for common filters and rejects unknown filters. Sorting uses `sort=created_at:desc` style values. Offset pagination is not allowed for large operational tables.

## Core Endpoints

### Projects

- `GET /api/v1/projects`: list accessible projects.
- `POST /api/v1/projects`: create project.
- `GET /api/v1/projects/{projectId}`: project detail.
- `PATCH /api/v1/projects/{projectId}`: update project.
- `POST /api/v1/projects/{projectId}/archive`: archive project.
- `GET /api/v1/projects/{projectId}/api-keys`: list API keys.
- `POST /api/v1/projects/{projectId}/api-keys`: create scoped API key.
- `POST /api/v1/api-keys/{apiKeyId}/revoke`: revoke API key.

### Documents

- `POST /api/v1/projects/{projectId}/documents/uploads`: create direct-upload target.
- `POST /api/v1/projects/{projectId}/documents`: create document from uploaded artifact.
- `GET /api/v1/projects/{projectId}/documents`: list documents.
- `GET /api/v1/documents/{documentId}`: document detail.
- `GET /api/v1/documents/{documentId}/pages`: list pages.
- `GET /api/v1/documents/{documentId}/pages/{pageNumber}`: page metadata.
- `GET /api/v1/projects/{projectId}/artifacts/{artifactId}/download-url`: authorized short-lived download URL.

### Traces and OCR Runs

- `POST /api/v1/projects/{projectId}/traces`: ingest external run trace.
- `GET /api/v1/projects/{projectId}/trace-schema`: canonical trace schema and examples.
- `GET /api/v1/projects/{projectId}/traces`: cursor-paginated run list.
- `GET /api/v1/projects/{projectId}/runs/{runId}`: run detail.
- `GET /api/v1/projects/{projectId}/runs/{runId}/stages`: run stage list.
- `GET /api/v1/projects/{projectId}/runs/{runId}/stages/{stageId}`: stage detail.
- `GET /api/v1/projects/{projectId}/runs/{runId}/fields`: extracted fields.
- `GET /api/v1/projects/{projectId}/runs/{runId}/boxes`: bounding boxes.
- `GET /api/v1/projects/{projectId}/runs/{runId}/tables`: extracted tables.
- `GET /api/v1/projects/{projectId}/runs/{runId}/artifacts`: run artifacts.
- `GET /api/v1/projects/{projectId}/runs/{runId}/lineage`: artifact and processing lineage.
- `GET /api/v1/projects/{projectId}/artifacts/{artifactId}`: artifact metadata detail.
- `GET /api/v1/projects/{projectId}/artifacts/{artifactId}/lineage`: artifact lineage.

#### P06 Trace Ingestion Contract

`POST /api/v1/projects/{projectId}/traces` accepts canonical trace schema version `1` and requires `Idempotency-Key`. The path `projectId` must match `project_id` in the payload.

Required trace identity fields are `trace_id`, `execution_id`, `organization_id`, `project_id`, `document_id`, `pipeline`, `status`, `started_at`, `finished_at`, and at least one stage. Accepted terminal run statuses are `succeeded`, `failed`, and `canceled`; failed runs must include error evidence.

Stages form a deterministic DAG. Stage IDs and order values must be unique, parents must exist, self-parent edges are invalid, and cycles are rejected. Built-in stage types include preprocessing, OCR, layout, table extraction, chunking, VLM inference, field extraction, validation, and custom extension stages. Custom stages must declare an extension type in metadata.

Referenced document, page, artifact, pipeline, prompt, schema, and plugin IDs must already exist in the relevant project scope when supplied. Raw provider payloads and normalized DocScope traces are retained as artifacts. Table cell JSON is retained as a separate artifact when table cells are present. Artifact lineage connects referenced source artifacts to the raw trace, the raw trace to the normalized trace, and the normalized trace to table-cell artifacts.

Successful creation returns `201` with trace/run/artifact IDs. A repeated request with the same idempotency key and canonical body returns `200` with the same run. A reused idempotency key or execution identity with a different body returns `409 IDEMPOTENCY_CONFLICT`. Validation failures return the documented error envelope and must not create a partial run.

#### P07 Trace Explorer Contract

P07 trace explorer endpoints are read-only and project scoped. The list endpoint supports `limit`, `cursor`, `status`, `document_id`, `pipeline_version_id`, `provider`, `execution_id`, `started_from`, and `started_to`. Responses use cursor pagination with `items`, `nextCursor`, and `hasMore`.

Run detail returns run summary, pipeline identity, replay status, stages, artifacts, fields, boxes, tables, lineage, warnings, errors, and metadata. It reads the normalized DocScope trace artifact for stage and replay context; raw provider payloads are not exposed by default. Missing or unreadable retained normalized artifacts return a partial replay status instead of a blank success state.

Artifact detail returns sanitized catalog metadata and lineage only. Storage locators and object keys are never returned. Short-lived artifact access is available only through the authorized `download-url` endpoint.

### Versions and Extensions

- `GET /api/v1/projects/{projectId}/pipeline-versions`: list pipeline versions.
- `POST /api/v1/projects/{projectId}/pipeline-versions`: create immutable pipeline version.
- `GET /api/v1/projects/{projectId}/prompt-versions`: list prompt versions.
- `POST /api/v1/projects/{projectId}/prompt-versions`: create immutable prompt version.
- `GET /api/v1/projects/{projectId}/schema-versions`: list extraction schema versions.
- `POST /api/v1/projects/{projectId}/schema-versions`: create immutable schema version.
- `GET /api/v1/projects/{projectId}/plugins`: list enabled plugin packages and versions.
- `POST /api/v1/projects/{projectId}/plugins`: register trusted plugin version.

### Validators

- `GET /api/v1/projects/{projectId}/validators`: list validators.
- `POST /api/v1/projects/{projectId}/validators`: create deterministic built-in validator.
- `GET /api/v1/projects/{projectId}/metric-definitions`: list or seed P08 validation metric definitions.
- `POST /api/v1/projects/{projectId}/runs/{runId}/validation-runs`: synchronously run enabled validators for an ingested run.
- `GET /api/v1/projects/{projectId}/runs/{runId}/validation-results`: list validation results.

P08 supports deterministic built-ins only: `required_field`, `regex`, `date`, `currency`, `subtotal`, `duplicate`, and `integrity`. Invalid validator config returns `422 VALIDATION_FAILED`. Missing projects or runs return `404 NOT_FOUND`. P08 does not implement validator update, asynchronous validation jobs, model-assisted validators, customer plugin execution, datasets, experiments, replay gates, or leaderboards.

### Datasets and Ground Truth

- `GET /api/v1/projects/{projectId}/datasets`: list datasets.
- `POST /api/v1/projects/{projectId}/datasets`: create dataset.
- `GET /api/v1/datasets/{datasetId}/versions`: list frozen dataset versions.
- `POST /api/v1/datasets/{datasetId}/versions`: create and freeze dataset version.
- `GET /api/v1/dataset-versions/{datasetVersionId}`: dataset version detail and coverage.
- `GET /api/v1/dataset-versions/{datasetVersionId}/documents`: list version documents.
- `GET /api/v1/dataset-versions/{datasetVersionId}/ground-truth-sets`: list ground-truth sets.
- `POST /api/v1/dataset-versions/{datasetVersionId}/ground-truth-sets`: create ground-truth set.
- `PUT /api/v1/ground-truth-sets/{groundTruthSetId}/records`: upsert labels while draft.
- `POST /api/v1/ground-truth-sets/{groundTruthSetId}/lock`: lock labels.

P09 implements these endpoints with project-scoped SQL persistence. Dataset-version creation is atomic: the request creates an already-frozen version from explicit `document_ids`; there is no draft membership API. Repeating the same `dataset_id`, `version_key`, sorted document membership, and canonical selection rule returns the existing dataset version. Reusing the same `version_key` with different membership returns `409 CONFLICT`.

Ground-truth set creation requires a frozen dataset version and schema version in the same project. Record imports are allowed only while the set is `draft`; locked sets return `409 IMMUTABLE_RESOURCE` on mutation attempts. Record imports reject documents outside the dataset version, page references outside the labeled document, invalid value types, invalid bounding boxes, and duplicate `document_id` plus `field_key` pairs in one payload.

### Experiments

- `GET /api/v1/projects/{projectId}/experiments`: list experiments.
- `POST /api/v1/projects/{projectId}/experiments`: create experiment.
- `GET /api/v1/experiments/{experimentId}`: experiment detail.
- `GET /api/v1/experiments/{experimentId}/runs?project_id={projectId}`: list evaluation runs for an experiment.
- `POST /api/v1/experiments/{experimentId}/runs?project_id={projectId}`: create an idempotent queued evaluation-run shell for selected experiment pipeline versions.
- `POST /api/v1/projects/{projectId}/experiment-comparisons`: compare two evaluation runs by exact dataset version, ground-truth set, metric-definition versions, metric config, aggregate metrics, and field/table evidence diffs when evaluation items link to OCR runs.

P10 experiment creation requires an immutable baseline pipeline version, one or more immutable candidate pipeline versions, a frozen dataset version, and a locked ground-truth set in the same project. Candidate pipeline IDs cannot duplicate the baseline or each other. Draft or cross-project ground-truth sets and pipeline versions return `422 VALIDATION_FAILED`.

P10 evaluation-run creation is a shell only. It stores exact pipeline version IDs, metric definition version IDs, metric configuration, dataset version ID, ground-truth set ID, and a deterministic manifest hash. The request uses `run_key` for idempotency; repeating the same `project_id`, `experiment_id`, `run_key`, and manifest returns the same queued run, while manifest drift returns `409 CONFLICT`.

P10 comparison responses never declare a universal winner or enforce a gate. They return `compatibility_status`, explicit compatibility issues, metric deltas, field comparisons, and table comparisons. Runs are comparable only when both have succeeded and share dataset version, ground-truth set, metric-definition versions, and metric configuration. Missing aggregate metrics return `not_comparable` with `no_metrics`.

### Evaluation

- `GET /api/v1/projects/{projectId}/evaluations`: list evaluations.
- `GET /api/v1/evaluations/{evaluationRunId}`: evaluation detail.
- `GET /api/v1/evaluations/{evaluationRunId}/items?project_id={projectId}`: document-level evaluation or replay item results.
- `GET /api/v1/evaluations/{evaluationRunId}/metrics?project_id={projectId}`: aggregate evaluation metrics.
- `GET /api/v1/projects/{projectId}/leaderboard`: leaderboard eligibility rows for succeeded evaluation runs.

### Comments and Reports

- `POST /api/v1/comments`: create comment.
- `PATCH /api/v1/comments/{commentId}`: update or resolve comment.
- `POST /api/v1/projects/{projectId}/reports`: generate report.
- `GET /api/v1/reports/{reportId}`: report status and artifact.

### AI Debugger

- `POST /api/v1/runs/{runId}/ai-analyses?project_id={projectId}`: create AI analysis. Requires `Idempotency-Key`.
- `GET /api/v1/runs/{runId}/ai-analyses?project_id={projectId}`: list AI analyses.
- `GET /api/v1/ai-analyses/{analysisId}?project_id={projectId}`: analysis detail with citations.

P12 AI analysis creation accepts `analysis_type`, optional `validation_result_id`, `created_by_user_id`, and optional `user_request`. Supported analysis types are `trace_failure`, `validation_failure`, and `regression_failure`; P12 persistence is run-scoped and validation-result-scoped. Responses include structured `status`, `observed_facts`, `likely_causes`, categorical `confidence`, `evidence_refs`, `recommended_investigations`, `recommended_fixes`, `limitations`, provider/model metadata, prompt version, evidence-pack hash, input/output artifact IDs, token usage, cost, and citations.

`insufficient_evidence` is a successful analysis outcome and does not call the provider. Provider outputs that cite nonexistent evidence refs are not accepted as grounded diagnoses; P12 stores a failed analysis result with sanitized failure metadata. AI analysis never mutates ground truth, validation results, metric rows, replay evidence, or experiment history.

### Replay

- `GET /api/v1/projects/{projectId}/runs/{runId}`: reconstruct run view from retained artifacts.
- `GET /api/v1/evaluations/{evaluationRunId}/replay-eligibility?project_id={projectId}`: validate replay completeness for retained source evidence.
- `POST /api/v1/evaluations/{evaluationRunId}/replay?project_id={projectId}`: create an exact captured-artifact replay and recompute metrics from locked versions and retained artifacts.
- `POST /api/v1/projects/{projectId}/regression-comparisons`: compare two compatible evaluation runs with an explicit metric-aware regression policy.
- `GET /api/v1/projects/{projectId}/artifacts/{artifactId}/lineage`: parent and child artifact lineage.

P11 replay is synchronous and exact-only. It never calls OCR, VLM, or LLM providers. Replays use deterministic `replay_key` identity for idempotency; repeating the same key and manifest returns the existing replay run, while manifest drift returns `409 CONFLICT`. Regression comparison reuses P10 compatibility before applying policy rules and returns `not_evaluated` rather than guessing metric directionality.

## Idempotency

Trace ingestion, uploads, dataset-version creation, evaluation creation, report generation, and AI analysis creation must accept an `Idempotency-Key` header. Repeated requests with the same key and body return the same resource. Repeated requests with the same key and different body return `409 IDEMPOTENCY_CONFLICT`.

P09 dataset-version creation accepts `Idempotency-Key` and currently enforces idempotency through the resource contract: `dataset_id`, `version_key`, `selection_hash`, and sorted document membership. A later shared API idempotency ledger must generalize this behavior across all mutating endpoints.

## Immutability Rules

Pipeline versions, prompt versions, schema versions, plugin versions, locked ground-truth sets, frozen dataset versions, completed OCR runs, completed evaluation runs, generated reports, and retained artifacts are immutable through the public API. Corrections create new versions or annotations.

## Error Format

```json
{
  "error": {
    "code": "VALIDATION_FAILED",
    "message": "The trace payload is missing required page references.",
    "correlationId": "req_123"
  }
}
```
