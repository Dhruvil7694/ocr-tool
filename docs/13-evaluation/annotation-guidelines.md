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
