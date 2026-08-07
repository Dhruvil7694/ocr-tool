"""Explicit mapping helpers between P02 domain entities and persistence rows."""

from collections.abc import Mapping
from typing import Any

from docscope_domain.entities import (
    Artifact,
    ArtifactLineage,
    Document,
    DocumentPage,
    Job,
    PipelineExecution,
    Project,
)
from docscope_domain.identifiers import (
    ArtifactId,
    DocumentId,
    JobId,
    OrganizationId,
    PageId,
    PipelineExecutionId,
    ProjectId,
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
    ProducerType,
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
    Provenance,
)

Row = Mapping[str, Any]


def _checksum_from_stable_key(value: str) -> Checksum:
    algorithm, checksum_value = value.split(":", 1)
    return Checksum(algorithm=algorithm, value=checksum_value)


def project_to_row(project: Project) -> dict[str, Any]:
    return {
        "id": project.scope.project_id.value,
        "organization_id": project.scope.organization_id.value,
        "name": project.name,
        "slug": project.slug,
        "document_type": project.document_type.value,
        "description": None,
        "environment": project.environment.value,
        "created_by_user_id": project.created_by.value,
        "retention_policy_json": {},
        "created_at": project.created_at,
        "updated_at": project.created_at,
        "archived_at": project.archived_at,
    }


def project_from_row(row: Row) -> Project:
    return Project(
        scope=ProjectScope(
            organization_id=OrganizationId(str(row["organization_id"])),
            project_id=ProjectId(str(row["id"])),
        ),
        name=str(row["name"]),
        slug=str(row["slug"]),
        document_type=DocumentType(str(row["document_type"])),
        environment=ProjectEnvironment(str(row["environment"])),
        created_by=UserId(str(row["created_by_user_id"])),
        created_at=row["created_at"],
        archived_at=row.get("archived_at"),
    )


def document_to_row(
    document: Document, storage_artifact_id: ArtifactId | None = None
) -> dict[str, Any]:
    return {
        "id": document.scope.document_id.value,
        "organization_id": document.scope.organization_id.value,
        "project_id": document.scope.project_id.value,
        "filename": document.filename,
        "mime_type": document.mime_type,
        "storage_artifact_id": storage_artifact_id.value
        if storage_artifact_id is not None
        else None,
        "checksum": document.checksum.stable_key(),
        "page_count": document.page_count,
        "status": document.status.value,
        "metadata_json": dict(document.metadata),
        "created_at": document.created_at,
        "updated_at": document.updated_at,
    }


