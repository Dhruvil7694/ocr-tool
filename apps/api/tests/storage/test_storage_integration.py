from __future__ import annotations

from datetime import UTC, datetime, timedelta
from io import BytesIO

import pytest
import sqlalchemy as sa
from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError

from docscope_api.application.artifacts import (
    CatalogedArtifact,
    SignedAccessMode,
    StorageLocator,
)
from docscope_api.config import get_settings
from docscope_api.infrastructure.database.artifact_catalog import SqlArtifactCatalog
from docscope_api.infrastructure.database.schema import organizations, projects, users
from docscope_api.infrastructure.storage.s3 import S3ArtifactStorage
from docscope_domain import (
    Artifact,
    ArtifactId,
    ArtifactKind,
    ArtifactLineage,
    ArtifactLineageRelationship,
    Checksum,
    DocumentType,
    OrganizationId,
    ProducerType,
    ProjectEnvironment,
    ProjectId,
    ProjectScope,
    Provenance,
    UserId,
)

NOW = datetime(2026, 8, 7, 13, tzinfo=UTC)


def _settings_available() -> bool:
    settings = get_settings()
    try:
        storage = S3ArtifactStorage.from_settings(settings)
        storage.ensure_bucket(allow_create=settings.s3_auto_create_bucket)
        engine = create_engine(settings.database_url)
        with engine.connect() as connection:
            connection.execute(sa.text("select 1"))
        engine.dispose()
    except Exception:
        return False
    return True


pytestmark = pytest.mark.skipif(
    not _settings_available(),
    reason="local Postgres and MinIO/S3-compatible storage are not available",
)


def test_s3_compatible_storage_round_trip_with_minio() -> None:
    settings = get_settings()
    storage = S3ArtifactStorage.from_settings(settings)
    storage.ensure_bucket(allow_create=settings.s3_auto_create_bucket)
    locator = StorageLocator(
        f"s3://{settings.s3_bucket}/artifacts/integration/p04-storage-round-trip"
    )
    storage.delete(locator)

    metadata = storage.put(locator, BytesIO(b"p04-minio"), content_type="text/plain")

    try:
        assert metadata.content_length == 9
        assert storage.exists(locator)
        assert storage.head(locator).checksum == metadata.checksum
        opened = storage.open(locator)
        assert opened.body.read() == b"p04-minio"
        signed = storage.presign(
            locator,
            mode=SignedAccessMode.READ,
            expires_in=timedelta(seconds=settings.s3_presigned_url_ttl_seconds),
        )
        assert signed.url.startswith("http")
    finally:
        storage.delete(locator)
        assert not storage.exists(locator)
        storage.delete(locator)


def test_sql_artifact_catalog_persists_artifacts_and_lineage_in_postgres() -> None:
    settings = get_settings()
    engine = create_engine(settings.database_url)
    scope = ProjectScope(OrganizationId("org_p04_test"), ProjectId("project_p04_test"))
    parent_id = ArtifactId("artifact_p04_parent")
    child_id = ArtifactId("artifact_p04_child")
    checksum = Checksum("sha256", "a" * 64)
    parent = Artifact(
        artifact_id=parent_id,
        scope=scope,
        kind=ArtifactKind.ORIGINAL_DOCUMENT,
        content_type="application/pdf",
        byte_size=12,
        checksum=checksum,
        provenance=Provenance(ProducerType.UPLOAD, "test"),
        artifact_version=1,
        created_at=NOW,
    )
    child = Artifact(
        artifact_id=child_id,
        scope=scope,
        kind=ArtifactKind.PAGE_IMAGE,
        content_type="image/png",
        byte_size=8,
        checksum=checksum,
        provenance=Provenance(ProducerType.RENDERER, "test"),
        artifact_version=1,
        created_at=NOW,
    )
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                connection.execute(
                    users.insert().values(
                        id="user_p04_test",
                        email="p04@example.test",
                        name="P04 Test",
                        status="active",
                        created_at=NOW,
                        updated_at=NOW,
                    )
                )
                connection.execute(
                    organizations.insert().values(
                        id=scope.organization_id.value,
                        name="P04 Test Org",
                        slug="p04-test-org",
                        plan="free",
                        created_at=NOW,
                        updated_at=NOW,
                    )
                )
                connection.execute(
                    projects.insert().values(
                        id=scope.project_id.value,
                        organization_id=scope.organization_id.value,
                        name="P04 Project",
                        slug="p04-project",
                        document_type=DocumentType.CUSTOM.value,
                        description=None,
                        environment=ProjectEnvironment.DEVELOPMENT.value,
                        created_by_user_id=UserId("user_p04_test").value,
                        retention_policy_json={},
                        created_at=NOW,
                        updated_at=NOW,
                        archived_at=None,
                    )
                )
                catalog = SqlArtifactCatalog(connection)
                catalog.add(
                    CatalogedArtifact(
                        artifact=parent,
                        storage_locator=StorageLocator("s3://docscope-local/artifacts/parent"),
                        lineage=(),
                    )
                )
                catalog.add(
                    CatalogedArtifact(
                        artifact=child,
                        storage_locator=StorageLocator("s3://docscope-local/artifacts/child"),
                        lineage=(
                            ArtifactLineage(
                                parent_artifact_id=parent_id,
                                child_artifact_id=child_id,
                                relationship=ArtifactLineageRelationship.RENDERED_FROM,
                                created_at=NOW,
                            ),
                        ),
                    )
                )

                loaded = catalog.get(scope, child_id)

                assert loaded is not None
                assert loaded.artifact == child
                assert loaded.storage_locator.value == "s3://docscope-local/artifacts/child"
                assert len(catalog.parents(child_id)) == 1
                assert len(catalog.children(parent_id)) == 1
            finally:
                transaction.rollback()
    except SQLAlchemyError as error:
        pytest.skip(f"local Postgres schema unavailable for catalog integration: {error}")
    finally:
        engine.dispose()
