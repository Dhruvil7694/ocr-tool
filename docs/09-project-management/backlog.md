# Backlog

## Epics

- Product shell and authentication.
- Project and document management.
- Trace ingestion.
- Artifact lineage and replay.
- Prompt, schema, plugin, and metric versioning.
- Document viewer.
- OCR comparison.
- Datasets, annotation, and ground truth.
- Validator engine.
- Evaluation and metrics.
- Regression gates and leaderboard.
- AI debugger.
- Reports.
- Enterprise security.

## High-Priority Stories

- As a user, I can create a project for a document type.
- As a user, I can upload a document and see rendered pages.
- As an engineer, I can ingest an external OCR trace through an API.
- As an engineer, I can trace a metric back to the original document and every intermediate artifact.
- As an ML engineer, I can create an experiment comparing baseline and candidate pipeline versions.
- As an engineer, I can inspect bounding boxes and extracted fields.
- As a reviewer, I can see validation failures and add comments.
- As an ML engineer, I can compare two pipeline versions.
- As a product manager, I can export an evaluation report.

## Complexity Guide

- Small: isolated UI or simple API endpoint.
- Medium: feature touching one backend service and one UI surface.
- Large: worker, data model, and UI flow together.
- Extra Large: evaluation, AI debugger, or enterprise security feature.
