from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta

import pytest

from docscope_domain.entities import Document, DocumentPage, Job, PipelineExecution, Project
from docscope_domain.errors import DomainInvariantError, InvalidStateTransition
from docscope_domain.identifiers import (
    DocumentId,
    JobId,
    OrganizationId,
    PageId,
    PipelineExecutionId,
    ProjectId,
    UserId,
)
from docscope_domain.states import (
    DocumentStatus,
    DocumentType,
    JobStatus,
    JobType,
    PageRenderStatus,
    PipelineExecutionStatus,
    ProjectEnvironment,
    ResourceType,
)
from docscope_domain.value_objects import (
    Checksum,
    CorrelationId,
    DocumentScope,
    PageDimensions,
    PageNumber,
    ProjectScope,
)

NOW = datetime(2026, 8, 7, 12, tzinfo=UTC)


def scope() -> DocumentScope:
    return DocumentScope(OrganizationId("org_1"), ProjectId("project_1"), DocumentId("doc_1"))


def checksum() -> Checksum:
    return Checksum("sha256", "a" * 64)


def test_project_archive_preserves_immutability() -> None:
    project = Project(
        scope=ProjectScope(OrganizationId("org_1"), ProjectId("project_1")),
        name="Invoices",
        slug="invoices",
        document_type=DocumentType.INVOICE,
        environment=ProjectEnvironment.PRODUCTION,
        created_by=UserId("user_1"),
        created_at=NOW,
    )

    archived = project.archive(NOW + timedelta(hours=1))

    assert project.archived_at is None
    assert archived.archived_at == NOW + timedelta(hours=1)
    with pytest.raises(FrozenInstanceError):
        project.name = "Other"  # type: ignore[misc]


def test_document_requires_positive_page_count_and_ordered_timestamps() -> None:
    with pytest.raises(DomainInvariantError, match="page_count"):
        Document(
            scope=scope(),
            filename="invoice.pdf",
            mime_type="application/pdf",
            checksum=checksum(),
            page_count=0,
            status=DocumentStatus.UPLOADED,
            created_at=NOW,
            updated_at=NOW,
            metadata={},
        )


def test_document_valid_transition_returns_new_document() -> None:
    document = Document(
        scope=scope(),
        filename="invoice.pdf",
        mime_type="application/pdf",
        checksum=checksum(),
        page_count=2,
        status=DocumentStatus.UPLOADED,
        created_at=NOW,
        updated_at=NOW,
        metadata={"batch": "august"},
    )

    rendering = document.transition_to(DocumentStatus.RENDERING, NOW + timedelta(minutes=1))
    ready = rendering.transition_to(DocumentStatus.READY, NOW + timedelta(minutes=2))

    assert document.status == DocumentStatus.UPLOADED
    assert rendering.status == DocumentStatus.RENDERING
    assert ready.status == DocumentStatus.READY


def test_document_terminal_state_rejects_invalid_transition() -> None:
    document = Document(
        scope=scope(),
        filename="invoice.pdf",
        mime_type="application/pdf",
        checksum=checksum(),
        page_count=2,
        status=DocumentStatus.READY,
        created_at=NOW,
        updated_at=NOW,
        metadata={},
    )

    with pytest.raises(InvalidStateTransition):
        document.transition_to(DocumentStatus.RENDERING, NOW + timedelta(minutes=1))


def test_page_render_status_allows_retry_from_failed() -> None:
    page = DocumentPage(
        page_id=PageId("page_1"),
        scope=scope(),
        page_number=PageNumber(1),
        dimensions=PageDimensions(width=100, height=200),
        render_status=PageRenderStatus.FAILED,
        created_at=NOW,
    )

    retried = page.transition_to(PageRenderStatus.QUEUED)

    assert retried.render_status == PageRenderStatus.QUEUED


def test_pipeline_execution_terminal_state_requires_completed_at() -> None:
    with pytest.raises(DomainInvariantError, match="completed_at"):
        PipelineExecution(
            execution_id=PipelineExecutionId("run_1"),
            scope=scope(),
            status=PipelineExecutionStatus.SUCCEEDED,
            created_at=NOW,
        )


def test_pipeline_execution_state_machine() -> None:
    execution = PipelineExecution(
        execution_id=PipelineExecutionId("run_1"),
        scope=scope(),
        status=PipelineExecutionStatus.QUEUED,
        created_at=NOW,
    )

    running = execution.transition_to(PipelineExecutionStatus.RUNNING, NOW + timedelta(minutes=1))
    succeeded = running.transition_to(PipelineExecutionStatus.SUCCEEDED, NOW + timedelta(minutes=2))

    assert running.started_at == NOW + timedelta(minutes=1)
    assert succeeded.completed_at == NOW + timedelta(minutes=2)
    with pytest.raises(InvalidStateTransition):
        succeeded.transition_to(PipelineExecutionStatus.RUNNING, NOW + timedelta(minutes=3))


def test_job_state_machine_and_attempt_invariants() -> None:
    job = Job(
        job_id=JobId("job_1"),
        scope=ProjectScope(OrganizationId("org_1"), ProjectId("project_1")),
        job_type=JobType.INGESTION,
        resource_type=ResourceType.DOCUMENT,
        resource_id="doc_1",
        status=JobStatus.QUEUED,
        attempt=0,
        max_attempts=3,
        correlation_id=CorrelationId("corr_1"),
        created_at=NOW,
    )

    running = job.transition_to(JobStatus.RUNNING, NOW + timedelta(minutes=1))
    retryable = running.transition_to(JobStatus.QUEUED, NOW + timedelta(minutes=2))
    running_again = retryable.transition_to(JobStatus.RUNNING, NOW + timedelta(minutes=3))
    failed = running_again.transition_to(JobStatus.FAILED, NOW + timedelta(minutes=4))

    assert retryable.started_at is None
    assert retryable.completed_at is None
    assert failed.completed_at == NOW + timedelta(minutes=4)
    with pytest.raises(InvalidStateTransition):
        failed.transition_to(JobStatus.RUNNING, NOW + timedelta(minutes=3))

    with pytest.raises(DomainInvariantError, match="attempt"):
        Job(
            job_id=JobId("job_2"),
            scope=ProjectScope(OrganizationId("org_1"), ProjectId("project_1")),
            job_type=JobType.INGESTION,
            resource_type=ResourceType.DOCUMENT,
            resource_id="doc_1",
            status=JobStatus.QUEUED,
            attempt=4,
            max_attempts=3,
            correlation_id=CorrelationId("corr_2"),
            created_at=NOW,
        )
