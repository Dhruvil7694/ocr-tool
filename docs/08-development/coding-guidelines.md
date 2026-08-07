# Coding Guidelines

## General

Write code that reflects the domain language in the documentation. Avoid shortcuts that hide document, run, page, validator, metric, or report concepts.

## Backend

- Keep controllers thin.
- Put orchestration in application services.
- Keep provider SDKs in infrastructure.
- Make jobs idempotent.
- Validate API payloads at boundaries.
- Preserve raw artifacts for audit.
- Keep P01 and early skeleton modules minimal; do not introduce domain abstractions before the owning phase creates the contract.
- Use `pyproject.toml` as the backend tooling source for ruff, mypy, pytest, and package dependencies.

## Frontend

- Keep viewer state predictable and URL-shareable where useful.
- Use accessible controls and clear status indicators.
- Prefer reusable inspection components for fields, boxes, validators, and comments.
- Avoid fake progress for backend jobs.
- Use `npm.cmd` for Windows validation commands.
- Keep the foundation page honest about phase scope until product routes exist.

## AI

- Version prompts.
- Store model metadata.
- Require evidence links for factual debugging output.
- Keep AI suggestions separate from user-confirmed labels.
