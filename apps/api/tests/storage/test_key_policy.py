from datetime import UTC, datetime

import pytest

from docscope_api.application.artifacts import (
    ArtifactCreateCommand,
    InvalidStorageLocator,
    StorageLocator,
)
from docscope_api.infrastructure.storage.keys import (
    DeterministicArtifactKeyPolicy,
    parse_s3_locator,
)
from docscope_domain import (
    ArtifactId,
    ArtifactKind,
    OrganizationId,
    ProducerType,
    ProjectId,
    ProjectScope,
)


def test_key_policy_generates_deterministic_tenant_scoped_locator() -> None:
    command = ArtifactCreateCommand(
        artifact_id=ArtifactId("artifact_1"),
        scope=ProjectScope(OrganizationId("org_1"), ProjectId("project_1")),
        kind=ArtifactKind.ORIGINAL_DOCUMENT,
        content_type="application/pdf",
        producer_type=ProducerType.UPLOAD,
        producer_version="test",
        artifact_version=1,
        created_at=datetime(2026, 8, 7, tzinfo=UTC),
    )
    policy = DeterministicArtifactKeyPolicy(bucket="docscope-local", prefix="artifacts")

    locator = policy.locator_for(command)

    assert locator.value == (
        "s3://docscope-local/artifacts/organizations/org_1/projects/project_1/"
        "artifacts/original_document/artifact_1/v1"
    )


@pytest.mark.parametrize(
    "locator",
    [
        "file:///tmp/artifact",
        "s3://docscope-local/",
        "s3://docscope-local/artifacts/../secret",
        "s3://docscope-local/artifacts//object",
    ],
)
def test_parse_s3_locator_rejects_unsafe_locators(locator: str) -> None:
    with pytest.raises(InvalidStorageLocator):
        parse_s3_locator(StorageLocator(locator))


def test_key_policy_rejects_unsafe_prefix() -> None:
    with pytest.raises(InvalidStorageLocator):
        DeterministicArtifactKeyPolicy(bucket="docscope-local", prefix="../bad")
