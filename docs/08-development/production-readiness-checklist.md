# Production Readiness Checklist

## P13 MVP Gate

DocScope can be considered MVP production-ready only when these checks are true:

- Production settings reject local defaults and require explicit hosts, CORS origins, storage credentials, and bucket provisioning.
- No secrets, generated caches, build outputs, or runtime data are tracked.
- API responses include `X-Request-ID` and safe error envelopes.
- Request body limits and optional in-process rate limits are configured.
- Postgres, Redis, and object storage readiness checks pass in the target environment.
- Signed artifact URL generation is project-scoped and audited.
- Replay reports `partially_replayable` when retained artifacts expire.
- Workers have explicit queue bindings, prefetch limits, task time limits, and AI analysis rate limits.
- API and web containers run without dev reload/dev server and use non-root users.
- Frontend production build, backend tests, lint, mypy, Alembic head/current, Docker Compose config, and high-severity npm audit pass.

## Not Yet Covered

These items are intentionally outside the P13 MVP implementation and block hosted multi-tenant enterprise production until approved:

- Full user-session and API-key enforcement.
- Enterprise SSO, SCIM, and MFA policy.
- Shared distributed rate limiting across multiple API instances.
- Hosted arbitrary customer plugin sandboxing.
- Deployed metrics exporter, dashboards, and alert routing.
- External AI provider implementation beyond provider-neutral policy/config validation.
