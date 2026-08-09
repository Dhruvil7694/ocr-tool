# Project Context

DocScope is an observability, evaluation, debugging, tracing, benchmarking, and monitoring platform for OCR, Vision Language Models, and Document AI pipelines.

It is not an OCR application. Its core value is helping teams understand, compare, and improve existing document-processing systems.

The product should feel like LangSmith, MLflow, and Weights & Biases adapted specifically for document understanding. Core artifacts include projects, documents, pages, artifacts, artifact lineage, prompt versions, schema versions, pipeline versions, plugin versions, OCR/VLM runs, bounding boxes, tables, datasets, dataset versions, ground-truth sets, metric definitions, metrics, validators, experiments, evaluation runs, validation results, error categories, comments, reports, users, and sessions.

Current implementation state: P01 through P13 are complete. The MVP implementation baseline is `5e136d9b2f98b443553fc9927e29166ffea86fea` and the MVP baseline tag is `docscope-mvp-v1`.

A whole-system release-readiness audit was completed and frozen in Git at audit commit `c4a4953c0e94a496b9737ea2ad968b9ad539d957` with annotated tag `docscope-mvp-v1-audit`. The audit recommendation is `NOT READY`.

Release remediation planning exists under `docs/16-release-remediation/`. This is not P14. R01 Quality Gates is `COMPLETE`; R02 Access Control is `READY`; R03 Public Bootstrap Workflow, R04 Experiment / Replay Workflow Closure, and R05 Release Verification are `PLANNED`.

Application code should be changed only inside an approved remediation work package and only after following `docs/16-release-remediation/REMEDIATION_PROTOCOL.md`.
