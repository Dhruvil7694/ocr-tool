# User Flows

## Upload and Inspect Document

1. User opens a project.
2. User uploads a document and enters metadata.
3. Rendering worker creates page images.
4. User opens viewer.
5. User selects a run or ingests a trace.
6. User inspects boxes, fields, validators, and comments.

## Compare Pipeline Versions

1. User opens a document.
2. User chooses OCR Compare.
3. User selects two pipeline versions.
4. System displays visual, field, table, and metric differences.
5. User opens linked validation failures.

## Run Evaluation

1. User selects an experiment or creates one.
2. User selects a frozen dataset version.
3. User selects a locked ground-truth set.
4. User selects baseline and candidate pipeline versions.
5. User configures metrics and validators.
6. System queues evaluation.
7. User monitors progress.
8. User reviews regressions, lineage, and exports a report.

## Debug Failure With AI

1. User opens a failed validation result.
2. User starts AI Debugger.
3. System gathers evidence.
4. AI returns cited observations and likely causes.
5. User labels the issue or creates follow-up work.
