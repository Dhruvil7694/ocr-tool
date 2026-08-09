# Decisions

## DocScope Is Not OCR

Decision: DocScope observes and evaluates OCR/VLM/document AI pipelines rather than replacing them.

Reason: customers already use varied engines and need a neutral system of record.

Alternatives considered: building a proprietary OCR engine first or focusing on one cloud provider. Both were rejected because they limit the platform.

## Clean Architecture

Decision: use presentation, application, domain, and infrastructure layers.

Reason: provider adapters, workers, validators, and AI engines need clear boundaries to stay maintainable.

## Immutable Runs

Decision: OCR runs and evaluation runs are immutable records.

Reason: reproducibility, auditability, and benchmark trust require stable artifacts.

## Evidence-Cited AI

Decision: AI debugger output must cite stored evidence.

Reason: observability products must build trust through inspectable facts.

## Trace-First MVP

Decision: implement canonical trace ingestion and deterministic evaluation before internal OCR/VLM provider execution.

Reason: customers can observe existing pipelines immediately, and provider execution adds security and operational complexity that is not required for the first observability loop.

## Versioned Replay

Decision: exact replay means reconstruction from retained artifacts and locked versions. Provider reruns create new runs.

Reason: external OCR, VLM, and LLM providers are not fully controllable or deterministic.

## Documentation-Driven Execution Control

Decision: all implementation work is controlled by one master implementation plan, stable phase IDs, phase-level scope control, mandatory completion reports, documentation-driven AI execution, and explicit status transitions.

Reason: future Codex sessions must remain synchronized with the same architecture, dependencies, active phase, and forbidden-work boundaries.

Consequences:

- `docs/14-execution/MASTER_IMPLEMENTATION_PLAN.md` is the implementation source of truth.
- Exactly one phase may be `READY` at the start of implementation.
- Phase completion requires acceptance criteria evidence and memory updates.
- Architecture deviations require change control and may require ADR updates.

## P01 Tooling Baseline

Decision: use Python 3.13 with `pyproject.toml` for the FastAPI and Celery skeleton, npm with a committed `package-lock.json` for the Next.js frontend shell, Docker Compose for local infrastructure, and Alembic for migration control.

Reason: P01 needs a small, executable foundation with repeatable validation commands before product behavior is added.

Consequences:

- Backend validation runs through ruff, mypy, pytest, Alembic, and Celery bootstrap commands.
- Frontend validation runs through `npm.cmd` scripts on Windows.
- Next.js was kept current at 16.3.0 after audit showed high-severity findings in the initially installed Next.js 15 dependency tree.
- Docker builds must use the root `.dockerignore`; generated folders such as `.venv`, `.next`, and `node_modules` must never enter the build context.

## Local Postgres Port

Decision: map the local DocScope Postgres container to host port `15432` while keeping the internal Compose address at `postgres:5432`.

Reason: developer machines may already have one or more Postgres listeners on `5432`, which can make host-side readiness and migration checks target the wrong service.

Consequences:

- Local `DOCSCOPE_DATABASE_URL` uses `localhost:15432`.
- Compose service-to-service URLs still use `postgres:5432`.
- Setup and local-development docs must preserve this distinction.

## P02 Domain Package Boundary

Decision: place the P02 core domain in `apps/api/docscope_domain` as a pure Python package with no imports from `docscope_api`, FastAPI, SQLAlchemy, Alembic, Celery, Redis, boto3, storage SDKs, or HTTP clients.

Reason: P02 needs stable domain meaning before P03 persistence exists, and the P01 packaging baseline already discovers Python packages under `apps/api`.

Consequences:

- `pyproject.toml` type checking includes both `docscope_api` and `docscope_domain`.
- Repository definitions are Protocol interfaces only; P03 owns concrete persistence implementations.
- Domain entities expose provenance, artifact lineage, lifecycle state, and version references without storage paths, database annotations, API schemas, or worker behavior.
- Import-boundary tests must fail if framework or infrastructure imports enter `docscope_domain`.

## P03 Persistence Identifier Strategy

Decision: store DocScope entity identifiers as bounded strings in the P03 Postgres schema.

Reason: P02 typed identifiers are framework-independent stable strings rather than UUID-only values. Persistence must round-trip those identifiers without changing domain meaning.

Consequences:

- Primary and foreign keys use `String(128)` in SQLAlchemy metadata.
- Mapping helpers convert persistence rows back into the correct typed domain identifiers.
- Future migration to UUID-only identifiers would require an ADR and compatibility migration.

## P03 Frozen Migration Snapshot

Decision: Alembic revision `20260807_0002` imports a frozen P03 schema snapshot instead of the live runtime schema metadata.

Reason: committed migrations must remain deterministic when future phases evolve the active persistence model.

Consequences:

- Runtime schema metadata lives in `docscope_api.infrastructure.database.schema`.
- The migration snapshot lives in `docscope_api.infrastructure.database.schema_snapshots.p03_core`.
- Future schema changes must create new migrations rather than editing the P03 snapshot.

## P04 Artifact Storage Boundary

Decision: expose artifact bytes through application-facing storage and catalog contracts while keeping S3/MinIO implementation details inside `docscope_api.infrastructure.storage`.

Reason: later phases need durable artifact operations without coupling domain, APIs, jobs, or replay logic to vendor SDK objects, raw object keys, or bucket semantics.

Consequences:

- Domain artifact entities still contain no storage locator, bucket, object key, or SDK dependency.
- Storage locators are opaque application values and are generated by a deterministic infrastructure key policy.
- Signed access requires an explicit authorization hook before URL generation.
- Artifact catalog persistence remains narrow to `artifacts` and `artifact_lineage`; broad product repositories and workflows remain later-phase work.

## Permanent Implementation Protocol

Decision: future DocScope implementation prompts will use `docs/14-execution/IMPLEMENTATION_PROTOCOL.md` as the permanent AI-assisted execution contract and remain phase-specific instead of repeating the full workflow in each prompt.

Reason: P01 through P04 established a stable pattern for phase-scoped implementation, validation, completion reporting, separate Git handoff, annotated phase tags, and branch preparation. A permanent protocol reduces prompt duplication while keeping the same controls.

Consequences:

- `PROMPT_CONTRACT.md` now defines concise prompt shape rather than duplicating permanent rules.
- Future implementation sessions must read and follow `IMPLEMENTATION_PROTOCOL.md`.
- Implementation and Git handoff remain separate unless explicitly combined by the user.
- Phase prompts should specify active phase, phase document, unusual constraints, and the instruction to follow the protocol.

## Release Remediation Is Not P14

Decision: MVP release-readiness remediation uses R01-R05 work-package IDs under `docs/16-release-remediation/` rather than creating P14.

Reason: P01-P13 define the completed MVP implementation baseline. The release audit found blockers that must be remediated before release, but those blockers should stay mapped to audit findings rather than becoming a new product roadmap phase.

Consequences:

- R01-R05 are release-remediation work packages, not product phases.
- Every remediation change must map to one or more RR findings.
- R01 Quality Gates completed first and moved R02 Access Control to `READY`.
- R03-R05 remain `PLANNED`.
- R02-R05 implementation has not begun.
