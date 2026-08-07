# Glossary

## AI Debugger

The DocScope feature that analyzes failed runs and explains likely causes using cited evidence from OCR text, layout, fields, validators, prompts, and model outputs.

## Bounding Box

A rectangle identifying the page location of a word, line, field, table cell, signature, or other detected element.

## Document AI

Systems that understand documents by combining OCR, layout analysis, VLMs, extraction schemas, validation, and business rules.

## Evaluation Run

A benchmark execution that compares one or more pipeline versions against a dataset and produces metrics.

## Dataset Version

A frozen membership snapshot of a logical dataset. Benchmark results must refer to dataset versions, not mutable dataset names.

## OCR Run

One execution of an OCR or document-understanding engine against a document or page set.

## Pipeline Version

A stable identifier for a combination of OCR engine, prompts, schemas, validators, post-processing, and code version.

## Replay

Reconstruction of a previous DocScope evaluation or trace view from stored artifacts and versions. Replay means deterministic re-evaluation over captured artifacts; it does not guarantee third-party model providers will produce identical new outputs.

## Validator

A deterministic or model-assisted rule that checks whether extracted output is complete, consistent, formatted correctly, or business-valid.

## VLM

Vision Language Model. A model that can reason over images, page renderings, screenshots, and sometimes text together.
