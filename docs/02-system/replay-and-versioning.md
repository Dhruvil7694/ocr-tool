# Replay and Versioning

## Purpose

Replay is central to trust. A user should be able to open a run or benchmark months later and see the same captured evidence and deterministic evaluation result, subject to retention policy.

## Replay Guarantee

DocScope guarantees replay of:

- Original document artifacts.
- Rendered page artifacts.
- Raw trace artifacts.
- Normalized trace artifacts.
- Extracted fields, boxes, and tables.
- Prompt inputs and AI outputs.
- Validator inputs and outputs.
- Metric definitions and results.
- Report parameters and exports.

DocScope does not guarantee identical outputs from rerunning third-party OCR or VLM providers. Provider reruns are new runs.

## Required Versioned Objects

- Pipeline versions.
- Prompt versions.
- Schema versions.
- Plugin versions.
- Dataset versions.
- Ground-truth sets.
- Metric definition versions.
- Validator versions.
- Business-rule versions.
- Artifact versions and parent lineage.

## Artifact Lineage

Each artifact records parent artifact references and producer metadata. Example lineage:

Original PDF -> rendered page image -> preprocessed page image -> raw OCR response -> normalized trace -> extracted fields -> validation evidence -> report artifact.

## Replay Modes

### View Replay

Reconstructs the document viewer from stored artifacts, fields, boxes, tables, comments, validation results, and AI analyses.

### Evaluation Replay

Recomputes metrics from frozen dataset version, locked ground-truth set, selected run artifacts, validator versions, and metric definitions.

The P11 implementation supports exact evaluation replay only. It resolves the source evaluation manifest, source evaluation items, retained raw and normalized trace artifacts, validator IDs and recorded validator versions, metric-definition IDs, dataset version, ground-truth set, and pipeline-version IDs by immutable identity. Missing or invalid required artifact references produce `partially_replayable`; missing evaluation items or validator evidence produce `insufficient_evidence`; missing manifests, locked/frozen inputs, metric definitions, pipeline versions, or validator-version matches produce `not_replayable`.

Replay results are stored as evaluation runs with replay metadata in the immutable run manifest, replayed document items in `evaluation_items`, and recomputed aggregate metrics in `metrics`. P11 does not create a parallel replay table and does not duplicate retained artifacts.

### AI Analysis Replay

P12 stores each AI failure analysis as an immutable `ai_analyses` row with prompt version, prompt execution, input artifact ID, output artifact ID, evidence-pack hash, model metadata, structured output, citations, token usage, and cost metadata when available. Regenerating an explanation is not exact replay; it creates a new analysis record and prompt execution. Historical AI analyses remain auditable from the stored evidence refs and prompt/version metadata.

### Provider Rerun

Runs a provider again using stored configuration. This creates a new run and is never treated as replay.

## Retention

If required artifacts are deleted by retention policy, replay status becomes partial. The UI must show which artifacts are unavailable.
