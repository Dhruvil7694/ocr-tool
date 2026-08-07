# Coding Standards

## Naming

- Use explicit domain names: `EvaluationRun`, `ValidationResult`, `OcrRun`, `DocumentPage`.
- Prefer nouns for entities, verbs for service methods, and intent-revealing names for jobs.
- Avoid provider names in core domain models unless the model stores provider metadata.

## Folder Conventions

- Domain models live in domain modules.
- Use cases live in application services.
- Framework-specific controllers live in presentation modules.
- Database, storage, queue, OCR, and AI SDK integrations live in infrastructure modules.

## Error Handling

- Domain errors should be typed and actionable.
- External provider failures should include provider, request id when available, retryability, and sanitized context.
- API errors must not expose sensitive document content.

## Logging

- Use structured logs with project id, document id, run id, job id, and correlation id.
- Never log raw document text by default.
- Include duration, status, retry count, and failure category.

## Typing

- Use strict TypeScript in frontend.
- Use Python type hints and static checking if Python backend is selected.
- All API request and response shapes must be schema-validated.

## Testing

- Unit-test domain rules and validators.
- Integration-test repositories, ingestion, and workers.
- End-to-end-test core user flows.
- Regression-test benchmark calculations with fixed fixtures.

## Commits

Use small commits with clear intent. Commit messages should name the affected layer or feature, for example `docs: define evaluation run schema` or `backend: add trace ingestion service`.

## Branching

Use short-lived feature branches. Main must remain releasable.
