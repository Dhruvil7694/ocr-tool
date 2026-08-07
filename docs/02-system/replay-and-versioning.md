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

### Provider Rerun

Runs a provider again using stored configuration. This creates a new run and is never treated as replay.

## Retention

If required artifacts are deleted by retention policy, replay status becomes partial. The UI must show which artifacts are unavailable.
