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

## Product Metrics

DocScope should expose its own health and adoption metrics: active projects, documents processed, runs ingested, evaluations completed, validators executed, and reports generated.

## Trace Correlation

Every user-visible processing status should be traceable through `correlation_id`, `job_id`, `document_id`, `run_id`, and `project_id`. The UI should expose a support-safe correlation id for failed jobs.

## Product Lineage Observability

DocScope must expose artifact lineage and version references as product data. A support engineer should be able to trace a metric back to evaluation run, dataset version, ground-truth set, OCR run, normalized artifact, raw trace, rendered page, and original document.
