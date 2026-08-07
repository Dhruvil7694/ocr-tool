# Roadmap

## Phase 1: Foundation

Focus: product shell, data model, authentication, project management, document storage, artifact catalog, canonical trace ingestion, and deterministic evaluation foundations.

Key outcomes:

- Project and user model.
- Document upload and page extraction.
- API contract for external pipeline traces.
- Dataset-version and ground-truth-version model.
- Prompt, metric, plugin, and artifact versioning model.
- Initial dashboard with run counts, status, and baseline quality cards.
- Baseline security, logging, and audit trail.

## Phase 2: OCR

Focus: OCR/VLM run capture, comparison, layout visualization, and adapter plugin contracts.

Key outcomes:

- OCR run detail pages.
- Bounding-box overlays.
- Text confidence heatmaps.
- Reading order inspection.
- Adapter plugin SDK for internal execution after trace ingestion is stable.
- Generic HTTP adapter for providers that can be configured without product code changes.

## Phase 3: Evaluation

Focus: datasets, metrics, validators, benchmark runs, and quality reports.

Key outcomes:

- Ground-truth dataset support.
- Field-level and document-level metrics.
- Validator plugin runtime.
- Evaluation runs across pipeline versions.
- Regression detection and benchmark reports.

## Phase 4: AI Assistant

Focus: evidence-cited debugging and failure explanation.

Key outcomes:

- AI debugger for run failures.
- Error-category suggestions.
- Prompt and schema diff summaries.
- Recommended next investigations.
- Guardrails requiring citations to stored artifacts.

## Phase 5: Enterprise

Focus: production monitoring, governance, collaboration, and scale.

Key outcomes:

- SSO, roles, audit exports, and retention controls.
- Customer-level environments and data residency support.
- Alerting for quality, cost, latency, and drift.
- Advanced reporting and scheduled benchmark jobs.
- Plugin marketplace for validators and adapters.
