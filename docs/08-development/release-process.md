# Release Process

## Release Gates

Before release:

- Migrations reviewed and tested.
- API smoke tests pass.
- Worker smoke tests pass.
- Frontend build passes.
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

## Post-Release

Record release notes, known issues, and any follow-up actions in the changelog and project status memory.
