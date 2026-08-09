# Observability

## Product Observability

DocScope observes document AI pipelines. The platform itself must also be observable.

## Application Traces

Use OpenTelemetry spans for:

- API requests.
- Document uploads.
- Page rendering.
- Trace ingestion.
- OCR adapter calls.
- Validator execution.
- Evaluation jobs.
- AI debugger calls.
- Report generation.
- Plugin execution.
- Replay jobs.

## Metrics

Track:

- Request latency and error rates.
- Job queue depth, retries, and dead letters.
- Document processing duration by page count.
- OCR provider latency and cost.
- Evaluation run duration.
- AI failure-analysis requests, insufficient-evidence outcomes, grounding failures, provider failures, token usage, cost, and latency.
- Storage growth.
- User activity by project.
- Plugin failures by plugin version.
- Replay completeness.

## Logs

Logs must be structured and include correlation ids. Sensitive document content should be omitted unless an explicit secure debug mode is enabled for a controlled environment.

P13 implements JSON application logs with request correlation ids. Each API request returns `X-Request-ID`, and the same id is included in structured request-completion logs and unhandled-exception logs. Log labels must remain low-cardinality and safe: project/run/artifact ids are allowed where needed; raw document text, prompt bodies, storage credentials, provider payloads, and SQL text are not.

## Alerts

Initial alerts:

- API error rate above threshold.
- Worker queue age above threshold.
- Failed ingestion spike.
- OCR provider failure spike.
- Database connection saturation.
- Object storage errors.
- Evaluation regression gate failure.
- AI provider cost or latency spike.
- Signed URL generation errors.
- Dead-letter queue growth.

## P13 Runtime Signals

Initial production-hardening telemetry definitions:

- `api.request.count` by method, route family, status class, and environment.
- `api.request.duration_ms` by method, route family, status class, and environment.
- `api.request.rejected.count` for body-limit and rate-limit rejections.
- `artifact.presign.count` by outcome and environment.
- `replay.completeness.count` by replay completeness status.
- `queue.depth` and `queue.oldest_age_seconds` by queue.
- `worker.task.failed.count` and `worker.task.retry.count` by task family.
- `ai.analysis.count` by status: completed, insufficient evidence, failed.

The current code emits structured logs and correlation ids. Metrics export and dashboards are defined here for deployment wiring; they are not claimed as a hosted monitoring deployment until an observability backend is configured.

## Product Metrics

DocScope should expose its own health and adoption metrics: active projects, documents processed, runs ingested, evaluations completed, validators executed, and reports generated.

## Trace Correlation

Every user-visible processing status should be traceable through `correlation_id`, `job_id`, `document_id`, `run_id`, and `project_id`. The UI should expose a support-safe correlation id for failed jobs.

## Product Lineage Observability

DocScope must expose artifact lineage and version references as product data. A support engineer should be able to trace a metric back to evaluation run, dataset version, ground-truth set, OCR run, normalized artifact, raw trace, rendered page, and original document.
