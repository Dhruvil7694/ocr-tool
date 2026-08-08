"""Core DocScope domain entities and lineage relationships."""

from dataclasses import dataclass, replace
from datetime import datetime

from docscope_domain.errors import DomainInvariantError
from docscope_domain.identifiers import (
    ArtifactId,
    DocumentId,
    JobId,
    PageId,
    PipelineExecutionId,
    UserId,
)
from docscope_domain.states import (
    ArtifactKind,
    ArtifactLineageRelationship,
    DocumentStatus,
    DocumentType,
    JobStatus,
    JobType,
    PageRenderStatus,
    PipelineExecutionStatus,
    ProjectEnvironment,
    ResourceType,
    ensure_transition,
)
from docscope_domain.value_objects import (
    Checksum,
    CorrelationId,
    DocumentScope,
    Metadata,
    PageDimensions,
    PageNumber,
    ProjectScope,
    Provenance,
    VersionReference,
    require_aware_datetime,
    require_non_empty,
    validate_metadata,
)


@dataclass(frozen=True, slots=True)
class Project:
    scope: ProjectScope
    name: str
    slug: str
    document_type: DocumentType
    environment: ProjectEnvironment
    created_by: UserId
    created_at: datetime
    archived_at: datetime | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", require_non_empty(self.name, "project name"))
        object.__setattr__(self, "slug", require_non_empty(self.slug, "project slug"))
        require_aware_datetime(self.created_at, "created_at")
        if self.archived_at is not None:
            require_aware_datetime(self.archived_at, "archived_at")
            if self.archived_at < self.created_at:
                raise DomainInvariantError("project archived_at cannot precede created_at")

    def archive(self, archived_at: datetime) -> "Project":
        require_aware_datetime(archived_at, "archived_at")
        if archived_at < self.created_at:
            raise DomainInvariantError("project archived_at cannot precede created_at")
        return replace(self, archived_at=archived_at)


@dataclass(frozen=True, slots=True)
class Document:
    scope: DocumentScope
    filename: str
    mime_type: str
    checksum: Checksum
    page_count: int
    status: DocumentStatus
    created_at: datetime
    updated_at: datetime
    metadata: Metadata

    def __post_init__(self) -> None:
        object.__setattr__(self, "filename", require_non_empty(self.filename, "filename"))
        object.__setattr__(self, "mime_type", require_non_empty(self.mime_type, "mime type"))
        if self.page_count < 1:
            raise DomainInvariantError("document page_count must be positive")
        require_aware_datetime(self.created_at, "created_at")
        require_aware_datetime(self.updated_at, "updated_at")
        if self.updated_at < self.created_at:
            raise DomainInvariantError("document updated_at cannot precede created_at")
        validate_metadata(self.metadata)

    def transition_to(self, status: DocumentStatus, occurred_at: datetime) -> "Document":
        require_aware_datetime(occurred_at, "occurred_at")
        if occurred_at < self.updated_at:
            raise DomainInvariantError("document transition time cannot precede updated_at")
        ensure_transition(self.status, status)
        return replace(self, status=status, updated_at=occurred_at)


@dataclass(frozen=True, slots=True)
class DocumentPage:
    page_id: PageId
    scope: DocumentScope
    page_number: PageNumber
    dimensions: PageDimensions
    render_status: PageRenderStatus
    created_at: datetime

    def __post_init__(self) -> None:
        require_aware_datetime(self.created_at, "created_at")

    def transition_to(self, status: PageRenderStatus) -> "DocumentPage":
        ensure_transition(self.render_status, status)
        return replace(self, render_status=status)


@dataclass(frozen=True, slots=True)
class Artifact:
    artifact_id: ArtifactId
    scope: ProjectScope
    kind: ArtifactKind
    content_type: str
    byte_size: int
    checksum: Checksum
    provenance: Provenance
    artifact_version: int
    created_at: datetime
    document_id: DocumentId | None = None
    page_id: PageId | None = None
    logical_role: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "content_type", require_non_empty(self.content_type, "content type")
        )
        if self.byte_size < 0:
            raise DomainInvariantError("artifact byte_size must not be negative")
        if self.artifact_version < 1:
            raise DomainInvariantError("artifact_version must be one-based")
        require_aware_datetime(self.created_at, "created_at")
        if self.logical_role is not None:
            object.__setattr__(
                self, "logical_role", require_non_empty(self.logical_role, "logical role")
            )


