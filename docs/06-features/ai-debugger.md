# Feature: AI Debugger

## Purpose

The AI Debugger helps users understand why a run failed and what to inspect next.

## Capabilities

- Summarize failed validations.
- Identify likely root causes.
- Compare failed and successful runs.
- Suggest error categories.
- Recommend next investigation steps.
- Link every claim to evidence.

## Evidence Sources

- OCR text.
- Bounding boxes.
- Tables.
- Extracted fields.
- Validator results.
- Metrics.
- Prompt versions.
- Human comments.

## Output Structure

- Observed symptoms.
- Likely causes.
- Evidence links.
- Recommended next steps.
- Confidence level.
- Insufficient-evidence state when no supported explanation can be made.

## Acceptance Criteria

- Unsupported claims are rejected or marked uncertain.
- AI output never mutates ground truth automatically.
- Users can navigate from a statement to the underlying artifact.
- Regenerating an explanation creates a new AI analysis record; prior explanations remain auditable.
