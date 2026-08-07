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

## Project Scope

The organization and project identity required to access project-scoped domain records.

## Document Scope

The organization, project, and document identity required to access document-scoped domain records.

## Version Reference

An immutable reference to a versioned object such as a pipeline, prompt, schema, plugin, metric definition, dataset, ground-truth set, validator, or business rule.

## Provenance

The domain record of which producer type and version created an artifact, optionally including the producing execution, stage, or plugin version.

## Experiment

A named comparison of baseline and candidate pipeline versions against a dataset version and ground-truth set.

## Regression

A measurable quality decline compared with a prior pipeline version or baseline.
