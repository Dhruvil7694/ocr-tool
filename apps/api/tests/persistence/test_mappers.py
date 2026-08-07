from datetime import UTC, datetime

from docscope_api.infrastructure.database.mappers import (
    artifact_from_row,
    artifact_lineage_from_row,
    artifact_lineage_to_row,
    artifact_to_row,
    document_from_row,
    document_to_row,
    job_from_row,
    job_to_row,
    page_from_row,
    page_to_row,
    pipeline_execution_from_row,
    pipeline_execution_to_row,
    project_from_row,
    project_to_row,
)
from docscope_domain import (
    Artifact,
    ArtifactId,
    ArtifactKind,
    ArtifactLineage,
    ArtifactLineageRelationship,
    Checksum,
    CorrelationId,
    Document,
    DocumentId,
    DocumentPage,
    DocumentScope,
    DocumentStatus,
    DocumentType,
    Job,
    JobId,
    JobStatus,
    JobType,
    OrganizationId,
    PageDimensions,
    PageId,
    PageNumber,
    PageRenderStatus,
    PipelineExecution,
    PipelineExecutionId,
    PipelineExecutionStatus,
    ProducerType,
    Project,
    ProjectEnvironment,
    ProjectId,
    ProjectScope,
    Provenance,
    ResourceType,
    UserId,
)

NOW = datetime(2026, 8, 7, 10, 30, tzinfo=UTC)
CHECKSUM = Checksum("sha256", "a" * 64)
PROJECT_SCOPE = ProjectScope(OrganizationId("org_1"), ProjectId("project_1"))
DOCUMENT_SCOPE = DocumentScope(
    organization_id=PROJECT_SCOPE.organization_id,
    project_id=PROJECT_SCOPE.project_id,
    document_id=DocumentId("document_1"),
)


def test_project_mapping_round_trips_typed_ids() -> None:
    project = Project(
        scope=PROJECT_SCOPE,
        name="Invoices",
        slug="invoices",
        document_type=DocumentType.INVOICE,
        environment=ProjectEnvironment.DEVELOPMENT,
        created_by=UserId("user_1"),
        created_at=NOW,
    )

    row = project_to_row(project)

    assert row["id"] == "project_1"
    assert project_from_row(row) == project


def test_document_mapping_round_trips_checksum_and_metadata() -> None:
    document = Document(
        scope=DOCUMENT_SCOPE,
        filename="invoice.pdf",
        mime_type="application/pdf",
        checksum=CHECKSUM,
        page_count=2,
        status=DocumentStatus.UPLOADED,
        metadata={"source": "fixture"},
        created_at=NOW,
        updated_at=NOW,
    )

    row = document_to_row(document, storage_artifact_id=ArtifactId("artifact_original"))

    assert row["checksum"] == f"sha256:{'a' * 64}"
    assert row["storage_artifact_id"] == "artifact_original"
    assert document_from_row(row) == document


def test_page_mapping_round_trips_order_and_dimensions() -> None:
    page = DocumentPage(
        page_id=PageId("page_1"),
        scope=DOCUMENT_SCOPE,
        page_number=PageNumber(1),
        dimensions=PageDimensions(width=1200, height=1600, rotation=90),
        render_status=PageRenderStatus.READY,
        created_at=NOW,
    )

    row = page_to_row(page)

    assert row["page_number"] == 1
    assert row["rotation"] == 90
    assert page_from_row(row) == page


def test_artifact_mapping_keeps_storage_uri_out_of_domain() -> None:
    artifact = Artifact(
        artifact_id=ArtifactId("artifact_1"),
        scope=PROJECT_SCOPE,
        kind=ArtifactKind.ORIGINAL_DOCUMENT,
        content_type="application/pdf",
        byte_size=100,
        checksum=CHECKSUM,
        provenance=Provenance(ProducerType.UPLOAD, "p03-test"),
        artifact_version=1,
        created_at=NOW,
        document_id=DOCUMENT_SCOPE.document_id,
    )

    row = artifact_to_row(artifact, storage_uri="s3://opaque-infrastructure-locator")

    assert row["storage_uri"] == "s3://opaque-infrastructure-locator"
    assert not hasattr(artifact_from_row(row), "storage_uri")
    assert artifact_from_row(row) == artifact


def test_artifact_lineage_mapping_preserves_edge_semantics() -> None:
    lineage = ArtifactLineage(
        parent_artifact_id=ArtifactId("artifact_parent"),
        child_artifact_id=ArtifactId("artifact_child"),
        relationship=ArtifactLineageRelationship.RENDERED_FROM,
        created_at=NOW,
    )

    assert artifact_lineage_from_row(artifact_lineage_to_row(lineage)) == lineage


def test_pipeline_execution_maps_to_ocr_runs_without_provider_execution() -> None:
    execution = PipelineExecution(
        execution_id=PipelineExecutionId("run_1"),
        scope=DOCUMENT_SCOPE,
        status=PipelineExecutionStatus.QUEUED,
        external_run_id="customer-run-1",
        created_at=NOW,
    )

    row = pipeline_execution_to_row(execution)

    assert row["engine_name"] == "external_trace"
    assert row["status"] == "queued"
    assert pipeline_execution_from_row(row) == execution


def test_job_mapping_round_trips_state_and_correlation_id() -> None:
    job = Job(
        job_id=JobId("job_1"),
        scope=PROJECT_SCOPE,
        job_type=JobType.INGESTION,
        resource_type=ResourceType.DOCUMENT,
        resource_id="document_1",
        status=JobStatus.QUEUED,
        attempt=0,
        max_attempts=3,
        correlation_id=CorrelationId("corr_1"),
        created_at=NOW,
    )

    row = job_to_row(job)

    assert row["attempt"] == 0
    assert job_from_row(row) == job
