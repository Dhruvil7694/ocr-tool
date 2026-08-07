# Backend Services

## ProjectService

Creates projects, manages settings, validates membership, and enforces project-level authorization.

## DocumentService

Handles upload initiation, checksum calculation, metadata storage, page count detection, and page-render job dispatch.

## ArtifactCatalogService

Stores artifact bytes through the storage boundary, records artifact catalog metadata, writes parent-child lineage edges, and generates signed access only after an authorization hook approves the request.

## PageRenderService

Converts PDFs and images into page images, thumbnails, and display metadata used by the viewer.

## TraceIngestionService

Accepts external OCR/VLM traces, validates schema, normalizes provider output, stores raw artifacts, records artifact lineage, and creates immutable run records.

## OcrRunService

Manages internally executed OCR adapters and stores results in the same normalized shape as externally ingested traces.

## ValidationService

Selects enabled validators, executes them by scope, stores results, classifies errors, and emits validation events.

## EvaluationService

Creates benchmark jobs, selects frozen dataset versions and locked ground-truth sets, compares pipeline versions, computes metrics from metric-definition versions, and stores aggregates.

## MetricsService

Calculates dashboard and evaluation metrics from immutable run and validation records.

## ReportService

Builds customer, audit, evaluation, and production-quality reports from stored artifacts.

## AiDebugService

Collects relevant evidence, requests model analysis, validates citations, and stores explanations.

## ExtensionService

Registers trusted plugin packages and plugin versions, validates manifests, manages enablement, and exposes plugin metadata to workers.

## ReplayService

Reconstructs run views and recomputes evaluations from retained artifacts and locked versions.
