# Feature: Reports

## Purpose

Reports package DocScope evidence for customers, leadership, compliance, and engineering review.

## Report Types

- Evaluation Report: benchmark results across versions.
- Production Quality Report: production health over time.
- Audit Report: trace, validation, and human review evidence.
- Customer Summary: high-level quality and improvement narrative.

## Sections

- Executive summary.
- Dataset or production scope.
- Quality metrics.
- Error categories.
- Representative failures.
- Validation results.
- Recommendations.
- Appendix with evidence links.

## Acceptance Criteria

- Reports are reproducible from stored parameters.
- Generated artifacts are stored securely.
- Report exports can redact sensitive text.
- Reports disclose dataset version, ground-truth set, pipeline versions, prompt versions, schema versions, validator versions, metric definitions, plugin versions, and replay completeness.
