"""Deterministic storage locator policy for artifact bytes."""

from urllib.parse import quote, urlparse

from docscope_api.application.artifacts import (
    ArtifactCreateCommand,
    InvalidStorageLocator,
    StorageLocator,
)

_SAFE_SEGMENT_CHARS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.:-"


def _safe_segment(value: str, *, label: str) -> str:
    if not value or value.strip() != value:
        raise InvalidStorageLocator(f"{label} must be a non-empty normalized segment")
    if value in {".", ".."} or "/" in value or "\\" in value:
        raise InvalidStorageLocator(f"{label} contains path traversal characters")
    if any(char not in _SAFE_SEGMENT_CHARS for char in value):
        raise InvalidStorageLocator(f"{label} contains unsupported characters")
    return quote(value, safe=_SAFE_SEGMENT_CHARS)


class DeterministicArtifactKeyPolicy:
    """Builds tenant-scoped object keys without using user-provided paths."""

    def __init__(self, *, bucket: str, prefix: str = "artifacts") -> None:
        self._bucket = _safe_segment(bucket, label="bucket")
        self._prefix = _safe_segment(prefix.strip("/"), label="prefix")

    def locator_for(self, command: ArtifactCreateCommand) -> StorageLocator:
        organization = _safe_segment(command.scope.organization_id.value, label="organization id")
        project = _safe_segment(command.scope.project_id.value, label="project id")
        artifact = _safe_segment(command.artifact_id.value, label="artifact id")
        kind = _safe_segment(command.kind.value, label="artifact kind")
        version = _safe_segment(str(command.artifact_version), label="artifact version")
        key = "/".join(
            (
                self._prefix,
                "organizations",
                organization,
                "projects",
                project,
                "artifacts",
                kind,
                artifact,
                f"v{version}",
            )
        )
        return StorageLocator(f"s3://{self._bucket}/{key}")


def parse_s3_locator(locator: StorageLocator) -> tuple[str, str]:
    parsed = urlparse(locator.value)
    if parsed.scheme != "s3":
        raise InvalidStorageLocator("storage locator must use s3 scheme")
    if not parsed.netloc:
        raise InvalidStorageLocator("storage locator must include a bucket")
    key = parsed.path.lstrip("/")
    if not key:
        raise InvalidStorageLocator("storage locator must include an object key")
    if any(segment in {"", ".", ".."} for segment in key.split("/")):
        raise InvalidStorageLocator("storage locator contains unsafe key segments")
    return parsed.netloc, key
