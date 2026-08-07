# P04 Artifact Storage

## Phase Metadata

- Phase ID: P04.
- Phase name: Artifact Storage.
- Milestone: M3 Core Platform and Persistence.
- Status: COMPLETE.
- Owner: Principal Engineer / Codex implementation agent.
- Dependencies: P03.
- Risk level: High.
- Estimated complexity: L.
- Architecture references: [../../02-system/replay-and-versioning.md](../../02-system/replay-and-versioning.md), [../../02-system/security.md](../../02-system/security.md), [../../03-database/schema.md](../../03-database/schema.md).
- ADR references: [../../11-adr/0003-replay-semantics.md](../../11-adr/0003-replay-semantics.md).

## Objective

Implement the storage abstraction, artifact catalog service, signed-access flow, and artifact-lineage primitives required for replay and trace ingestion.

## Why This Phase Exists

DocScope's trust model depends on retained artifacts and lineage. This phase follows migrations because it needs artifact and lineage tables.

## Scope

- Implement S3-compatible storage interface.
- Implement artifact catalog persistence through repositories.
- Implement artifact lineage creation and querying.
- Implement local development storage strategy.
- Add access-control hooks for signed download URL generation.
- Add tests for checksum, metadata, lineage, and failure behavior.

## Out of Scope

- Document upload UI.
- Full document rendering pipeline.
- Trace ingestion.
- Reports.
- AI prompt artifact generation.
- Retention deletion jobs.

## Forbidden Work

- No OCR/VLM runs.
- No frontend artifact explorer.
- No public unauthenticated artifact access.
- No hardcoded cloud provider dependency beyond S3-compatible interface.
- No storage of secrets in database rows.
- No retention deletion implementation before P13.

## Preconditions

- P03 is `COMPLETE`.
- Artifact and lineage tables exist.
- Security docs have been read.

## Deliverables

- Storage interface and implementation.
- Artifact catalog service.
- Lineage write/read operations.
- Signed URL authorization boundary.
- Tests for artifact metadata and lineage.
- Local storage documentation.

## Files and Areas Expected to Change

- Backend infrastructure storage modules.
- Backend application artifact service.
- Backend tests.
- Development setup docs if local storage commands are added.

## Implementation Order

1. Define storage interface.
2. Implement local/S3-compatible adapter.
3. Implement artifact catalog service.
4. Implement lineage operations.
5. Add signed URL boundary with an explicit authorization interface or hook.
6. Add tests and validation commands.
7. Update docs and completion report.

## Technical Constraints

- Product code must access bytes through artifact authorization.
- Artifact metadata lives in Postgres; bytes live in object storage.
- Lineage must be recorded at artifact creation time.
- Storage implementation must be replaceable behind interface.

## Data Contracts

Contracts: `artifacts`, `artifact_lineage`, artifact kinds, producer metadata, checksum, retention metadata, signed URL authorization.

## Testing Strategy

- Unit tests: checksum, artifact metadata validation, lineage graph helpers.
- Integration tests: write/read/delete test object in local storage.
- Contract tests: artifact kind and lineage relationship enums.
- Migration tests: not applicable beyond P03 dependency.
- Failure-path tests: missing object, checksum mismatch, unauthorized access hook.
- Static analysis: yes.
- Linting: yes.
- Type checking: yes.

## Validation Commands

Use established backend test/static commands. Storage adapter commands must be documented only after local tooling exists.

## Acceptance Criteria

- Artifact service writes metadata and object bytes consistently.
- Artifact lineage can be created and queried.
- Checksums are calculated and stored.
- Unauthorized artifact download is denied by the access boundary.
- Storage tests cover failure cases.
- No trace ingestion or viewer UI is implemented.

## Definition of Done

- Storage and lineage deliverables complete.
- Tests and validation executed.
- Required docs and memory updated.
- Completion report produced.
- P05 and P06 remain unimplemented.

## Rollback and Recovery

Failed artifact writes must leave no dangling database row or must mark the artifact failed through a documented recovery path. Code rollback should not delete stored artifacts without explicit approval.

## Risks

- Metadata/object inconsistency: mitigate with transactional ordering and cleanup.
- Provider lock-in: mitigate with S3-compatible interface.
- Unauthorized access: mitigate with signed URL boundary tests.

## Documentation Updates Required

Every phase must update:

- [../MASTER_IMPLEMENTATION_PLAN.md](../MASTER_IMPLEMENTATION_PLAN.md)
- [../../memory/current-status.md](../../memory/current-status.md)
- [../../memory/completed-features.md](../../memory/completed-features.md)
- [../../memory/next-task.md](../../memory/next-task.md)

Phase-specific updates:

- [../../02-system/replay-and-versioning.md](../../02-system/replay-and-versioning.md) if lineage behavior changes.
- [../../08-development/setup.md](../../08-development/setup.md) if local storage setup changes.

## Completion Report Requirements

Use [../COMPLETION_REPORT_TEMPLATE.md](../COMPLETION_REPORT_TEMPLATE.md). Include artifact and lineage test evidence.

## Exit Criteria

P04 can move to `COMPLETE` when artifacts can be stored, cataloged, authorized, and traced through lineage.

Completion evidence: storage contracts, S3-compatible adapter, deterministic key policy, artifact catalog persistence, lineage reads/writes, signed read authorization boundary, MinIO round-trip validation, and backend tests passed on 2026-08-07. See [../reports/P04_COMPLETION_REPORT.md](../reports/P04_COMPLETION_REPORT.md).

## Next Phase Handoff

P05 can assume durable artifact operations exist for job and outbox workflows. P06 can assume trace artifacts can be stored.
