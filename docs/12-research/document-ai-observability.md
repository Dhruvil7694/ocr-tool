# Document AI Observability Research

## Market Assumption

Document AI teams increasingly combine OCR, VLMs, prompt chains, extraction schemas, validators, and human review. Existing observability tools are strong for LLM traces or ML experiments but weak at page-level evidence, bounding boxes, table structure, and business-rule validation.

## Technical Assumption

The hard problem is not only extracting text. It is proving why an extraction should be trusted. That requires lineage across source file, rendered pages, provider outputs, normalization, fields, tables, validators, metrics, comments, and reports.

## Competitive Gap

- LLM tracing tools lack document-native visual evidence.
- ML experiment trackers lack review workflows and page-level artifacts.
- OCR consoles lack cross-provider comparison and customer pipeline observability.
- Document review tools lack engineering-grade versioning and replay.

## Design Implication

DocScope should optimize first for canonical ingestion, artifact lineage, frozen dataset versions, deterministic evaluation, visual debugging, and extensibility. Broad built-in OCR execution is valuable later, but it is not the core wedge.
