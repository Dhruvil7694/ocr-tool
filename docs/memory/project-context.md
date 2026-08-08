# Project Context

DocScope is an observability, evaluation, debugging, tracing, benchmarking, and monitoring platform for OCR, Vision Language Models, and Document AI pipelines.

It is not an OCR application. Its core value is helping teams understand, compare, and improve existing document-processing systems.

The product should feel like LangSmith, MLflow, and Weights & Biases adapted specifically for document understanding. Core artifacts include projects, documents, pages, artifacts, artifact lineage, prompt versions, schema versions, pipeline versions, plugin versions, OCR/VLM runs, bounding boxes, tables, datasets, dataset versions, ground-truth sets, metric definitions, metrics, validators, experiments, evaluation runs, validation results, error categories, comments, reports, users, and sessions.

Current implementation state: documentation foundation is complete and reviewed. P01 through P07 are complete, and P08 Evaluation Foundation and Validator DSL is the active `READY` phase. Application code should be written only inside the currently approved phase and only after following `docs/14-execution/IMPLEMENTATION_PROTOCOL.md`.