def document_from_row(row: Row) -> Document:
    return Document(
        scope=DocumentScope(
            organization_id=OrganizationId(str(row["organization_id"])),
            project_id=ProjectId(str(row["project_id"])),
            document_id=DocumentId(str(row["id"])),
        ),
        filename=str(row["filename"]),
        mime_type=str(row["mime_type"]),
        checksum=_checksum_from_stable_key(str(row["checksum"])),
        page_count=int(row["page_count"]),
        status=DocumentStatus(str(row["status"])),
        metadata=row["metadata_json"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def page_to_row(page: DocumentPage) -> dict[str, Any]:
    return {
        "id": page.page_id.value,
        "organization_id": page.scope.organization_id.value,
        "project_id": page.scope.project_id.value,
        "document_id": page.scope.document_id.value,
        "page_number": page.page_number.value,
        "width": page.dimensions.width,
        "height": page.dimensions.height,
        "rotation": page.dimensions.rotation,
        "render_status": page.render_status.value,
        "image_artifact_id": None,
        "thumbnail_artifact_id": None,
        "text_layer_artifact_id": None,
        "created_at": page.created_at,
    }


def page_from_row(row: Row) -> DocumentPage:
    return DocumentPage(
        page_id=PageId(str(row["id"])),
        scope=DocumentScope(
            organization_id=OrganizationId(str(row["organization_id"])),
            project_id=ProjectId(str(row["project_id"])),
            document_id=DocumentId(str(row["document_id"])),
        ),
        page_number=PageNumber(int(row["page_number"])),
        dimensions=PageDimensions(
            width=int(row["width"]),
            height=int(row["height"]),
            rotation=int(row["rotation"]),
        ),
        render_status=PageRenderStatus(str(row["render_status"])),
        created_at=row["created_at"],
    )


def artifact_to_row(artifact: Artifact, storage_uri: str) -> dict[str, Any]:
    return {
        "id": artifact.artifact_id.value,
        "organization_id": artifact.scope.organization_id.value,
        "project_id": artifact.scope.project_id.value,
        "document_id": artifact.document_id.value if artifact.document_id is not None else None,
        "page_id": artifact.page_id.value if artifact.page_id is not None else None,
        "ocr_run_id": artifact.provenance.execution_id.value
        if artifact.provenance.execution_id is not None
        else None,
        "kind": artifact.kind.value,
        "storage_uri": storage_uri,
        "content_type": artifact.content_type,
        "byte_size": artifact.byte_size,
        "checksum": artifact.checksum.stable_key(),
        "artifact_version": artifact.artifact_version,
        "producer_type": artifact.provenance.producer_type.value,
        "producer_version": artifact.provenance.producer_version,
        "logical_role": artifact.logical_role,
        "encryption_key_ref": None,
        "retention_expires_at": None,
        "created_at": artifact.created_at,
    }


def artifact_from_row(row: Row) -> Artifact:
    return Artifact(
        artifact_id=ArtifactId(str(row["id"])),
        scope=ProjectScope(
            organization_id=OrganizationId(str(row["organization_id"])),
            project_id=ProjectId(str(row["project_id"])),
        ),
        kind=ArtifactKind(str(row["kind"])),
        content_type=str(row["content_type"]),
        byte_size=int(row["byte_size"]),
        checksum=_checksum_from_stable_key(str(row["checksum"])),
        provenance=Provenance(
            producer_type=ProducerType(str(row["producer_type"])),
            producer_version=str(row["producer_version"]),
            execution_id=PipelineExecutionId(str(row["ocr_run_id"]))
            if row.get("ocr_run_id") is not None
            else None,
        ),
        artifact_version=int(row["artifact_version"]),
        created_at=row["created_at"],
        document_id=DocumentId(str(row["document_id"]))
        if row.get("document_id") is not None
        else None,
        page_id=PageId(str(row["page_id"])) if row.get("page_id") is not None else None,
        logical_role=row.get("logical_role"),
    )


def artifact_lineage_to_row(lineage: ArtifactLineage) -> dict[str, Any]:
    return {
        "parent_artifact_id": lineage.parent_artifact_id.value,
        "child_artifact_id": lineage.child_artifact_id.value,
        "relationship": lineage.relationship.value,
        "created_at": lineage.created_at,
    }


def artifact_lineage_from_row(row: Row) -> ArtifactLineage:
    return ArtifactLineage(
        parent_artifact_id=ArtifactId(str(row["parent_artifact_id"])),
        child_artifact_id=ArtifactId(str(row["child_artifact_id"])),
        relationship=ArtifactLineageRelationship(str(row["relationship"])),
        created_at=row["created_at"],
    )


def pipeline_execution_to_row(execution: PipelineExecution) -> dict[str, Any]:
    return {
        "id": execution.execution_id.value,
        "organization_id": execution.scope.organization_id.value,
        "project_id": execution.scope.project_id.value,
        "document_id": execution.scope.document_id.value,
        "pipeline_version_id": execution.pipeline_version.version_id.value
        if execution.pipeline_version is not None
        else None,
        "external_run_id": execution.external_run_id,
        "engine_name": "external_trace",
        "engine_version": execution.pipeline_version.version_key
        if execution.pipeline_version is not None
        else "unknown",
        "adapter_plugin_version_id": None,
        "status": execution.status.value,
        "started_at": execution.started_at,
        "completed_at": execution.completed_at,
        "raw_output_artifact_id": None,
        "normalized_output_artifact_id": None,
        "cost_cents": None,
        "latency_ms": None,
        "error_code": None,
        "error_message": None,
        "created_at": execution.created_at,
    }


def pipeline_execution_from_row(row: Row) -> PipelineExecution:
    return PipelineExecution(
        execution_id=PipelineExecutionId(str(row["id"])),
        scope=DocumentScope(
            organization_id=OrganizationId(str(row["organization_id"])),
            project_id=ProjectId(str(row["project_id"])),
            document_id=DocumentId(str(row["document_id"])),
        ),
        status=PipelineExecutionStatus(str(row["status"])),
        external_run_id=row.get("external_run_id"),
        created_at=row["created_at"],
        started_at=row.get("started_at"),
        completed_at=row.get("completed_at"),
    )


def job_to_row(job: Job) -> dict[str, Any]:
    return {
        "id": job.job_id.value,
        "organization_id": job.scope.organization_id.value,
        "project_id": job.scope.project_id.value,
        "job_type": job.job_type.value,
        "resource_type": job.resource_type.value,
        "resource_id": job.resource_id,
        "status": job.status.value,
        "attempt": job.attempt,
        "max_attempts": job.max_attempts,
        "idempotency_key": None,
        "progress_json": None,
        "correlation_id": job.correlation_id.value,
        "error_code": None,
        "error_message": None,
        "created_at": job.created_at,
        "started_at": job.started_at,
        "completed_at": job.completed_at,
    }


def job_from_row(row: Row) -> Job:
    return Job(
        job_id=JobId(str(row["id"])),
        scope=ProjectScope(
            organization_id=OrganizationId(str(row["organization_id"])),
            project_id=ProjectId(str(row["project_id"])),
        ),
        job_type=JobType(str(row["job_type"])),
        resource_type=ResourceType(str(row["resource_type"])),
        resource_id=str(row["resource_id"]),
        status=JobStatus(str(row["status"])),
        attempt=int(row["attempt"]),
        max_attempts=int(row["max_attempts"]),
        correlation_id=CorrelationId(str(row["correlation_id"])),
        created_at=row["created_at"],
        started_at=row.get("started_at"),
        completed_at=row.get("completed_at"),
    )
