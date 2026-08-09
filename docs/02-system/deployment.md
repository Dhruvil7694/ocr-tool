# Deployment

## Environments

- Local: developer machine with local Postgres, Redis, and object-storage emulator.
- Preview: per-branch frontend and backend deployment with isolated test data.
- Staging: production-like environment for release validation.
- Production: customer-facing environment with monitoring, backups, and access controls.

## Services

- Web frontend.
- API service.
- Worker services.
- Scheduler service.
- Plugin worker service for trusted plugins.
- Postgres database.
- Redis queue broker.
- Object storage.
- Observability stack.

## P01 Local Deployment Baseline

P01 includes Docker Compose definitions for local Postgres, Redis, MinIO, API, worker, and web services. Local host ports are:

- Postgres: `15432`.
- Redis: `6379`.
- MinIO API: `9000`.
- MinIO console: `9001`.
- API: `8000`.
- Web: `3000`.

The API and worker images are built from `apps/api/Dockerfile`. The web image is built from `apps/web/Dockerfile` and uses `npm ci` against the committed lockfile.

P13 hardens container defaults:

- API image runs as a non-root `docscope` user and starts Uvicorn without reload, with proxy-header support for deployment behind a platform or reverse proxy.
- Worker image shares the API runtime image and is started with explicit queue bindings.
- Web image runs `npm run build` during image creation, runs as a non-root `docscope` user, and starts with `next start` rather than `next dev`.
- `.dockerignore` excludes Git metadata, local environments, caches, build output, docs, and local secrets while retaining `.env.example` for local Compose.

## Release Strategy

Deploy backend migrations before code when backward compatible. Deploy workers after API contract changes. Deploy frontend after API availability is confirmed.

## Configuration

Configuration should come from environment variables and secret stores. Secrets must not be committed.

Production must override local defaults:

- `DOCSCOPE_ENVIRONMENT=production`.
- Explicit `DOCSCOPE_ALLOWED_HOSTS` and `DOCSCOPE_CORS_ALLOWED_ORIGINS`.
- Non-local `DOCSCOPE_DATABASE_URL`, `DOCSCOPE_REDIS_URL`, and `DOCSCOPE_S3_ENDPOINT_URL`.
- Non-default object-storage credentials.
- `DOCSCOPE_S3_AUTO_CREATE_BUCKET=false`; buckets are provisioned by infrastructure before deploy.
- `DOCSCOPE_SECURITY_ENABLE_HSTS=true` only when HTTPS is terminated before the API.
- `DOCSCOPE_AI_EXTERNAL_PROVIDER_ENABLED=false` unless provider credentials, timeout limits, data-transfer approval, and cost controls are approved.

The API fails startup configuration validation when production uses local defaults or enables external AI without credentials.

## Extension Deployment

Trusted plugins are deployed as versioned packages to worker services, never into the API runtime. Customer-provided plugins require a sandboxed execution environment before hosted production availability.

## Backups

Postgres requires automated backups and point-in-time recovery. Object storage requires versioning or retention rules for production projects.

Minimum production backup policy:

- Postgres PITR enabled with restore tests before launch.
- Object-storage versioning or retention rules enabled for original documents, raw traces, normalized traces, prompt inputs, model outputs, and report exports.
- Redis is not the system of record; job/outbox state remains in Postgres.
- Dataset versions, ground-truth sets, prompt versions, metric definitions, and artifact catalog rows must be included in database backup scope.

## Rollback

Rollback requires:

- Previous deploy artifact.
- Migration rollback plan or forward-fix plan.
- Worker queue drain or compatibility check.
- Plugin version compatibility check.
- Verification of trace ingestion and dashboard health.

P13 deployment smoke checks:

- `GET /healthz` returns `200`.
- `GET /readyz` returns `200` only when Postgres, Redis, and object storage are reachable and required provider policy is satisfied.
- A signed artifact URL request is project-scoped, audited, and returns an `X-Request-ID`.
- Worker starts with `foundation,jobs,outbox,rendering,ingestion,ocr,validation,evaluation,replay,ai_analysis,reporting` queues.
- Frontend production build succeeds and uses only public `NEXT_PUBLIC_` values in browser code.
