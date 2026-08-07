# DocScope Documentation

DocScope is an observability platform for OCR, Vision Language Models, and Document AI pipelines. It helps teams trace document-processing runs, compare model outputs, evaluate extraction quality, debug layout failures, monitor production drift, and produce audit-ready reports.

This repository is intentionally documentation-first. The current phase defines the product, architecture, data model, implementation order, and operating model before application code is written.

## Documentation Map

- [Product](01-product/vision.md): vision, PRD, roadmap, glossary, and change history.
- [System](02-system/architecture.md): architecture, stack, standards, plugin model, replay/versioning, security, deployment, observability, and scaling.
- [Database](03-database/schema.md): canonical data model for projects, documents, runs, metrics, validators, users, and reports.
- [Backend](04-backend/api-spec.md): API, services, workers, OCR adapters, validation, and AI analysis.
- [Frontend](05-frontend/ui-overview.md): screens, routing, components, state, and design system.
- [Features](06-features/projects.md): feature specifications for projects, viewers, comparisons, evaluation, validators, rules, AI debugger, metrics, and reports.
- [UI](07-ui/wireframes.md): screen inventory, flows, and dashboard structure.
- [Development](08-development/setup.md): setup, local workflow, branching, testing, and release process.
- [Project Management](09-project-management/milestones.md): milestones, sprint plan, backlog, dependencies, and implementation order.
- [Reference](10-reference/terminology.md): terminology, resources, and competitor analysis.
- [Architecture Decisions](11-adr/0001-platform-boundaries.md): accepted and rejected system-level decisions.
- [Research](12-research/document-ai-observability.md): market and technical research assumptions.
- [Evaluation](13-evaluation/evaluation-methodology.md): benchmark datasets, metric definitions, ground truth, annotations, synthetic data, regression gates, and leaderboards.
- [Execution](14-execution/MASTER_IMPLEMENTATION_PLAN.md): phase-based implementation control, status model, prompt contract, and completion reporting.
- [Memory](memory/project-context.md): persistent project memory for future AI-assisted development.

## Product Principle

DocScope is not an OCR engine. It is the control plane around document intelligence systems. The platform must make failures visible, explainable, reproducible, measurable, and eventually preventable.

## Current Status

The product is in documentation and planning phase. No application code has been created yet. The next engineering step is defined in [memory/next-task.md](memory/next-task.md). Implementation should not begin until the architecture, database, API, and evaluation contracts in this documentation set are accepted as the baseline.
