# Release Process

## Release Gates

Before release:

- Migrations reviewed and tested.
- API smoke tests pass.
- Worker smoke tests pass.
- Frontend build passes.
- Production configuration validation passes with local defaults rejected.
- Secret scan confirms no tracked credentials beyond `.env.example` placeholders.
- Security tests for tenant/project isolation, signed artifact access, safe error envelopes, request limits, and audit logging pass.
- PostgreSQL integration tests run with zero skips for the phase-sensitive persistence surface.
- Core user flows verified.
- Observability dashboards checked.
- Rollback plan documented.

## Release Sequence

1. Apply backward-compatible database migrations.
2. Deploy API.
3. Deploy workers.
4. Deploy frontend.
5. Run smoke tests.
6. Monitor logs, traces, jobs, and metrics.

## P13 Validation Commands

Required before approving implementation handoff:

- `python -m pytest apps/api/tests -q -rs`.
- `python -m ruff check apps/api`.
- `python -m mypy apps/api/docscope_api apps/api/docscope_domain`.
- `npm.cmd run lint` in `apps/web`.
- `npm.cmd run typecheck` in `apps/web`.
- `npm.cmd run build` in `apps/web`.
- `npm.cmd audit --audit-level=high` in `apps/web`.
- `$env:PYTHONPATH='apps/api'; python -m alembic -c infra/migrations/alembic.ini heads`.
- `$env:PYTHONPATH='apps/api'; python -m alembic -c infra/migrations/alembic.ini current`.
- `docker compose config`.

If a command cannot run because the local machine lacks Docker, network access, or required services, the completion report must say so explicitly.

## Post-Release

Record release notes, known issues, and any follow-up actions in the changelog and project status memory.
