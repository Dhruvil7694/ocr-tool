# ADR 0001: Platform Boundaries

## Status

Accepted.

## Context

DocScope could become an OCR execution platform, a document review tool, an ML experiment tracker, or an observability platform. These overlap but create different architecture pressures.

## Decision

DocScope is a Document AI observability and evaluation platform. The MVP is trace-first: external pipelines send captured outputs, and DocScope provides artifact lineage, visual debugging, validators, datasets, metrics, benchmark comparisons, and reports.

## Consequences

- Trace ingestion and canonical schemas are more important than built-in provider coverage.
- Running arbitrary customer OCR/VLM jobs is a later capability behind adapter plugins.
- Reproducibility is defined over captured artifacts and locked evaluation versions, not over rerunning providers.
- Product complexity must be judged against whether it improves observability, evaluation, debugging, or monitoring.
