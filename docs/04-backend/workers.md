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

## Retry Strategy

- Rendering jobs retry only for transient process failures.
- Trace normalization jobs retry for storage or database transient failures, not schema-invalid payloads.
- OCR adapter jobs retry according to provider-specific retry classes and rate limits.
- Validation jobs retry for infrastructure failures, not deterministic validation failures.
- AI jobs retry for provider transient failures and rate limits, with strict cost caps.
- Report jobs retry after artifact-write failures.

Retries must preserve idempotency keys and must never create duplicate runs, metrics, validation results, or reports.

## Replay Jobs

Replay jobs run in a low-priority queue and read only retained artifacts. They do not call OCR, VLM, or LLM providers.
