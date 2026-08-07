# Folder Structure

## Documentation Structure

The `docs/` directory is the source of truth until implementation begins. Product, architecture, database, backend, frontend, feature, UI, development, project-management, reference, and memory documents are separated so each audience can find its context.

## Current Application Structure

P01 establishes this executable baseline:

```text
apps/
  web/
  api/
infra/
  migrations/
docs/
  11-adr/
  12-research/
  13-evaluation/
  14-execution/
```

## Backend Module Structure

```text
apps/api/
  docscope_api/
  tests/
```

Clean Architecture feature folders are intentionally deferred until P02 creates domain contracts. P01 may contain only boot, settings, logging, readiness, worker bootstrap, and skeleton tests.

## Frontend Module Structure

```text
web/
  app/
```

Feature routes, shared UI components, and viewer-specific modules are deferred until their owning phases.

## Future Application Structure

Later phases may add `packages/domain`, `packages/contracts`, shared UI packages, and worker modules only when the phase owns real behavior that needs them.

## Rule

Folder boundaries should follow responsibility, not convenience. Shared code must be promoted only when two or more features genuinely need it.
