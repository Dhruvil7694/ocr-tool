# Feature: Metrics

## Purpose

Metrics convert document AI quality into measurable operational signals.

## Metric Categories

- Quality: field accuracy, table accuracy, validation pass rate.
- Reliability: run success rate, failure rate, retry rate.
- Performance: latency by document and page.
- Cost: cost by provider, page, document, and pipeline version.
- Drift: quality change by time, document source, or customer.
- Review: comment volume, unresolved failures, reviewer agreement.

## Dashboard Views

- Project overview.
- Pipeline version comparison.
- Error category trends.
- Document-type performance.
- Provider latency and cost.
- Validator failure distribution.

## Acceptance Criteria

- Metrics are derived from immutable artifacts.
- Dashboard numbers link to supporting runs.
- Metric definitions are visible to engineers.
- Metric formula changes create new metric-definition versions.
