"""Repository interfaces owned by the domain boundary.

These are protocol definitions only. P03 owns persistence models and concrete repository
implementations.
"""

from typing import Protocol

from docscope_domain.entities import (
    Artifact,
    Document,
    DocumentPage,
    Job,
    PipelineExecution,
    Project,
)
from docscope_domain.identifiers import (
    ArtifactId,
    JobId,
    OrganizationId,
    PageId,
    PipelineExecutionId,
)
from docscope_domain.value_objects import DocumentScope, ProjectScope


class ProjectRepository(Protocol):
    def get(self, scope: ProjectScope) -> Project | None: ...

    def save(self, project: Project) -> None: ...

    def exists_slug(self, organization_id: OrganizationId, slug: str) -> bool: ...


class DocumentRepository(Protocol):
    def get(self, scope: DocumentScope) -> Document | None: ...

    def list_for_project(self, scope: ProjectScope, limit: int) -> tuple[Document, ...]: ...

    def save(self, document: Document) -> None: ...


class PageRepository(Protocol):
    def get(self, scope: DocumentScope, page_id: PageId) -> DocumentPage | None: ...

    def list_for_document(self, scope: DocumentScope) -> tuple[DocumentPage, ...]: ...

    def save(self, page: DocumentPage) -> None: ...


class ArtifactRepository(Protocol):
    def get(self, scope: ProjectScope, artifact_id: ArtifactId) -> Artifact | None: ...

    def list_for_document(self, scope: DocumentScope) -> tuple[Artifact, ...]: ...

    def save(self, artifact: Artifact) -> None: ...


class PipelineExecutionRepository(Protocol):
    def get(
        self, scope: ProjectScope, execution_id: PipelineExecutionId
    ) -> PipelineExecution | None: ...

    def list_for_document(self, scope: DocumentScope) -> tuple[PipelineExecution, ...]: ...

    def save(self, execution: PipelineExecution) -> None: ...


class JobRepository(Protocol):
    def get(self, scope: ProjectScope, job_id: JobId) -> Job | None: ...

    def save(self, job: Job) -> None: ...
