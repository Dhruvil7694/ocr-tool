# Scalability

## Scaling Dimensions

DocScope must scale across:

- Document volume.
- Page count.
- OCR and VLM run volume.
- Large trace payloads.
- Evaluation datasets.
- Concurrent reviewers.
- Report generation.

## API Scaling

API instances should remain stateless. Authentication, authorization, request validation, and application service orchestration can scale horizontally behind a load balancer.

## Worker Scaling

Workers should be split by workload:

- Rendering workers for PDF/image conversion.
- Ingestion workers for normalization.
- OCR workers for provider execution.
- Validation workers for rules and plugins.
- Evaluation workers for metrics.
- AI workers for debugger analysis.
- Reporting workers for exports.

Each queue should have concurrency limits and retry policies appropriate to cost and provider rate limits.

## Data Scaling

Postgres remains the system of record. Large payloads belong in object storage with metadata and pointers in Postgres. Metrics tables should be indexed by project, document type, pipeline version, run status, and time.

## Performance Strategy

- Render page thumbnails and high-resolution canvases separately.
- Load document pages lazily.
- Cache expensive metrics for dashboard views.
- Precompute evaluation aggregates after benchmark completion.
- Keep raw provider payloads off hot query paths.
- Stream uploads directly to object storage through signed URLs when file size exceeds API limits.
- Process pages independently so large PDFs can use parallel rendering, OCR, validation, and metric calculation.
- Store OCR text, boxes, and tables in page-sharded artifacts for large documents instead of one giant JSON payload.
- Use cursor pagination for documents, runs, comments, validation results, and metrics.

## Large PDF Strategy

Large PDFs are processed as a document-level orchestration job plus page-level child jobs. The document becomes viewable as soon as the first pages are rendered. Failed pages are isolated and surfaced in the viewer instead of forcing the whole document into an opaque failed state.

## Queue Backpressure

Each queue has concurrency, rate limit, retry, and dead-letter policies. OCR and AI queues must support provider-specific rate limits and cost controls. Production ingestion queues take priority over evaluation and synthetic-data jobs.

## Future Scale Options

- Read replicas for analytics-heavy dashboards.
- Partition large run and metric tables by time or project.
- Dedicated search index for text and comments.
- Dedicated vector index for semantic failure search.
