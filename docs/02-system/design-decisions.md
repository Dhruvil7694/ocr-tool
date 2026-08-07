# Design Decisions

## Decision 1: DocScope Is Observability, Not OCR

DocScope will ingest and compare outputs from many OCR and VLM systems instead of becoming dependent on one engine. This keeps the platform valuable for teams that already have custom pipelines.

Alternatives considered:

- Build a proprietary OCR engine first.
- Focus only on one cloud OCR provider.

Reason rejected: both options narrow the market and weaken the observability positioning.

## Decision 2: Store Immutable Run Artifacts

OCR runs, VLM responses, prompts, schemas, and validator outputs should be immutable once recorded. Corrections become new annotations, labels, or runs.

Reason: evaluation and audit workflows require reproducibility.

## Decision 3: Use Adapter Interfaces

OCR engines, AI providers, storage providers, and validators should be accessed through interfaces.

Reason: Document AI stacks change quickly, and DocScope must remain provider-neutral.

## Decision 4: Evidence-Cited AI Debugging

AI explanations must cite stored artifacts such as fields, boxes, validator results, prompt versions, or page spans.

Reason: unsupported AI summaries would reduce trust in an observability product.

## Decision 5: Human Feedback Is First-Class

Comments, labels, ground truth, and review decisions belong in the core data model.

Reason: production quality improves only when failure review feeds back into evaluation.

## Decision 6: MVP Is Trace-First, Not Engine-Execution-First

Decision: the MVP prioritizes canonical trace ingestion, artifact lineage, viewing, deterministic validators, datasets, and evaluation before executing arbitrary OCR engines inside DocScope.

Reason: customers can observe any existing pipeline by sending traces. Running provider jobs inside DocScope adds security, rate-limit, credential, sandboxing, and support burden before the observability loop is proven.

Alternatives considered: launching with many built-in OCR adapters. Rejected because it moves the product toward being an OCR broker rather than an observability platform.

## Decision 7: Replay Means Captured-Artifact Replay

Decision: DocScope replay reconstructs stored views and deterministic evaluations from retained artifacts and locked versions. It does not promise identical outputs from rerunning third-party models.

Reason: external OCR and VLM providers can change models, infrastructure, and nondeterministic behavior without notice.
