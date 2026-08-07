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
