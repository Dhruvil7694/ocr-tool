# Synthetic Data

## Purpose

Synthetic data expands test coverage for rare, sensitive, or controlled document cases without depending entirely on production documents.

## Allowed Uses

- Regression testing.
- Validator fixtures.
- Layout stress tests.
- Table extraction edge cases.
- Privacy-safe demos.
- Controlled perturbation experiments.

## Generation Methods

- Template-based document generation.
- Programmatic field substitution.
- Image perturbation: rotation, skew, blur, noise, contrast, compression.
- Page manipulation: missing pages, duplicated pages, blank pages, wrong order.
- Table perturbation: merged cells, shifted columns, wrapped text, totals mismatch.

## Labeling

Synthetic documents must include ground truth generated from the source template. Perturbations must preserve or intentionally modify ground truth with an explicit record of the change.

## Risks

Synthetic data can overfit pipelines to artificial patterns. It should complement, not replace, human-reviewed real datasets.

## Storage

Synthetic documents must be tagged as synthetic and excluded from production-quality dashboards unless explicitly selected.
