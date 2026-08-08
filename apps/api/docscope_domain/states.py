"""Domain lifecycle states and controlled transition rules."""

from enum import StrEnum

from docscope_domain.errors import InvalidStateTransition


class ProjectEnvironment(StrEnum):
    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"
    BENCHMARK = "benchmark"


class DocumentType(StrEnum):
    INVOICE = "invoice"
    STATEMENT = "statement"
    CONTRACT = "contract"
    FORM = "form"
    DRAWING = "drawing"
    CUSTOM = "custom"


class DocumentStatus(StrEnum):
    UPLOADED = "uploaded"
    RENDERING = "rendering"
    PARTIALLY_READY = "partially_ready"
    READY = "ready"
    FAILED = "failed"
    ARCHIVED = "archived"


class PageRenderStatus(StrEnum):
    QUEUED = "queued"
    RENDERING = "rendering"
    READY = "ready"
    FAILED = "failed"


class PipelineExecutionStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELED = "canceled"


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELED = "canceled"


class ArtifactKind(StrEnum):
    ORIGINAL_DOCUMENT = "original_document"
    PAGE_IMAGE = "page_image"
    THUMBNAIL = "thumbnail"
    RAW_TRACE = "raw_trace"
    NORMALIZED_TRACE = "normalized_trace"
    TABLE_CELLS = "table_cells"
    REPORT_EXPORT = "report_export"
    PROMPT_INPUT = "prompt_input"
    AI_OUTPUT = "ai_output"


class ArtifactLineageRelationship(StrEnum):
    RENDERED_FROM = "rendered_from"
    PREPROCESSED_FROM = "preprocessed_from"
    NORMALIZED_FROM = "normalized_from"
    EXTRACTED_FROM = "extracted_from"
    VALIDATED_FROM = "validated_from"
    REPORTED_FROM = "reported_from"


class ProducerType(StrEnum):
    UPLOAD = "upload"
    RENDERER = "renderer"
    PREPROCESSOR = "preprocessor"
    TRACE_INGESTION = "trace_ingestion"
    ADAPTER_PLUGIN = "adapter_plugin"
    VALIDATOR_PLUGIN = "validator_plugin"
    AI_DEBUGGER = "ai_debugger"
    REPORTER = "reporter"


class VersionKind(StrEnum):
    PIPELINE = "pipeline"
    PROMPT = "prompt"
    SCHEMA = "schema"
    PLUGIN = "plugin"
    METRIC_DEFINITION = "metric_definition"
    DATASET = "dataset"
    GROUND_TRUTH = "ground_truth"
    VALIDATOR = "validator"
    BUSINESS_RULE = "business_rule"


class JobType(StrEnum):
    RENDERING = "rendering"
    INGESTION = "ingestion"
    OCR = "ocr"
    VALIDATION = "validation"
    EVALUATION = "evaluation"
    AI_DEBUG = "ai_debug"
    REPORTING = "reporting"


class ResourceType(StrEnum):
    PROJECT = "project"
    DOCUMENT = "document"
    PAGE = "page"
    ARTIFACT = "artifact"
    PIPELINE_EXECUTION = "pipeline_execution"
    EVALUATION_RUN = "evaluation_run"
    REPORT = "report"


_DOCUMENT_TRANSITIONS: dict[DocumentStatus, frozenset[DocumentStatus]] = {
    DocumentStatus.UPLOADED: frozenset(
        {DocumentStatus.RENDERING, DocumentStatus.FAILED, DocumentStatus.ARCHIVED}
    ),
    DocumentStatus.RENDERING: frozenset(
        {DocumentStatus.PARTIALLY_READY, DocumentStatus.READY, DocumentStatus.FAILED}
    ),
    DocumentStatus.PARTIALLY_READY: frozenset(
        {DocumentStatus.READY, DocumentStatus.FAILED, DocumentStatus.ARCHIVED}
    ),
    DocumentStatus.READY: frozenset({DocumentStatus.ARCHIVED}),
    DocumentStatus.FAILED: frozenset({DocumentStatus.ARCHIVED}),
    DocumentStatus.ARCHIVED: frozenset(),
}

_PAGE_TRANSITIONS: dict[PageRenderStatus, frozenset[PageRenderStatus]] = {
    PageRenderStatus.QUEUED: frozenset({PageRenderStatus.RENDERING, PageRenderStatus.FAILED}),
    PageRenderStatus.RENDERING: frozenset({PageRenderStatus.READY, PageRenderStatus.FAILED}),
    PageRenderStatus.FAILED: frozenset({PageRenderStatus.QUEUED}),
    PageRenderStatus.READY: frozenset(),
}

_RUN_TRANSITIONS: dict[PipelineExecutionStatus, frozenset[PipelineExecutionStatus]] = {
    PipelineExecutionStatus.QUEUED: frozenset(
        {PipelineExecutionStatus.RUNNING, PipelineExecutionStatus.CANCELED}
    ),
    PipelineExecutionStatus.RUNNING: frozenset(
        {
            PipelineExecutionStatus.SUCCEEDED,
            PipelineExecutionStatus.FAILED,
            PipelineExecutionStatus.CANCELED,
        }
    ),
    PipelineExecutionStatus.SUCCEEDED: frozenset(),
    PipelineExecutionStatus.FAILED: frozenset(),
    PipelineExecutionStatus.CANCELED: frozenset(),
}

_JOB_TRANSITIONS: dict[JobStatus, frozenset[JobStatus]] = {
    JobStatus.QUEUED: frozenset({JobStatus.RUNNING, JobStatus.CANCELED}),
    JobStatus.RUNNING: frozenset(
        {JobStatus.QUEUED, JobStatus.SUCCEEDED, JobStatus.FAILED, JobStatus.CANCELED}
    ),
    JobStatus.SUCCEEDED: frozenset(),
    JobStatus.FAILED: frozenset(),
    JobStatus.CANCELED: frozenset(),
}


def ensure_transition(
    current: DocumentStatus | PageRenderStatus | PipelineExecutionStatus | JobStatus,
    target: DocumentStatus | PageRenderStatus | PipelineExecutionStatus | JobStatus,
) -> None:
    allowed: frozenset[object]
    if isinstance(current, DocumentStatus) and isinstance(target, DocumentStatus):
        allowed = _DOCUMENT_TRANSITIONS[current]
    elif isinstance(current, PageRenderStatus) and isinstance(target, PageRenderStatus):
        allowed = _PAGE_TRANSITIONS[current]
    elif isinstance(current, PipelineExecutionStatus) and isinstance(
        target, PipelineExecutionStatus
    ):
        allowed = _RUN_TRANSITIONS[current]
    elif isinstance(current, JobStatus) and isinstance(target, JobStatus):
        allowed = _JOB_TRANSITIONS[current]
    else:
        raise InvalidStateTransition(f"cannot transition incompatible states {current} -> {target}")

    if target not in allowed:
        raise InvalidStateTransition(f"invalid transition {current.value} -> {target.value}")
