# Dashboard

## Purpose

The dashboard answers whether the selected project is healthy and where attention is needed.

## Sections

- Quality overview: extraction accuracy, validation pass rate, and regression state.
- Run activity: documents processed, runs ingested, failures, retries.
- Recent failures: failed runs grouped by error category.
- Validator trends: validators with the highest failure volume.
- Latency and cost: provider and pipeline performance.
- Drift: quality changes over time or by document source.

## Interactions

- Clicking any metric opens the filtered supporting run list.
- Clicking an error category opens the related validation results.
- Clicking a recent failure opens the document viewer with evidence highlighted.
- Clicking a quality regression opens the experiment or evaluation run with dataset version, ground-truth set, and lineage context visible.

## Empty State

When no traces exist, the dashboard should guide users to upload a document or ingest a trace without pretending there is progress.
