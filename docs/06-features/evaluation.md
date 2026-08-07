# Feature: Evaluation

## Purpose

Evaluation measures extraction quality across document sets and pipeline versions.

Detailed methodology, metric definitions, ground-truth format, regression policy, and leaderboard rules live in [../13-evaluation/evaluation-methodology.md](../13-evaluation/evaluation-methodology.md).

## Capabilities

- Create benchmark runs.
- Create logical datasets and freeze dataset versions by tag, metadata, upload batch, or explicit document list.
- Lock ground-truth sets for frozen dataset versions.
- Compare pipeline versions.
- Calculate field accuracy, table accuracy, validation pass rate, latency, cost, and regression deltas.
- Store immutable evaluation results.
- Enforce minimum ground-truth coverage before publishing benchmark results.

## Metrics

- Exact match.
- Normalized match.
- Field presence.
- Table cell accuracy.
- Validator pass rate.
- Human review agreement.
- Processing latency.
- Cost per document.

## Acceptance Criteria

- Evaluations are reproducible.
- Metric formulas are documented.
- Results link back to documents and runs.
- Evaluation reports disclose dataset version, ground-truth set, validator versions, plugin versions, metric definitions, prompt versions, schema versions, and pipeline versions.
