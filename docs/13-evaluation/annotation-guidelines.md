# Annotation Guidelines

## Purpose

Annotation guidelines make human labels consistent enough for trustworthy evaluation.

## General Rules

- Label the value visible in the document, not what downstream systems might infer.
- Preserve original text for exact-match fields.
- Provide normalized values when the schema requires them.
- Mark missing fields as missing rather than blank.
- Use comments for ambiguity.

## Field Annotation

Annotators should capture:

- Field key.
- Raw visible value.
- Normalized value.
- Page number.
- Bounding box when layout evaluation is enabled.
- Confidence in label quality.

## Table Annotation

Annotators should preserve row order, column labels, merged cells, and blank cells when they affect meaning.

## Disagreement Handling

When two reviewers disagree, a lead reviewer resolves the label. The resolved label stores reviewer ids, resolution reason, and timestamp.

## Quality Control

Datasets should track annotation coverage, unresolved disagreements, low-confidence labels, and fields without bounding boxes.

## P09 Annotation Lifecycle

P09 supports the persistence foundation for annotation rather than full reviewer workflow:

- Create a ground-truth set for a frozen dataset version and schema version.
- Import or upsert field-level records while the set is `draft`.
- Inspect coverage to find unlabeled documents and missing field records.
- Lock the set when labels are ready for reproducible evaluation.
- Create a new ground-truth set version for corrections after lock.

P09 does not implement reviewer assignment, adjudication queues, AI-assisted annotation, or table-specific scoring. Those workflows must build on the immutable `locked` ground-truth set contract.
