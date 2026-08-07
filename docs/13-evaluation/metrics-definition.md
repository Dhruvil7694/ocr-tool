# Metrics Definition

## Metric Principles

- Metrics must be deterministic for the same run, ground truth, and configuration.
- Metrics must be linked to supporting documents and fields.
- Metrics must separate missing values, wrong values, format errors, and unsupported ground truth.
- Metric definitions are versioned. A formula or aggregation change creates a new metric-definition version.

## Field Metrics

### Field Presence Rate

Percentage of required fields that were extracted.

Formula: `present_required_fields / total_required_fields`.

### Exact Match Accuracy

Percentage of fields whose raw extracted value exactly matches ground truth.

### Normalized Match Accuracy

Percentage of fields whose normalized value matches ground truth after configured normalization such as date parsing, whitespace normalization, currency normalization, and case folding.

### Type Correctness

Percentage of fields whose extracted value can be parsed into the expected type.

## Table Metrics

### Cell Accuracy

Percentage of expected table cells matched after row and column alignment.

### Row Completeness

Percentage of expected rows detected with required cells.

### Table Structure Score

Weighted score across row count, column count, merged cells, cell order, and bounding-box overlap.

## Layout Metrics

### Bounding Box IoU

Intersection-over-union between predicted and expected boxes for fields or regions where ground-truth boxes exist.

### Reading Order Score

Normalized sequence agreement between expected and extracted text order.

## Validation Metrics

### Validator Pass Rate

Percentage of validator executions that passed.

### Critical Failure Rate

Percentage of documents with at least one critical validation failure.

## Operational Metrics

- Latency per document.
- Latency per page.
- Cost per document.
- Cost per successful extraction.
- Retry rate.
- Provider failure rate.

## Aggregation

Aggregate metrics should be weighted by document unless explicitly labeled as field-weighted or page-weighted. Reports must disclose weighting.

## Metric Version Record

Each metric definition version records:

- Name.
- Version key.
- Formula description or executable formula artifact.
- Input requirements.
- Unit.
- Aggregation mode.
- Normalization rules.
- Exclusion rules.
- Test fixtures.

## Missing and Ambiguous Values

Missing extraction, unsupported ground truth, ambiguous human labels, and invalid field types are separate result classes. They must not be collapsed into a single incorrect value bucket.
