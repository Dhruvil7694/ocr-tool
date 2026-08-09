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

P12 uses structured output fields for `observed_facts`, `likely_causes`, categorical `confidence`, `recommended_investigations`, `recommended_fixes`, `limitations`, `citations`, provider/model metadata, prompt version, and evidence-pack hash. Observed facts and inferred causes are stored separately.

## Acceptance Criteria

- Unsupported claims are rejected or marked uncertain.
- AI output never mutates ground truth automatically.
- Users can navigate from a statement to the underlying artifact.
- Regenerating an explanation creates a new AI analysis record; prior explanations remain auditable.

## Implemented P12 Behavior

- `POST /api/v1/runs/{runId}/ai-analyses?project_id={projectId}` creates an idempotent AI analysis for a run or validation failure.
- `GET /api/v1/runs/{runId}/ai-analyses?project_id={projectId}` lists stored analyses for a run.
- `GET /api/v1/ai-analyses/{analysisId}?project_id={projectId}` returns analysis detail with citations and evidence refs.
- Invalid evidence references from the provider are stored as failed, not accepted as fully grounded.
- Insufficient retained evidence is a valid analysis result and does not trigger a provider call.
- P12 does not implement autonomous fixing, release approval, provider reruns, or frontend AI-debugger UI.
