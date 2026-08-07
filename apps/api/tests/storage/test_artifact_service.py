from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from io import BytesIO
from typing import BinaryIO

import pytest

from docscope_api.application.artifacts import (
    ArtifactAccessAuthorizer,
    ArtifactAccessDenied,
    ArtifactCatalogService,
    ArtifactCreateCommand,
    ArtifactObjectNotFound,
    ArtifactParent,
    ArtifactStorage,
    CatalogedArtifact,
    InvalidArtifactMetadata,
    ObjectMetadata,
    PresignedAccess,
    SignedAccessMode,
    StorageLocator,
    StoredObject,
)
from docscope_api.infrastructure.storage.keys import DeterministicArtifactKeyPolicy
from docscope_domain import (
    ArtifactId,
    ArtifactKind,
    ArtifactLineage,
    ArtifactLineageRelationship,
    Checksum,
    OrganizationId,
    ProducerType,
    ProjectId,
    ProjectScope,
)

NOW = datetime(2026, 8, 7, 12, tzinfo=UTC)
SCOPE = ProjectScope(OrganizationId("org_1"), ProjectId("project_1"))


class MemoryStorage(ArtifactStorage):
    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, ObjectMetadata]] = {}
        self.deleted: list[str] = []

    def ensure_bucket(self, *, allow_create: bool) -> None:
        return None

    def put(
        self,
        locator: StorageLocator,
        body: BinaryIO,
        *,
        content_type: str,
        expected_checksum: Checksum | None = None,
        expected_content_length: int | None = None,
        metadata: Mapping[str, str] | None = None,
    ) -> ObjectMetadata:
        data = body.read()
        import hashlib

        checksum = Checksum("sha256", hashlib.sha256(data).hexdigest())
        object_metadata = ObjectMetadata(
            locator=locator,
            content_type=content_type,
            content_length=len(data),
            checksum=checksum,
            custom_metadata=metadata or {},
        )
        self.objects[locator.value] = (data, object_metadata)
        return object_metadata

    def open(self, locator: StorageLocator) -> StoredObject:
        try:
            data, metadata = self.objects[locator.value]
        except KeyError as error:
            raise ArtifactObjectNotFound(locator.value) from error
        return StoredObject(metadata=metadata, body=BytesIO(data))

    def head(self, locator: StorageLocator) -> ObjectMetadata:
        return self.objects[locator.value][1]

    def exists(self, locator: StorageLocator) -> bool:
        return locator.value in self.objects

    def delete(self, locator: StorageLocator) -> None:
        self.deleted.append(locator.value)
        self.objects.pop(locator.value, None)

    def presign(
        self,
        locator: StorageLocator,
        *,
        mode: SignedAccessMode,
        expires_in: timedelta,
        content_type: str | None = None,
    ) -> PresignedAccess:
        return PresignedAccess(
            url=f"https://signed.example/{locator.value}",
            mode=mode,
            expires_at=NOW + expires_in,
        )


class MemoryCatalog:
    def __init__(self, *, fail_add: bool = False) -> None:
        self.fail_add = fail_add
        self.records: dict[str, CatalogedArtifact] = {}

    def add(self, record: CatalogedArtifact) -> None:
        if self.fail_add:
            raise RuntimeError("catalog write failed")
        self.records[record.artifact.artifact_id.value] = record

    def get(self, scope: ProjectScope, artifact_id: ArtifactId) -> CatalogedArtifact | None:
        record = self.records.get(artifact_id.value)
        if record is None or record.artifact.scope != scope:
            return None
        return record

    def parents(self, artifact_id: ArtifactId) -> tuple[ArtifactLineage, ...]:
        return tuple(
            edge
            for record in self.records.values()
            for edge in record.lineage
            if edge.child_artifact_id == artifact_id
        )

    def children(self, artifact_id: ArtifactId) -> tuple[ArtifactLineage, ...]:
        return tuple(
            edge
            for record in self.records.values()
            for edge in record.lineage
            if edge.parent_artifact_id == artifact_id
        )


@dataclass(frozen=True)
class DenyAuthorizer:
    def can_access(
        self,
        scope: ProjectScope,
        artifact: object,
        *,
        mode: SignedAccessMode,
    ) -> bool:
        return False


@dataclass(frozen=True)
class AllowAuthorizer:
    def can_access(
        self,
        scope: ProjectScope,
        artifact: object,
        *,
        mode: SignedAccessMode,
    ) -> bool:
        return True


def _command(artifact_id: str = "artifact_1") -> ArtifactCreateCommand:
    return ArtifactCreateCommand(
        artifact_id=ArtifactId(artifact_id),
        scope=SCOPE,
        kind=ArtifactKind.RAW_TRACE,
        content_type="application/json",
        producer_type=ProducerType.TRACE_INGESTION,
        producer_version="test",
        artifact_version=1,
        created_at=NOW,
        parents=(
            ArtifactParent(
                artifact_id=ArtifactId("artifact_parent"),
                relationship=ArtifactLineageRelationship.NORMALIZED_FROM,
            ),
        ),
    )


def _service(
    storage: MemoryStorage,
    catalog: MemoryCatalog,
    *,
    authorizer: ArtifactAccessAuthorizer | None = None,
    max_content_length: int = 1024,
) -> ArtifactCatalogService:
    return ArtifactCatalogService(
        storage=storage,
        key_policy=DeterministicArtifactKeyPolicy(bucket="docscope-local"),
        catalog=catalog,
        authorizer=authorizer or AllowAuthorizer(),
        signed_url_ttl=timedelta(minutes=5),
        max_content_length=max_content_length,
    )


def test_service_stores_bytes_metadata_and_lineage() -> None:
    storage = MemoryStorage()
    catalog = MemoryCatalog()
    service = _service(storage, catalog)

    record = service.store(_command(), BytesIO(b'{"ok":true}'))

    assert record.artifact.byte_size == 11
    assert record.artifact.checksum.algorithm == "sha256"
    assert record.lineage[0].parent_artifact_id == ArtifactId("artifact_parent")
    assert service.get(SCOPE, ArtifactId("artifact_1")) == record
    assert service.open(SCOPE, ArtifactId("artifact_1")).body.read() == b'{"ok":true}'


def test_service_cleans_up_object_when_catalog_write_fails() -> None:
    storage = MemoryStorage()
    service = _service(storage, MemoryCatalog(fail_add=True))

    with pytest.raises(RuntimeError):
        service.store(_command(), BytesIO(b"payload"))

    assert storage.objects == {}
    assert storage.deleted


def test_service_deletes_oversized_object_and_rejects_catalog_row() -> None:
    storage = MemoryStorage()
    catalog = MemoryCatalog()
    service = _service(storage, catalog, max_content_length=3)

    with pytest.raises(InvalidArtifactMetadata):
        service.store(_command(), BytesIO(b"payload"))

    assert catalog.records == {}
    assert storage.objects == {}


def test_presign_read_uses_authorization_boundary() -> None:
    storage = MemoryStorage()
    catalog = MemoryCatalog()
    service = _service(storage, catalog, authorizer=DenyAuthorizer())
    service.store(_command(), BytesIO(b"payload"))

    with pytest.raises(ArtifactAccessDenied):
        service.presign_read(SCOPE, ArtifactId("artifact_1"))
