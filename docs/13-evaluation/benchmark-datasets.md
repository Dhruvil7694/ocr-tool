# Benchmark Datasets

## Purpose

Benchmark datasets are logical document collections used to compare OCR engines, VLM prompts, schemas, validators, and full pipeline versions. A dataset name is mutable metadata; only a dataset version is a frozen benchmark input.

## Dataset Types

### Golden Dataset

Small, high-quality dataset reviewed by humans. Used for release gates and leaderboard comparisons.

### Regression Dataset

Documents that previously failed or exposed edge cases. Used to prevent known failures from returning.

### Production Sample Dataset

Representative sample from real production traffic, subject to privacy and retention controls. Used for drift monitoring and operational benchmarking.

### Stress Dataset

Documents intentionally selected for difficult properties: rotation, skew, handwriting, low contrast, dense tables, mixed languages, missing pages, scans, stamps, and unusual formats.

### Synthetic Dataset

Generated or programmatically modified documents used to test rare cases and controlled perturbations.

## Required Metadata

Each logical dataset records:

- Project id.
- Dataset name and description.
- Purpose: golden, regression, production sample, stress, synthetic, or custom.
- Owner.
- Privacy classification.

Each dataset version records:

- Document selection rule or explicit document ids.
- Document type.
- Source: human curated, production sample, imported, synthetic.
- Frozen timestamp.
- Selection hash.
- Document count.
- Compatible ground-truth set ids.
- Allowed evaluation metrics.

## Freezing Rule

A benchmark dataset version must be frozen before it can produce publishable evaluation results. After freezing, membership changes require a new dataset version. Ground-truth corrections require a new ground-truth set, not mutation of locked labels.

P09 implementation note: dataset versions are created and frozen in one atomic operation. There is no mutable draft dataset-version state in the P09 schema or API. Repeating the same `dataset_id`, `version_key`, document membership, and selection rule returns the existing frozen version; changing membership under the same `version_key` is rejected.

## Implemented API Contract

P09 exposes:

- `GET /api/v1/projects/{projectId}/datasets`
- `POST /api/v1/projects/{projectId}/datasets`
- `GET /api/v1/datasets/{datasetId}/versions`
- `POST /api/v1/datasets/{datasetId}/versions`
- `GET /api/v1/dataset-versions/{datasetVersionId}`
- `GET /api/v1/dataset-versions/{datasetVersionId}/documents`

Dataset creation requires `name`, `purpose`, optional `description`, and `created_by_user_id`.

Dataset-version creation requires `version_key`, explicit `document_ids`, optional `selection_rule`, and `created_by_user_id`. The stored selection rule includes sorted document ids for auditability, and the `selection_hash` is calculated over sorted document ids plus the canonical selection rule.

## Coverage Requirements

A dataset should report coverage by:

- Document subtype.
- Page count bucket.
- Source system.
- Language.
- Scan quality.
- Field coverage.
- Table coverage.
- Validator coverage.
- Error category coverage.

## Acceptance Criteria

- Evaluation reports disclose dataset id, dataset version id, ground-truth set id, freeze timestamp, selection hash, and coverage.
- Leaderboard results use frozen dataset versions only.
- Production samples are redacted or access-controlled according to project policy.
