# System Architecture

## Architectural Style

DocScope uses Clean Architecture with explicit boundaries between presentation, application workflows, domain rules, and infrastructure integrations. The architecture is optimized for trace ingestion, artifact lineage, deterministic evaluation, and pluggable analysis rather than for running every document AI pipeline inside DocScope.

## Bounded Contexts

- Identity and Access: organizations, users, sessions, memberships, API keys, audit logs.
- Projects and Documents: projects, documents, pages, artifacts, comments.
- Trace and Runs: pipeline versions, prompt versions, OCR/VLM runs, extracted fields, boxes, tables, lineage.
- Evaluation: datasets, dataset versions, ground truth, metrics, experiments, regression gates, leaderboards.
- Extensions: OCR adapters, validator plugins, business-rule templates, plugin packages.
- AI Debugging: evidence packs, prompt executions, model outputs, citations, explanations.

Bounded contexts may share identifiers, but they should not share mutable internal models. Application services translate between contexts.

## Layers

### Presentation

The presentation layer includes the web application, API controllers, request validation, response formatting, and realtime event delivery. It does not contain domain rules.

### Application

The application layer coordinates use cases such as creating projects, ingesting traces, running validators, launching evaluations, and generating reports.

### Domain

The domain layer models projects, documents, runs, pages, fields, metrics, validators, error categories, comments, and reports. It contains business invariants and domain services.

### Infrastructure

The infrastructure layer provides database repositories, object storage, queues, OCR adapters, AI providers, email, telemetry exporters, and authentication integrations.

## Dependency Flow

Dependencies point inward:

Presentation -> Application -> Domain

Infrastructure implements interfaces defined by Application or Domain. Domain code must not import web frameworks, database clients, queue clients, or provider SDKs.

Infrastructure must also not define the canonical document model. Provider-specific payloads are normalized into domain-owned contracts before they are used by validators, metrics, AI debugging, or UI views.

## Service Layer

Application services own use-case orchestration:

- ProjectService manages project lifecycle and membership checks.
- DocumentService handles upload, page extraction, and document metadata.
- TraceIngestionService normalizes external pipeline traces.
- EvaluationService creates reproducible benchmark jobs.
- ValidationService executes validators and stores results.
- ReportService compiles shareable reports.
- AiDebugService produces evidence-cited analysis.
- ExtensionService registers adapter and validator packages without changing core domain code.
- ReplayService reconstructs run views and evaluation results from captured artifacts and locked versions.

## Repository Pattern

Repositories hide persistence details behind interfaces. Examples include ProjectRepository, DocumentRepository, RunRepository, MetricRepository, ValidatorRepository, and ReportRepository.

Repository methods must be scoped by tenant and project where applicable. A repository method that fetches a document, run, validator, report, or comment without authorization context is considered unsafe. Hot paths should expose query-specific methods rather than generic unbounded list methods.

## Dependency Injection

Services receive repositories, adapters, clocks, id generators, queue clients, and telemetry clients through constructors. This keeps tests deterministic and makes provider changes low-risk.

## Event System

Domain and application events decouple workflows:

- DocumentUploaded
- PagesExtracted
- TraceIngested
- OcrRunCompleted
- ValidationRunCompleted
- EvaluationRunCompleted
- ReportGenerated
- QualityRegressionDetected
- PluginVersionRegistered
- DatasetVersionFrozen
- PromptVersionRegistered
- ArtifactCreated

Events are persisted before dispatch where consistency matters.

Events use an outbox table for durable dispatch. Workers acknowledge events only after related database writes and artifact uploads are complete. The outbox is part of the first implementation milestone because missing event durability would make trace ingestion and evaluation unreliable.

## Async Jobs

Workers handle page rendering, OCR adapter execution, trace normalization, validation, evaluation, metric aggregation, report generation, and AI debugger analysis. Jobs must be idempotent and retry-aware.

Every job stores `job_type`, `resource_type`, `resource_id`, `project_id`, `attempt`, `status`, `started_at`, `completed_at`, `error_category`, and `correlation_id`. Long-running jobs emit progress events that are derived from real completed steps, never from timers.

## Storage

Postgres stores structured metadata, lineage, versions, authorization, audit records, jobs, and metrics. Object storage stores original files, page images, extracted artifacts, exported reports, prompt inputs, model outputs, and large JSON traces. Search indexes can be added for full-text and semantic search.

Artifacts are addressed through an `artifacts` catalog table with parent-child lineage. Product code reads artifact metadata from Postgres and retrieves bytes from storage only when the caller is authorized.

## OCR Adapter Pattern

Each executable OCR or VLM provider implements a common adapter interface:

- Accepts document or page input.
- Returns normalized text blocks, bounding boxes, tables, confidence, language, and provider metadata.
- Preserves raw provider output for audit and replay.

Adapters are not allowed to write directly to domain tables. They return provider output and normalization metadata to application services, which perform validation, persistence, lineage recording, and event emission.

DocScope can support new OCR engines without core code changes only when one of these is true:

- The customer sends traces through the canonical ingestion API.
- The provider can be configured through the generic HTTP adapter.
- A signed adapter plugin implementing the SDK is installed and enabled.

If a provider requires a new integration shape that the SDK cannot express, a platform SDK change is required and must be treated as a product change.

## Validator Plugin Architecture

Validators implement a stable contract with input scope, configuration schema, execution method, severity mapping, result evidence, and deterministic-version metadata. Deterministic validators run first; model-assisted validators run only when configured.

Validator plugins run with bounded inputs, explicit timeouts, and no direct database access. They receive a read-only evidence bundle and return structured results. This keeps plugins testable and prevents a validator from becoming an undocumented application service.

Custom validators do not require core system changes when they can be expressed with the validator DSL or packaged as sandboxed validator plugins. Custom validators that need privileged database access or arbitrary external network calls are rejected from the plugin model and must be implemented as audited business-rule integrations.

## AI Analysis Pipeline

AI analysis gathers artifacts, selects relevant evidence, builds a constrained prompt, requests analysis, validates citations, and stores the final explanation with trace links. The assistant may suggest likely causes, but it cannot overwrite ground-truth labels.

AI analysis is explanatory, not authoritative. The architecture must permit "insufficient evidence" results because not every failure can be explained from captured traces.

## Replay and Reproducibility

DocScope guarantees deterministic replay of captured artifacts, normalized outputs, validators, metrics, reports, and evaluation results when retention policy preserves required artifacts. It does not guarantee bit-identical reruns of external OCR or VLM providers. See [replay-and-versioning.md](replay-and-versioning.md).

## Future Horizontal Scaling

The API, workers, and scheduler are stateless. Scaling is achieved through independent worker pools for rendering, OCR, validation, evaluation, reporting, and AI analysis. Object storage and Postgres remain the durable source of truth.

The first scaling boundary is by queue type. The second is by organization or project partition for enterprise customers with high document volume. Evaluation workloads must be isolated from production ingestion workloads so benchmarks cannot delay customer processing.
