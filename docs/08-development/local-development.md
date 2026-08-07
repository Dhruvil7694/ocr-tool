# Local Development

## Workflow

1. Install Python and frontend dependencies using [setup.md](setup.md).
2. Start local infrastructure with `docker compose up -d postgres redis minio minio-init`.
3. Run `.\.venv\Scripts\python -m alembic -c infra/migrations/alembic.ini upgrade head`.
4. Start the API with `.\.venv\Scripts\python -m uvicorn docscope_api.main:app --host 127.0.0.1 --port 8000`.
5. Start the worker with `.\.venv\Scripts\python -m celery -A docscope_api.worker:celery_app worker --pool=solo --loglevel=INFO`.
6. Start the web shell from `apps/web` with `npm.cmd run dev`.
7. Run validation commands before opening a pull request.

## P01 Local Data

P01 does not include seed product data. The only persisted database object is Alembic's version table after applying the empty foundation migration.

Future synthetic project, document, OCR, validator, evaluation, comment, and report fixtures belong to later phases and must not be introduced during P01.

## Validation Commands

Backend:

```powershell
.\.venv\Scripts\python -m ruff format --check apps/api
.\.venv\Scripts\python -m ruff check apps/api
.\.venv\Scripts\python -m mypy apps/api
.\.venv\Scripts\python -m pytest apps/api/tests
.\.venv\Scripts\python -m alembic -c infra/migrations/alembic.ini heads
.\.venv\Scripts\python -m alembic -c infra/migrations/alembic.ini current
.\.venv\Scripts\celery -A docscope_api.worker:celery_app report
```

Frontend:

```powershell
cd apps\web
npm.cmd run lint
npm.cmd run format:check
npm.cmd run typecheck
npm.cmd run build
npm.cmd audit --audit-level=high
```

Docker:

```powershell
docker compose config --quiet
docker compose build api web
```

## Debugging

The P01 API emits structured JSON logs. Later phases must propagate correlation ids across frontend requests, API logs, worker logs, and job events once request, job, and trace identifiers exist.

## Safe Defaults

Local development must not call paid OCR, VLM, LLM, or hosted plugin providers unless a later phase explicitly introduces and documents that behavior. P01 has no provider integrations.
