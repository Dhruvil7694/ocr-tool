# Background Workers

## Worker Types

### Rendering Worker

Generates page images, thumbnails, dimensions, and rotation metadata.

### Trace Normalization Worker

Transforms raw provider output into DocScope canonical artifacts.

### OCR Worker

Runs configured OCR or VLM adapters for trusted internal benchmark workflows. This worker is not part of the MVP critical path for customer-provided pipelines because trace ingestion is the preferred integration path.

### Validation Worker

Executes validators against documents, pages, fields, tables, and runs.

### Evaluation Worker

Runs benchmark comparisons across documents and pipeline versions.

### AI Debug Worker

Builds evidence packs and generates cited failure analysis.

### Reporting Worker

Creates exportable reports and writes artifacts to object storage.

## Job Requirements

- Idempotent execution.
- Correlation id propagation.
- Explicit retry policy.
- Dead-letter handling.
- Sanitized failure logging.
- Progress events for long-running jobs.

## Queue Routing

Separate queues prevent expensive AI or OCR jobs from blocking lightweight validation and reporting jobs.

P05 establishes the initial Celery routing baseline:

- `foundation`: default infrastructure queue.
- `jobs`: reserved for job lifecycle orchestration messages.
- `outbox`: reserved for durable outbox dispatch messages.

P13 expands the configured routing map so production workers can be isolated by workload:

- `rendering`.
- `ingestion`.
- `ocr`.
- `validation`.
- `evaluation`.
- `replay`.
- `ai_analysis`.
- `reporting`.

The local Compose worker binds all queues for convenience. Production should run separate worker pools with queue-specific concurrency, autoscaling, and cost controls.

Celery remains infrastructure-only at P05. Product workers must pass stable serialized identifiers through queues and use application services for state changes; ORM rows and domain objects must not be sent through Celery payloads.

## Retry Strategy

- Rendering jobs retry only for transient process failures.
- Trace normalization jobs retry for storage or database transient failures, not schema-invalid payloads.
- OCR adapter jobs retry according to provider-specific retry classes and rate limits.
- Validation jobs retry for infrastructure failures, not deterministic validation failures.
- AI jobs retry for provider transient failures and rate limits, with strict cost caps.
- Report jobs retry after artifact-write failures.

Retries must preserve idempotency keys and must never create duplicate runs, metrics, validation results, or reports.

P05 uses at-least-once outbox delivery semantics. If publishing succeeds and the process fails before the dispatched state is recorded, the event may be delivered again. Consumers must handle duplicate event IDs idempotently; DocScope does not claim exactly-once delivery.

## Backpressure and Resource Limits

P13 configures Celery with:

- Late acknowledgement and reject-on-worker-lost to avoid silently losing work.
- `DOCSCOPE_WORKER_PREFETCH_MULTIPLIER` default `1`.
- `DOCSCOPE_WORKER_TASK_SOFT_TIME_LIMIT_SECONDS` default `300`.
- `DOCSCOPE_WORKER_TASK_TIME_LIMIT_SECONDS` default `330`.
- `DOCSCOPE_WORKER_MAX_TASKS_PER_CHILD` default `100`.
- `DOCSCOPE_WORKER_AI_ANALYSIS_RATE_LIMIT` default `10/m`.

These are runtime limits, not product guarantees. Production operators must set per-queue worker counts and provider-specific rate limits according to plan, tenant, and cost policy.

## Replay Jobs

Replay jobs run in a low-priority queue and read only retained artifacts. They do not call OCR, VLM, or LLM providers.
