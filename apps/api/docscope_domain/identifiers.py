"""Strongly typed domain identifiers."""

from dataclasses import dataclass
from typing import ClassVar

from docscope_domain.errors import InvalidIdentifier

_MAX_IDENTIFIER_LENGTH = 128
_ALLOWED_EXTRA_CHARS = {"_", "-", ".", ":"}


@dataclass(frozen=True, slots=True)
class EntityId:
    """A stable, typed identifier owned by the domain."""

    value: str
    label: ClassVar[str] = "entity"

    def __post_init__(self) -> None:
        normalized = self.value.strip()
        if normalized != self.value:
            raise InvalidIdentifier(f"{self.label} id must not contain surrounding whitespace")
        if not normalized:
            raise InvalidIdentifier(f"{self.label} id must not be empty")
        if len(normalized) > _MAX_IDENTIFIER_LENGTH:
            raise InvalidIdentifier(f"{self.label} id is too long")
        if any(not (char.isalnum() or char in _ALLOWED_EXTRA_CHARS) for char in normalized):
            raise InvalidIdentifier(f"{self.label} id contains unsupported characters")

    def __str__(self) -> str:
        return self.value


class OrganizationId(EntityId):
    label = "organization"


class UserId(EntityId):
    label = "user"


class ProjectId(EntityId):
    label = "project"


class DocumentId(EntityId):
    label = "document"


class PageId(EntityId):
    label = "page"


class ArtifactId(EntityId):
    label = "artifact"


class TraceId(EntityId):
    label = "trace"


class PipelineExecutionId(EntityId):
    label = "pipeline execution"


class PipelineStageId(EntityId):
    label = "pipeline stage"


class JobId(EntityId):
    label = "job"
