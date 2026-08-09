# Feature: OCR Comparison

## Purpose

OCR Comparison lets teams compare engines, prompts, schemas, and pipeline versions on the same document.

P10 implements the first experiment-scoped comparison workflow: baseline and candidate pipeline versions are compared through evaluation runs that reference the same frozen dataset version, locked ground-truth set, metric definition versions, and metric config.

## Capabilities

- Select two or more runs.
- Compare extracted text, fields, tables, boxes, confidence, latency, and cost.
- Highlight added, removed, and changed fields.
- Compare reading order and table structure.
- Link differences to validation failures.
- Compare aggregate evaluation metrics only when compatibility rules pass.
- Compare field and table evidence inputs when evaluation items link runs to OCR evidence.

## Comparison Modes

- Side-by-side page view.
- Field diff.
- Table diff.
- Metric diff.
- Raw payload view for advanced debugging.

## P10 Implemented Workflow

- Create/list experiments for a project.
- Select a baseline pipeline version and one or more candidate pipeline versions.
- Create deterministic queued evaluation-run shells using exact immutable references.
- Compare two succeeded evaluation runs.
- Return explicit compatibility issues instead of hiding mismatches.
- Display metric deltas and field/table evidence-diff inputs in the project experiment UI.
- Link users from the comparison page back to the trace explorer for run evidence.

## Deferred Workflow

- Regression pass/fail gates are P11.
- Leaderboard ranking is P11.
- AI failure analysis is P12.
- Provider reruns and internal OCR/VLM execution remain outside P10.

## Acceptance Criteria

- Users can identify which run produced a specific field value.
- Differences are visual and filterable by severity.
- Comparison links can be shared.
- Comparison identifies whether each run came from external trace ingestion, generic adapter execution, or adapter plugin execution.
- Incompatible dataset, ground-truth, metric-definition, metric-config, or run-status selections are surfaced as explicit comparison issues.
