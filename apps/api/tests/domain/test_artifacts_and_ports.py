from datetime import UTC, datetime
from inspect import signature

import pytest

from docscope_domain.entities import Artifact, ArtifactLineage
from docscope_domain.errors import DomainInvariantError
from docscope_domain.identifiers import (
    ArtifactId,
    OrganizationId,
    PipelineExecutionId,
    PipelineStageId,
    ProjectId,
)
from docscope_domain.ports import ArtifactRepository, DocumentRepository, JobRepository
from docscope_domain.states import (
    ArtifactKind,
    ArtifactLineageRelationship,
    ProducerType,
    VersionKind,
)
from docscope_domain.value_objects import Checksum, ProjectScope, Provenance, VersionReference

NOW = datetime(2026, 8, 7, 12, tzinfo=UTC)


def checksum() -> Checksum:
    return Checksum("sha256", "b" * 64)


def project_scope() -> ProjectScope:
    return ProjectScope(OrganizationId("org_1"), ProjectId("project_1"))


def test_artifact_keeps_domain_metadata_without_storage_paths() -> None:
    artifact = Artifact(
        artifact_id=ArtifactId("artifact_1"),
        scope=project_scope(),
        kind=ArtifactKind.RAW_TRACE,
        content_type="application/json",
        byte_size=1024,
        checksum=checksum(),
        provenance=Provenance(
            producer_type=ProducerType.TRACE_INGESTION,
            producer_version="docscope-api-0.1",
            execution_id=PipelineExecutionId("run_1"),
            stage_id=PipelineStageId("stage_normalize"),
        ),
        artifact_version=1,
        created_at=NOW,
        logical_role="raw_provider_payload",
    )

    assert artifact.kind is ArtifactKind.RAW_TRACE
    assert not hasattr(artifact, "storage_uri")
    assert not hasattr(artifact, "bucket")
    assert not hasattr(artifact, "presigned_url")


def test_artifact_rejects_negative_size_and_zero_version() -> None:
    with pytest.raises(DomainInvariantError):
        Artifact(
            artifact_id=ArtifactId("artifact_1"),
            scope=project_scope(),
            kind=ArtifactKind.RAW_TRACE,
            content_type="application/json",
            byte_size=-1,
            checksum=checksum(),
            provenance=Provenance(
                producer_type=ProducerType.TRACE_INGESTION,
                producer_version="docscope-api-0.1",
            ),
            artifact_version=1,
            created_at=NOW,
        )

    with pytest.raises(DomainInvariantError):
        Artifact(
            artifact_id=ArtifactId("artifact_1"),
            scope=project_scope(),
            kind=ArtifactKind.RAW_TRACE,
            content_type="application/json",
            byte_size=1,
            checksum=checksum(),
            provenance=Provenance(
                producer_type=ProducerType.TRACE_INGESTION,
                producer_version="docscope-api-0.1",
            ),
            artifact_version=0,
            created_at=NOW,
        )


def test_artifact_lineage_rejects_self_reference() -> None:
    with pytest.raises(DomainInvariantError):
        ArtifactLineage(
            parent_artifact_id=ArtifactId("artifact_1"),
            child_artifact_id=ArtifactId("artifact_1"),
            relationship=ArtifactLineageRelationship.NORMALIZED_FROM,
            created_at=NOW,
        )


def test_artifact_lineage_records_parent_child_relationship() -> None:
    lineage = ArtifactLineage(
        parent_artifact_id=ArtifactId("artifact_raw"),
        child_artifact_id=ArtifactId("artifact_normalized"),
        relationship=ArtifactLineageRelationship.NORMALIZED_FROM,
        created_at=NOW,
    )

    assert lineage.relationship is ArtifactLineageRelationship.NORMALIZED_FROM


def test_version_references_cover_replay_version_kinds() -> None:
    kinds = {
        VersionKind.PIPELINE,
        VersionKind.PROMPT,
        VersionKind.SCHEMA,
        VersionKind.PLUGIN,
        VersionKind.METRIC_DEFINITION,
        VersionKind.DATASET,
        VersionKind.GROUND_TRUTH,
        VersionKind.VALIDATOR,
    }

    for kind in kinds:
        ref = VersionReference(
            kind=kind, version_id=ProjectId(f"{kind.value}_v1"), version_key="v1"
        )
        assert ref.stable_key().startswith(f"{kind.value}:")


def test_repository_interfaces_require_explicit_scope_parameters() -> None:
    assert list(signature(DocumentRepository.get).parameters) == ["self", "scope"]
    assert list(signature(DocumentRepository.list_for_project).parameters) == [
        "self",
        "scope",
        "limit",
    ]
    assert list(signature(ArtifactRepository.get).parameters) == ["self", "scope", "artifact_id"]
    assert list(signature(JobRepository.get).parameters) == ["self", "scope", "job_id"]
