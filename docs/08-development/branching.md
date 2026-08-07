# Branching

## Branch Model

Use short-lived branches from main.

Branch names:

- `docs/...` for documentation.
- `feature/...` for product features.
- `backend/...` for backend changes.
- `frontend/...` for UI changes.
- `infra/...` for deployment and infrastructure.
- `fix/...` for defects.

## Main Branch

Main must remain buildable and deployable. Migrations, workers, and frontend changes must be compatible at merge time.

## Pull Requests

Each pull request should include:

- Summary.
- Affected docs.
- Screenshots for UI changes.
- Test evidence.
- Migration notes if applicable.
- Rollback considerations.
