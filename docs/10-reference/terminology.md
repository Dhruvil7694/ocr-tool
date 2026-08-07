# Terminology

## Run

A single execution of an OCR, VLM, or document AI pipeline against a document.

## Trace

The complete captured record of a run, including inputs, outputs, intermediate artifacts, prompts, model metadata, validations, timings, and errors.

## Dataset

A selected set of documents used for evaluation or monitoring.

## Dataset Version

A frozen snapshot of dataset membership used for reproducible evaluation.

## Ground Truth

Human-approved expected values used to calculate quality metrics.

## Ground Truth Set

A versioned and optionally locked collection of expected values for one dataset version and schema version.

## Field

A structured extracted value such as invoice number, date, total, customer name, or account number.

## Evidence

Stored artifacts that support a claim, validation result, AI explanation, comment, or report section.

## Artifact Lineage

The parent-child chain that connects source document, rendered pages, preprocessing outputs, raw traces, normalized traces, extracted fields, validations, metrics, and reports.

## Experiment

A named comparison of baseline and candidate pipeline versions against a dataset version and ground-truth set.

## Regression

A measurable quality decline compared with a prior pipeline version or baseline.
