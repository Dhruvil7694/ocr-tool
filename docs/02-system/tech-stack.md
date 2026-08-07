# Tech Stack

## Backend

- API: FastAPI.
- Workers: Celery with Redis broker.
- Database: Postgres.
- ORM: SQLAlchemy 2.x.
- Migrations: Alembic for Python.
- Object storage: S3-compatible storage.

## Frontend

- Framework: Next.js with App Router.
- Language: TypeScript.
- Styling: Tailwind CSS plus a small internal component system.
- Charts: Recharts or ECharts.
- Document canvas: PDF.js for rendering and overlay alignment.
- State: Server state with TanStack Query; local UI state with colocated hooks or lightweight stores.

## AI and OCR

- OCR adapters: customer traces first, then optional adapters for Tesseract, cloud OCR, and VLM providers.
- AI analysis: provider-agnostic LLM interface with prompt/version tracking.
- Evaluation: deterministic metrics implemented in backend workers.
- Extension runtime: Python package plugins for trusted internal deployments and sandboxed subprocess execution for customer-provided validator plugins.

## Infrastructure

- Deployment: Vercel for frontend, container platform for backend workers and API, managed Postgres, Redis, and object storage.
- Observability: OpenTelemetry traces, structured logs, metrics, and error reporting.
- CI: GitHub Actions.

## Rationale

The stack prioritizes document-processing libraries, backend worker maturity, frontend inspection quality, and operational clarity. Python is the backend baseline because OCR, PDF processing, evaluation, and AI tooling are strongest there. Provider-specific choices remain behind adapter interfaces.
