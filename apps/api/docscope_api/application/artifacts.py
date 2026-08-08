"""Artifact storage contracts and narrow catalog service."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from typing import BinaryIO, Protocol

from docscope_domain import (
    Artifact,
    ArtifactId,
    ArtifactKind,
    ArtifactLineage,
    ArtifactLineageRelationship,
    Checksum,
    DocumentId,
    PageId,
    PipelineExecutionId,
    ProducerType,
    ProjectScope,
    Provenance,
)


class ArtifactStorageError(Exception):
    """Base error for project-owned artifact storage failures."""


class InvalidStorageLocator(ArtifactStorageError):
    """Raised when a storage locator is malformed or unsafe."""


class InvalidArtifactMetadata(ArtifactStorageError):
    """Raised when artifact content metadata is invalid."""


class ArtifactObjectNotFound(ArtifactStorageError):
    """Raised when object storage or catalog metadata cannot find an artifact."""


class ArtifactIntegrityMismatch(ArtifactStorageError):
    """Raised when bytes do not match the expected checksum or length."""


class ArtifactStorageUnavailable(ArtifactStorageError):
    """Raised when object storage cannot be reached or returns an unexpected failure."""


class ArtifactAccessDenied(ArtifactStorageError):
    """Raised when signed access is denied by the authorization boundary."""


class ArtifactPresignError(ArtifactStorageError):
    """Raised when controlled signed access cannot be generated."""


class SignedAccessMode(StrEnum):
    READ = "read"
    WRITE = "write"


@dataclass(frozen=True, slots=True)
class StorageLocator:
    """Opaque infrastructure locator for an artifact object."""

    value: str

    def __post_init__(self) -> None:
        if not self.value.strip():
            raise InvalidStorageLocator("storage locator must not be empty")


@dataclass(frozen=True, slots=True)
class ObjectMetadata:
    locator: StorageLocator
    content_type: str
    content_length: int
    checksum: Checksum
    custom_metadata: Mapping[str, str]


@dataclass(frozen=True, slots=True)
class StoredObject:
    metadata: ObjectMetadata
    body: BinaryIO


@dataclass(frozen=True, slots=True)
class PresignedAccess:
    url: str
    mode: SignedAccessMode
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class ArtifactParent:
    artifact_id: ArtifactId
    relationship: ArtifactLineageRelationship


@dataclass(frozen=True, slots=True)
class ArtifactCreateCommand:
    artifact_id: ArtifactId
    scope: ProjectScope
    kind: ArtifactKind
    content_type: str
    producer_type: ProducerType
    producer_version: str
    artifact_version: int
    created_at: datetime
    document_id: DocumentId | None = None
    page_id: PageId | None = None
    execution_id: PipelineExecutionId | None = None
    logical_role: str | None = None
    parents: Sequence[ArtifactParent] = ()


@dataclass(frozen=True, slots=True)
class CatalogedArtifact:
    artifact: Artifact
    storage_locator: StorageLocator
    lineage: tuple[ArtifactLineage, ...]


class ArtifactObjectKeyPolicy(Protocol):
    def locator_for(self, command: ArtifactCreateCommand) -> StorageLocator: ...


class ArtifactStorage(Protocol):
    def ensure_bucket(self, *, allow_create: bool) -> None: ...

    def put(
        self,
        locator: StorageLocator,
        body: BinaryIO,
        *,
        content_type: str,
        expected_checksum: Checksum | None = None,
        expected_content_length: int | None = None,
        metadata: Mapping[str, str] | None = None,
    ) -> ObjectMetadata: ...

    def open(self, locator: StorageLocator) -> StoredObject: ...

    def head(self, locator: StorageLocator) -> ObjectMetadata: ...

    def exists(self, locator: StorageLocator) -> bool: ...

    def delete(self, locator: StorageLocator) -> None: ...

    def presign(
        self,
        locator: StorageLocator,
        *,
        mode: SignedAccessMode,
        expires_in: timedelta,
        content_type: str | None = None,
    ) -> PresignedAccess: ...


class ArtifactCatalog(Protocol):
    def add(self, record: CatalogedArtifact) -> None: ...

    def get(self, scope: ProjectScope, artifact_id: ArtifactId) -> CatalogedArtifact | None: ...

    def parents(self, artifact_id: ArtifactId) -> tuple[ArtifactLineage, ...]: ...

    def children(self, artifact_id: ArtifactId) -> tuple[ArtifactLineage, ...]: ...


class ArtifactAccessAuthorizer(Protocol):
    def can_access(
        self,
        scope: ProjectScope,
        artifact: Artifact,
        *,
        mode: SignedAccessMode,
    ) -> bool: ...


class AllowAllArtifactAccess:
    """Explicit local/test authorizer; product authorization arrives in later phases."""

    def can_access(
        self,
        scope: ProjectScope,
        artifact: Artifact,
        *,
        mode: SignedAccessMode,
    ) -> bool:
        return scope == artifact.scope and mode in {SignedAccessMode.READ, SignedAccessMode.WRITE}


class ArtifactCatalogService:
    """Coordinates artifact bytes, catalog rows, and lineage for P04 only."""

    def __init__(
        self,
        *,
        storage: ArtifactStorage,
        key_policy: ArtifactObjectKeyPolicy,
        catalog: ArtifactCatalog,
        authorizer: ArtifactAccessAuthorizer,
        signed_url_ttl: timedelta,
        max_content_length: int,
    ) -> None:
        self._storage = storage
        self._key_policy = key_policy
        self._catalog = catalog
        self._authorizer = authorizer
        self._signed_url_ttl = signed_url_ttl
        self._max_content_length = max_content_length

    def store(self, command: ArtifactCreateCommand, body: BinaryIO) -> CatalogedArtifact:
        locator = self._key_policy.locator_for(command)
        object_metadata = self._storage.put(
            locator,
            body,
            content_type=command.content_type,
            metadata={
                "artifact_id": command.artifact_id.value,
                "organization_id": command.scope.organization_id.value,
                "project_id": command.scope.project_id.value,
                "artifact_kind": command.kind.value,
            },
        )
        if object_metadata.content_length > self._max_content_length:
            self._storage.delete(locator)
            raise InvalidArtifactMetadata("artifact content exceeds configured size limit")
        artifact = Artifact(
            artifact_id=command.artifact_id,
            scope=command.scope,
            kind=command.kind,
            content_type=object_metadata.content_type,
            byte_size=object_metadata.content_length,
            checksum=object_metadata.checksum,
            provenance=Provenance(
                producer_type=command.producer_type,
                producer_version=command.producer_version,
                execution_id=command.execution_id,
            ),
            artifact_version=command.artifact_version,
            created_at=command.created_at,
            document_id=command.document_id,
            page_id=command.page_id,
            logical_role=command.logical_role,
        )
        lineage = tuple(
            ArtifactLineage(
                parent_artifact_id=parent.artifact_id,
                child_artifact_id=command.artifact_id,
                relationship=parent.relationship,
                created_at=command.created_at,
            )
            for parent in command.parents
        )
        record = CatalogedArtifact(artifact=artifact, storage_locator=locator, lineage=lineage)

        try:
            self._catalog.add(record)
        except Exception:
            self._storage.delete(locator)
            raise

        return record

    def get(self, scope: ProjectScope, artifact_id: ArtifactId) -> CatalogedArtifact:
        record = self._catalog.get(scope, artifact_id)
        if record is None:
            raise ArtifactObjectNotFound(f"artifact {artifact_id.value} was not found")
        return record

    def open(self, scope: ProjectScope, artifact_id: ArtifactId) -> StoredObject:
        record = self.get(scope, artifact_id)
        return self._storage.open(record.storage_locator)

    def lineage_for(self, artifact_id: ArtifactId) -> tuple[ArtifactLineage, ...]:
        return self._catalog.parents(artifact_id) + self._catalog.children(artifact_id)

    def presign_read(self, scope: ProjectScope, artifact_id: ArtifactId) -> PresignedAccess:
        record = self.get(scope, artifact_id)
        if not self._authorizer.can_access(scope, record.artifact, mode=SignedAccessMode.READ):
            raise ArtifactAccessDenied(f"read access denied for artifact {artifact_id.value}")
        return self._storage.presign(
            record.storage_locator,
            mode=SignedAccessMode.READ,
            expires_in=self._signed_url_ttl,
        )

    def delete_object_only(self, scope: ProjectScope, artifact_id: ArtifactId) -> None:
        record = self.get(scope, artifact_id)
        self._storage.delete(record.storage_locator)
