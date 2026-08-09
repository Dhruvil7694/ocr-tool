# Leaderboard

## Purpose

The leaderboard ranks pipeline versions on frozen benchmark datasets. It helps teams compare OCR engines, VLM prompts, schemas, validators, and full pipelines.

## Eligibility

A result is leaderboard-eligible only when:

- Dataset is frozen.
- Dataset version is frozen.
- Ground-truth set is locked.
- Metric definition version is known.
- Pipeline version is immutable.
- Evaluation completed without critical infrastructure errors.

P11 exposes leaderboard eligibility data through `GET /api/v1/projects/{projectId}/leaderboard`. The endpoint lists succeeded evaluation runs with pipeline versions, dataset version, ground-truth set, metric-definition IDs, aggregate metrics, replay completeness when applicable, an `eligible` boolean, and explicit ineligibility reasons. P11 does not implement composite-score ranking, archiving, or governance workflows.

## Ranking Modes

- Overall quality score.
- Field accuracy.
- Table accuracy.
- Validator pass rate.
- Cost-adjusted quality.
- Latency-adjusted quality.
- Document-type-specific ranking.

## Composite Score

Default composite score:

- 40 percent normalized field accuracy.
- 20 percent table structure and cell accuracy.
- 20 percent validator pass rate.
- 10 percent layout score.
- 10 percent operational score.

Projects may define their own composite score, but reports must disclose weights.

## Display Requirements

Leaderboard rows show pipeline version, dataset version, ground-truth set, metric-definition version set, evaluation date, composite score, key metrics, cost, latency, and regression status. Each row links to the full evaluation report.

## Governance

Leaderboard entries are immutable. Superseded entries remain visible unless archived by an admin with audit reason.
