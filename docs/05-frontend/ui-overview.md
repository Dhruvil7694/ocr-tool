# UI Overview

## Product Shape

The DocScope UI is a workbench for inspecting and improving document AI systems. It should feel dense, precise, and operational, closer to LangSmith or W&B than a consumer file viewer.

## Primary Screens

- Dashboard: project health, run volume, quality trends, alerts, and recent failures.
- Projects: project list, document types, environments, and members.
- Document Upload: file upload, metadata capture, and processing status.
- Viewer: document pages with OCR text, boxes, tables, fields, validators, and comments.
- OCR Compare: side-by-side comparison of runs, engines, and pipeline versions.
- Evaluation: benchmark creation, run status, metrics, and regressions.
- Datasets and Annotation: logical datasets, frozen dataset versions, ground-truth sets, field labels, coverage, and reviewer guidance.
- Metrics: quality, latency, cost, drift, and error category dashboards.
- Reports: generated reports, exports, and sharing controls.
- Settings: project configuration, API keys, validators, members, and retention.
- AI Assistant: evidence-cited debugging and investigation guidance.

## Layout

Use a persistent left navigation, project switcher, top context bar, and content area optimized for tables, charts, and inspection panels.

## Interaction Principles

- Every metric should be drillable.
- Every AI explanation should link to evidence.
- Every comparison should preserve context.
- Review actions should be visible in the same place as the document evidence.
- Dataset and annotation work must expose coverage and disagreement status before an evaluation is trusted.
