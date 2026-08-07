# AI Engine

## Purpose

The AI engine powers the AI debugger, error-category suggestions, run summaries, and investigation guidance. It must support provider-neutral model calls and evidence-cited responses.

## Inputs

- Document metadata.
- OCR text snippets.
- Bounding-box references.
- Validator results.
- Metrics.
- Prompt and schema versions.
- Error categories.
- Human comments.

## Pipeline

1. Select the failure or run to analyze.
2. Build an evidence pack with limited, relevant artifacts.
3. Generate a constrained prompt.
4. Call the configured model.
5. Validate that claims reference known artifacts.
6. Store output with model, prompt version, and citations.

## Evidence Pack Builder

The evidence pack builder ranks candidate artifacts before sending anything to a model. It prefers failed validators, low-confidence fields, changed fields in comparisons, page regions near failed fields, and human comments. Large documents are summarized page-by-page first, then narrowed to relevant pages.

## Guardrails

- Do not expose raw sensitive document text beyond authorized context.
- Require citations for factual claims.
- Do not mutate validation results directly.
- Clearly separate observations, likely causes, and recommended next steps.
- Refuse to answer when evidence is insufficient instead of inventing causes.
- Store token usage and cost for each analysis.

## Provider Abstraction

AI providers must implement a common interface for chat, structured output, token accounting, and model metadata.

## Prompt Management

Prompts are versioned domain objects. Each prompt version stores template text, input schema, model defaults, response schema, template hash, author, and creation timestamp. Prompt edits create new versions. AI analyses and VLM pipeline versions reference prompt version ids, never mutable prompt names.

## Explainability Boundary

Failures cannot always be explained. The AI engine must support an `insufficient_evidence` outcome when captured artifacts do not support a confident explanation. This is better than a plausible but unsupported diagnosis.

## Debugging Workflow

AI debugging starts from a selected run, validation result, field, or evaluation regression. The output links back to viewer coordinates, extracted field ids, validator result ids, run ids, and prompt/schema versions.

## Replay

AI outputs are replayable as stored artifacts. Regenerating an AI explanation creates a new prompt execution and a new analysis record.
