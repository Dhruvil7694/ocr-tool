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

## Release Strategy

Deploy backend migrations before code when backward compatible. Deploy workers after API contract changes. Deploy frontend after API availability is confirmed.

## Configuration

Configuration should come from environment variables and secret stores. Secrets must not be committed.

## Extension Deployment

Trusted plugins are deployed as versioned packages to worker services, never into the API runtime. Customer-provided plugins require a sandboxed execution environment before hosted production availability.

## Backups

Postgres requires automated backups and point-in-time recovery. Object storage requires versioning or retention rules for production projects.

## Rollback

Rollback requires:

- Previous deploy artifact.
- Migration rollback plan or forward-fix plan.
- Worker queue drain or compatibility check.
- Plugin version compatibility check.
- Verification of trace ingestion and dashboard health.
