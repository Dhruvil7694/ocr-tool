# Evaluation Methodology

## Purpose

Evaluation establishes whether a document AI pipeline is improving, regressing, or merely changing. DocScope evaluates the full pipeline, not only OCR text accuracy.

## Evaluation Unit

The primary unit is a document-run pair:

- One document.
- One pipeline version.
- One immutable OCR/VLM/extraction run.
- One frozen dataset version.
- One locked ground-truth set.
- One validator, business-rule, plugin, prompt, schema, and metric-definition version set.

## Evaluation Flow

1. Select a logical dataset.
2. Select a frozen dataset version.
3. Select one or more pipeline versions.
4. Select a locked ground-truth set.
5. Confirm ground-truth coverage.
6. Run or select immutable OCR/VLM runs.
7. Execute validators and business rules.
8. Compute metrics using locked metric definitions.
9. Classify regressions.
10. Store evaluation items and aggregate metrics.
11. Generate report and optional leaderboard entry.

## Quality Dimensions

- Text quality: word, line, and reading-order quality.
- Field quality: presence, exact match, normalized match, type correctness.
- Table quality: row, column, cell, and total reconciliation.
- Layout quality: location, grouping, section detection, signature/stamp detection.
- Business quality: domain rules and downstream readiness.
- Operational quality: latency, cost, retries, and failure rate.

## Reproducibility Requirements

Every evaluation must store:

- Dataset id and dataset version id.
- Document ids.
- Ground-truth set id.
- Pipeline version ids.
- Prompt version ids.
- Schema version ids.
- Plugin version ids.
- Validator versions.
- Business-rule versions.
- Metric definition version ids.
- Run ids.
- Artifact ids.

## Pass/Fail Policy

An evaluation passes a release gate only when required metrics meet thresholds and no critical validator regressions are present. Teams may override a gate only with an audit-log entry, reason, owner, and expiration.

## Experiment Tracking

Experiments group evaluation runs around a hypothesis, baseline pipeline version, candidate pipeline versions, dataset version, and ground-truth set. Multiple experiments can compare the same pipeline versions across different datasets, but leaderboard entries must always identify the exact experiment and evaluation run.

P10 implementation rules:

- Experiment creation stores exact baseline pipeline version ID, candidate pipeline version IDs, frozen dataset version ID, locked ground-truth set ID, and creator.
- Evaluation-run shell creation stores exact pipeline version IDs, metric definition version IDs, metric config, dataset version ID, ground-truth set ID, and a deterministic manifest hash.
- `run_key` is scoped by project and experiment to provide idempotent shell creation; manifest drift for the same key is a conflict.
- Comparison requires succeeded evaluation runs with matching dataset version, ground-truth set, metric-definition versions, and metric config.
- Comparison returns explicit issues, aggregate metric deltas, and field/table evidence diffs when evaluation items link to OCR runs.
- P10 does not classify regressions, enforce pass/fail gates, rank leaderboard entries, or rerun providers.

## Replay

Evaluation replay recomputes metrics from retained artifacts and locked versions. If an artifact has expired, replay is partial and must be reported as partial rather than silently recomputed from replacement data.
