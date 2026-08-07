# Entity Relationship Design

## Core Relationships

```mermaid
erDiagram
  ORGANIZATIONS ||--o{ PROJECTS : owns
  ORGANIZATIONS ||--o{ MEMBERSHIPS : grants
  USERS ||--o{ SESSIONS : owns
  USERS ||--o{ MEMBERSHIPS : has
  PROJECTS ||--o{ API_KEYS : exposes
  USERS ||--o{ COMMENTS : writes
  PROJECTS ||--o{ DOCUMENTS : contains
  PROJECTS ||--o{ DATASETS : defines
  DATASETS ||--o{ DATASET_VERSIONS : freezes
  DATASET_VERSIONS ||--o{ DATASET_VERSION_DOCUMENTS : contains
  DATASET_VERSIONS ||--o{ GROUND_TRUTH_SETS : labels
  GROUND_TRUTH_SETS ||--o{ GROUND_TRUTH_RECORDS : contains
  PROJECTS ||--o{ PIPELINE_VERSIONS : tracks
  PROJECTS ||--o{ PROMPT_VERSIONS : versions
  PROJECTS ||--o{ SCHEMA_VERSIONS : versions
  PLUGIN_PACKAGES ||--o{ PLUGIN_VERSIONS : releases
  PROJECTS ||--o{ VALIDATORS : defines
  PROJECTS ||--o{ REPORTS : produces
  DOCUMENTS ||--o{ PAGES : has
  DOCUMENTS ||--o{ OCR_RUNS : processed_by
  DOCUMENTS ||--o{ ARTIFACTS : stores
  PAGES ||--o{ ARTIFACTS : renders
  ARTIFACTS ||--o{ ARTIFACT_LINEAGE : parent
  ARTIFACTS ||--o{ ARTIFACT_LINEAGE : child
  OCR_RUNS ||--o{ BOUNDING_BOXES : emits
  OCR_RUNS ||--o{ EXTRACTED_FIELDS : extracts
  OCR_RUNS ||--o{ TABLES : extracts
  OCR_RUNS ||--o{ METRICS : measures
  OCR_RUNS ||--o{ AI_ANALYSES : explains
  OCR_RUNS ||--o{ VALIDATION_RESULTS : checked_by
  VALIDATORS ||--o{ VALIDATION_RESULTS : produces
  EXPERIMENTS ||--o{ EVALUATION_RUNS : groups
  EVALUATION_RUNS ||--o{ METRICS : aggregates
  EVALUATION_RUNS ||--o{ EVALUATION_ITEMS : includes
  ERROR_CATEGORIES ||--o{ VALIDATION_RESULTS : classifies
  DOCUMENTS ||--o{ COMMENTS : discussed_in
  REPORTS ||--o{ REPORT_METRICS : includes
  METRICS ||--o{ REPORT_METRICS : referenced_by
  PROJECTS ||--o{ AUDIT_LOGS : records
  PROJECTS ||--o{ JOBS : runs
```

## Notes

Organizations own users and projects. Projects are the primary product workspace. Documents hold file-level metadata. Pages hold page-level render and layout metadata. Artifacts catalog large storage objects and lineage. OCR runs are immutable processing attempts tied to pipeline, prompt, schema, and plugin versions. Dataset versions and ground-truth sets, not mutable dataset names, are the basis of benchmark reproducibility. Validators, experiments, and evaluation runs create quality evidence. Comments, reports, audit logs, and AI analyses make review and communication first-class.
