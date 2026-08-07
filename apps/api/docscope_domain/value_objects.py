"""Immutable value objects used by the DocScope domain."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

from docscope_domain.errors import DomainInvariantError
from docscope_domain.identifiers import (
    DocumentId,
    EntityId,
    OrganizationId,
    PipelineExecutionId,
    PipelineStageId,
    ProjectId,
)
from docscope_domain.states import ProducerType, VersionKind

MetadataValue = str | int | float | bool | None
Metadata = Mapping[str, MetadataValue]


def require_aware_datetime(value: datetime, field_name: str = "timestamp") -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise DomainInvariantError(f"{field_name} must be timezone-aware")
    return value


def require_non_empty(value: str, field_name: str) -> str:
    normalized = value.strip()
    if not normalized:
        raise DomainInvariantError(f"{field_name} must not be empty")
    return normalized


def validate_metadata(metadata: Metadata) -> None:
    for key, value in metadata.items():
        require_non_empty(key, "metadata key")
        if not isinstance(value, str | int | float | bool | None):
            raise DomainInvariantError("metadata values must be JSON scalar values")


@dataclass(frozen=True, slots=True)
class ProjectScope:
    organization_id: OrganizationId
    project_id: ProjectId


@dataclass(frozen=True, slots=True)
class DocumentScope:
    organization_id: OrganizationId
    project_id: ProjectId
    document_id: DocumentId


@dataclass(frozen=True, slots=True)
class PageNumber:
    value: int

    def __post_init__(self) -> None:
        if self.value < 1:
            raise DomainInvariantError("page number must be one-based")


@dataclass(frozen=True, slots=True)
class PageDimensions:
    width: int
    height: int
    rotation: int = 0

    def __post_init__(self) -> None:
        if self.width <= 0 or self.height <= 0:
            raise DomainInvariantError("page dimensions must be positive")
        if self.rotation not in {0, 90, 180, 270}:
            raise DomainInvariantError("page rotation must be 0, 90, 180, or 270")


@dataclass(frozen=True, slots=True)
class Checksum:
    algorithm: str
    value: str

    def __post_init__(self) -> None:
        algorithm = require_non_empty(self.algorithm, "checksum algorithm").lower()
        value = require_non_empty(self.value, "checksum value").lower()
        if algorithm not in {"sha256", "sha512"}:
            raise DomainInvariantError("checksum algorithm must be sha256 or sha512")
        expected_length = 64 if algorithm == "sha256" else 128
        if len(value) != expected_length:
            raise DomainInvariantError(f"{algorithm} checksum must be {expected_length} hex chars")
        if not all(char in "0123456789abcdef" for char in value):
            raise DomainInvariantError("checksum value must be hexadecimal")
        object.__setattr__(self, "algorithm", algorithm)
        object.__setattr__(self, "value", value)

    def stable_key(self) -> str:
        return f"{self.algorithm}:{self.value}"


@dataclass(frozen=True, slots=True)
class CorrelationId:
    value: str

    def __post_init__(self) -> None:
        require_non_empty(self.value, "correlation id")

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True, slots=True)
class VersionReference:
    kind: VersionKind
    version_id: EntityId
    version_key: str

    def __post_init__(self) -> None:
        require_non_empty(self.version_key, "version key")

    def stable_key(self) -> str:
        return f"{self.kind.value}:{self.version_id.value}:{self.version_key}"


@dataclass(frozen=True, slots=True)
class Provenance:
    producer_type: ProducerType
    producer_version: str
    execution_id: PipelineExecutionId | None = None
    stage_id: PipelineStageId | None = None
    plugin_version: VersionReference | None = None

    def __post_init__(self) -> None:
        require_non_empty(self.producer_version, "producer version")
        if self.plugin_version is not None and self.plugin_version.kind is not VersionKind.PLUGIN:
            raise DomainInvariantError("plugin provenance must reference a plugin version")
