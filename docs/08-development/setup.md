# Setup

## Current Scope

This file describes the P01 Foundation skeleton only. P01 provides executable service shells, local infrastructure, health checks, migration wiring, and validation commands. It does not include authentication, projects, document upload, trace ingestion, OCR, validation, evaluation, replay, reports, or AI analysis.

## Prerequisites

DocScope uses the stack defined in [../02-system/tech-stack.md](../02-system/tech-stack.md). Local development currently requires:

- Python 3.13 for the FastAPI API and Celery worker skeleton.
- Node.js 24 and npm for the Next.js frontend shell.
- Docker Desktop for local Postgres, Redis, and MinIO.
- Git for source control and future CI parity.

## Initial Setup

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install -e ".[dev]"
cd apps\web
npm.cmd install
cd ..\..
```

Use `npm.cmd` on Windows because PowerShell may block `npm.ps1` under the default execution policy.

## Environment Variables

Local defaults are documented in [.env.example](../../.env.example). The API uses `DOCSCOPE_`-prefixed settings and reads `.env` when present.

Local service defaults:

- Postgres: `localhost:15432`, mapped to the Compose container's internal `postgres:5432`.
- Redis: `localhost:6379`.
- MinIO API: `localhost:9000`.
- MinIO console: `localhost:9001`.
- S3 bucket: `docscope-local`.
- S3 key prefix: `artifacts`.
- Signed URL TTL: 300 seconds.
- Max artifact size: 104857600 bytes for local defaults.
- API: `127.0.0.1:8000`.
- Web: `localhost:3000`.

Postgres intentionally uses host port `15432` to avoid collisions with existing developer Postgres installs on `5432`.

## Local Infrastructure

Start the local dependencies:

```powershell
docker compose up -d postgres redis minio minio-init
```

The `minio-init` service idempotently creates the local `docscope-local` bucket. P04 storage code may also bootstrap the bucket in local development when `DOCSCOPE_S3_AUTO_CREATE_BUCKET=true`; production bucket creation should be managed outside the application.

Apply the migration baseline:

```powershell
.\.venv\Scripts\python -m alembic -c infra/migrations/alembic.ini upgrade head
```

Verify the migration head:

```powershell
.\.venv\Scripts\python -m alembic -c infra/migrations/alembic.ini current
```

## Service Boot

Start the API:

```powershell
.\.venv\Scripts\python -m uvicorn docscope_api.main:app --host 127.0.0.1 --port 8000
```

Start the worker in another terminal:

```powershell
.\.venv\Scripts\python -m celery -A docscope_api.worker:celery_app worker --pool=solo --loglevel=INFO
```

Start the web shell:

```powershell
cd apps\web
npm.cmd run dev
```

## Health Checks

The only P01 runtime contracts are:

- `GET /healthz` for API process liveness.
- `GET /readyz` for Postgres, Redis, and MinIO readiness.

P04 adds backend artifact storage primitives but no document upload API or artifact browser endpoint.

## Documentation Rule

Any setup change must update this file and [local-development.md](local-development.md).
