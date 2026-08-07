# Feature: OCR Comparison

## Purpose

OCR Comparison lets teams compare engines, prompts, schemas, and pipeline versions on the same document.

## Capabilities

- Select two or more runs.
- Compare extracted text, fields, tables, boxes, confidence, latency, and cost.
- Highlight added, removed, and changed fields.
- Compare reading order and table structure.
- Link differences to validation failures.

## Comparison Modes

- Side-by-side page view.
- Field diff.
- Table diff.
- Metric diff.
- Raw payload view for advanced debugging.

## Acceptance Criteria

- Users can identify which run produced a specific field value.
- Differences are visual and filterable by severity.
- Comparison links can be shared.
- Comparison identifies whether each run came from external trace ingestion, generic adapter execution, or adapter plugin execution.