@dataclass(frozen=True, slots=True)
class ArtifactLineage:
    parent_artifact_id: ArtifactId
    child_artifact_id: ArtifactId
    relationship: ArtifactLineageRelationship
    created_at: datetime

    def __post_init__(self) -> None:
        if self.parent_artifact_id == self.child_artifact_id:
            raise DomainInvariantError("artifact lineage cannot reference the same artifact twice")
        require_aware_datetime(self.created_at, "created_at")


@dataclass(frozen=True, slots=True)
class PipelineExecution:
    execution_id: PipelineExecutionId
    scope: DocumentScope
    status: PipelineExecutionStatus
    created_at: datetime
    pipeline_version: VersionReference | None = None
    external_run_id: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None

    def __post_init__(self) -> None:
        require_aware_datetime(self.created_at, "created_at")
        if self.external_run_id is not None:
            object.__setattr__(
                self, "external_run_id", require_non_empty(self.external_run_id, "external run id")
            )
        if self.started_at is not None:
            require_aware_datetime(self.started_at, "started_at")
            if self.started_at < self.created_at:
                raise DomainInvariantError("started_at cannot precede created_at")
        if self.completed_at is not None:
            require_aware_datetime(self.completed_at, "completed_at")
            if self.started_at is not None and self.completed_at < self.started_at:
                raise DomainInvariantError("completed_at cannot precede started_at")
        if (
            self.status
            in {
                PipelineExecutionStatus.SUCCEEDED,
                PipelineExecutionStatus.FAILED,
                PipelineExecutionStatus.CANCELED,
            }
            and self.completed_at is None
        ):
            raise DomainInvariantError("terminal pipeline executions require completed_at")

    def transition_to(
        self,
        status: PipelineExecutionStatus,
        occurred_at: datetime,
    ) -> "PipelineExecution":
        require_aware_datetime(occurred_at, "occurred_at")
        ensure_transition(self.status, status)
        if status is PipelineExecutionStatus.RUNNING:
            return replace(self, status=status, started_at=occurred_at)
        return replace(self, status=status, completed_at=occurred_at)


@dataclass(frozen=True, slots=True)
class Job:
    job_id: JobId
    scope: ProjectScope
    job_type: JobType
    resource_type: ResourceType
    resource_id: str
    status: JobStatus
    attempt: int
    max_attempts: int
    correlation_id: CorrelationId
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "resource_id", require_non_empty(self.resource_id, "resource id"))
        if self.attempt < 0:
            raise DomainInvariantError("job attempt must not be negative")
        if self.max_attempts < 1:
            raise DomainInvariantError("job max_attempts must be positive")
        if self.attempt > self.max_attempts:
            raise DomainInvariantError("job attempt cannot exceed max_attempts")
        require_aware_datetime(self.created_at, "created_at")
        if self.started_at is not None:
            require_aware_datetime(self.started_at, "started_at")
            if self.started_at < self.created_at:
                raise DomainInvariantError("job started_at cannot precede created_at")
        if self.completed_at is not None:
            require_aware_datetime(self.completed_at, "completed_at")
            if self.started_at is not None and self.completed_at < self.started_at:
                raise DomainInvariantError("job completed_at cannot precede started_at")
        if (
            self.status in {JobStatus.SUCCEEDED, JobStatus.FAILED, JobStatus.CANCELED}
            and self.completed_at is None
        ):
            raise DomainInvariantError("terminal jobs require completed_at")

    def transition_to(self, status: JobStatus, occurred_at: datetime) -> "Job":
        require_aware_datetime(occurred_at, "occurred_at")
        ensure_transition(self.status, status)
        if status is JobStatus.RUNNING:
            return replace(self, status=status, started_at=occurred_at)
        if status is JobStatus.QUEUED:
            return replace(self, status=status, started_at=None, completed_at=None)
        return replace(self, status=status, completed_at=occurred_at)
