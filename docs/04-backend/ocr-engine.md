# OCR Engine Integration

## Positioning

DocScope is not an OCR engine. MVP support is trace-first: customers can observe any OCR or VLM pipeline by ingesting canonical traces. Executing OCR/VLM adapters inside DocScope is a later controlled capability for trusted adapters, benchmarks, and demos. The same run model is used for external traces and internally launched jobs.

## Adapter Interface

Each adapter should expose:

- Provider name and version.
- Supported input formats.
- Configuration schema.
- Execution method.
- Normalization method.
- Cost and latency metadata.
- Raw output preservation.
- Canonical trace compatibility version.

Adapters also declare:

- Whether they support document-level or page-level execution.
- Whether they require pre-rendered images, original PDFs, or both.
- Provider rate-limit dimensions.
- Retryable error classes.
- Maximum page count and file size constraints.
- Determinism limitations.
- Required secret references.

## Normalized Output

Canonical OCR output includes:

- Pages.
- Text blocks.
- Lines.
- Words.
- Bounding boxes.
- Confidence scores.
- Tables.
- Key-value fields.
- Reading order.
- Provider metadata.

## P06 Canonical Trace Ingestion

P06 implements observation of external OCR/VLM pipelines, not provider execution. External systems submit a versioned canonical trace to `POST /api/v1/projects/{projectId}/traces`.

The ingestion service validates trace identity, terminal run status, schema version, stage DAG structure, timestamp order, artifact references, page references, field-to-box references, and failure evidence. It then stores:

- The exact raw payload as a `raw_trace` artifact.
- A normalized DocScope trace as a `normalized_trace` artifact.
- Table cell JSON as table-cell artifacts when cells are present.
- OCR/VLM run metadata in `ocr_runs`.
- Extracted fields, bounding boxes, and tables in relational projections.
- Artifact lineage linking source artifacts, raw traces, normalized traces, and derived table-cell artifacts.
- A transactional `trace.ingested` outbox event.

Idempotency is based on the request header plus canonical raw payload checksum. A repeated request with the same body returns the existing run; the same identity with a different body fails with an idempotency conflict.

## Page Pipeline

1. Validate uploaded file type and size.
2. Create original document artifact.
3. Detect page count and basic metadata.
4. Render pages into image and thumbnail artifacts.
5. Run preprocessing when configured: rotation correction, deskewing, contrast normalization, page splitting, or blank-page detection.
6. Dispatch OCR/VLM work by page or document depending on adapter capability and tenant policy.
7. Normalize raw provider output.
8. Persist run artifacts, fields, boxes, tables, metrics, and events.

Preprocessing steps must be recorded as artifacts and configuration metadata so evaluation results can be reproduced.

## Adapter Extensibility

New engines can be supported without core code changes when they use:

- Canonical trace ingestion.
- Generic HTTP adapter configuration.
- A plugin that implements the existing adapter SDK.

If the adapter SDK cannot represent a provider's workflow, the SDK must be extended through design review. That is a platform change, not a project configuration change.

## Adapter Examples

- Tesseract for local baseline OCR.
- Cloud OCR providers for production comparisons.
- VLM extraction providers for schema-first understanding.
- Customer-supplied trace adapters for proprietary systems.

## Failure Handling

Provider failures should be classified as retryable, non-retryable, quota-related, format-related, or provider-bug-related.

Retries use exponential backoff with provider-specific caps. A failed page should not automatically fail the entire document if the adapter supports partial results; the run should surface page-level failures and degraded status.

## Replay Semantics

Rerunning an OCR or VLM provider creates a new run. Exact replay uses retained raw and normalized artifacts from the original run.
