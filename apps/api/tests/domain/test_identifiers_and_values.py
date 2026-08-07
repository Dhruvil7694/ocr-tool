from dataclasses import FrozenInstanceError
from datetime import UTC, datetime

import pytest

from docscope_domain.errors import DomainInvariantError, InvalidIdentifier
from docscope_domain.identifiers import OrganizationId, ProjectId
from docscope_domain.states import ProducerType, VersionKind
from docscope_domain.value_objects import (
    Checksum,
    PageDimensions,
    PageNumber,
    ProjectScope,
    Provenance,
    VersionReference,
    require_aware_datetime,
    validate_metadata,
)


def test_typed_identifier_accepts_stable_values() -> None:
    organization_id = OrganizationId("org_123")
    project_id = ProjectId("project:invoice-prod")

    assert str(organization_id) == "org_123"
    assert organization_id.value != project_id.value


@pytest.mark.parametrize("raw", ["", " org_123", "org 123", "x" * 129])
def test_typed_identifier_rejects_invalid_values(raw: str) -> None:
    with pytest.raises(InvalidIdentifier):
        OrganizationId(raw)


def test_value_objects_are_immutable() -> None:
    page_number = PageNumber(1)

    with pytest.raises(FrozenInstanceError):
        page_number.value = 2  # type: ignore[misc]


def test_page_number_is_one_based() -> None:
    with pytest.raises(DomainInvariantError, match="one-based"):
        PageNumber(0)


def test_page_dimensions_require_positive_size_and_known_rotation() -> None:
    assert PageDimensions(width=100, height=200, rotation=90).rotation == 90

    with pytest.raises(DomainInvariantError):
        PageDimensions(width=0, height=200)
    with pytest.raises(DomainInvariantError):
        PageDimensions(width=100, height=200, rotation=45)


def test_checksum_has_deterministic_stable_key() -> None:
    checksum = Checksum("SHA256", "a" * 64)

    assert checksum.algorithm == "sha256"
    assert checksum.stable_key() == f"sha256:{'a' * 64}"


@pytest.mark.parametrize(
    ("algorithm", "value"),
    [("md5", "a" * 32), ("sha256", "a" * 63), ("sha256", "g" * 64)],
)
def test_checksum_rejects_unsupported_or_malformed_values(algorithm: str, value: str) -> None:
    with pytest.raises(DomainInvariantError):
        Checksum(algorithm, value)


def test_metadata_allows_only_json_scalar_values() -> None:
    validate_metadata({"source": "api", "page_count": 2, "reviewed": False, "note": None})

    with pytest.raises(DomainInvariantError):
        validate_metadata({"nested": {"not": "allowed"}})  # type: ignore[dict-item]


def test_timezone_aware_timestamps_are_required() -> None:
    aware = datetime(2026, 8, 7, tzinfo=UTC)
    assert require_aware_datetime(aware) == aware

    with pytest.raises(DomainInvariantError):
        require_aware_datetime(datetime(2026, 8, 7))


def test_version_reference_is_explicit_and_stable() -> None:
    version = VersionReference(
        kind=VersionKind.PIPELINE,
        version_id=ProjectId("pipeline_v1"),
        version_key="v1",
    )

    assert version.stable_key() == "pipeline:pipeline_v1:v1"


def test_plugin_provenance_must_reference_plugin_version() -> None:
    scope = ProjectScope(OrganizationId("org_1"), ProjectId("project_1"))
    assert scope.project_id.value == "project_1"

    wrong_version = VersionReference(
        kind=VersionKind.PIPELINE,
        version_id=ProjectId("pipeline_v1"),
        version_key="v1",
    )
    with pytest.raises(DomainInvariantError, match="plugin"):
        Provenance(
            producer_type=ProducerType.ADAPTER_PLUGIN,
            producer_version="adapter-1",
            plugin_version=wrong_version,
        )
