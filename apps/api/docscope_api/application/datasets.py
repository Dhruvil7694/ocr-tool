"""P09 dataset and ground-truth foundation."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Protocol

from docscope_domain import DocumentId, ProjectId, ProjectScope, UserId

SUPPORTED_GROUND_TRUTH_SCHEMA_VERSION = 1


class DatasetPurpose(StrEnum):
    GOLDEN = "golden"
    REGRESSION = "regression"
    PRODUCTION_SAMPLE = "production_sample"
    STRESS = "stress"
    SYNTHETIC = "synthetic"
    CUSTOM = "custom"


class GroundTruthStatus(StrEnum):
    DRAFT = "draft"
    LOCKED = "locked"
    ARCHIVED = "archived"


class GroundTruthValueType(StrEnum):
    STRING = "string"
    NUMBER = "number"
    CURRENCY = "currency"
    DATE = "date"
    BOOLEAN = "boolean"
    ADDRESS = "address"
    JSON = "json"


class GroundTruthSource(StrEnum):
    HUMAN = "human"
    IMPORTED = "imported"
    SYNTHETIC = "synthetic"


class DatasetError(Exception):
    code = "DATASET_ERROR"


class DatasetValidationError(DatasetError):
    code = "VALIDATION_FAILED"


class DatasetNotFoundError(DatasetError):
    code = "NOT_FOUND"


class DatasetConflictError(DatasetError):
    code = "CONFLICT"


class DatasetImmutableError(DatasetError):
    code = "IMMUTABLE_RESOURCE"


@dataclass(frozen=True, slots=True)
class DatasetCreateCommand:
    project_id: ProjectId
    name: str
    purpose: str
    description: str | None
    created_by_user_id: UserId


@dataclass(frozen=True, slots=True)
class DatasetVersionCreateCommand:
    dataset_id: str
    version_key: str
    document_ids: tuple[DocumentId, ...]
    selection_rule: Mapping[str, object]
    created_by_user_id: UserId


@dataclass(frozen=True, slots=True)
class GroundTruthSetCreateCommand:
    dataset_version_id: str
    version_key: str
    schema_version_id: str
    created_by_user_id: UserId


@dataclass(frozen=True, slots=True)
class GroundTruthRecordInput:
    document_id: DocumentId
    field_key: str
    expected_value: object
    value_type: str
    source: str
    page_id: str | None = None
    bbox: Mapping[str, object] | None = None


@dataclass(frozen=True, slots=True)
class GroundTruthRecordUpsertCommand:
    ground_truth_set_id: str
    records: tuple[GroundTruthRecordInput, ...]
    created_by_user_id: UserId


@dataclass(frozen=True, slots=True)
class DatasetView:
    dataset_id: str
    organization_id: str
    project_id: str
    name: str
    description: str | None
    purpose: str
    created_by_user_id: str
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class DatasetVersionView:
    dataset_version_id: str
    organization_id: str
    project_id: str
    dataset_id: str
    version_key: str
    selection_rule: Mapping[str, object]
    document_count: int
    selection_hash: str
    frozen_at: datetime
    created_by_user_id: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class DatasetDocumentView:
    document_id: str
    filename: str
    checksum: str
    page_count: int
    status: str
    created_at: datetime
    member_created_at: datetime


@dataclass(frozen=True, slots=True)
class CoverageSummary:
    dataset_version_id: str
    ground_truth_set_id: str
    total_documents: int
    labeled_documents: int
    missing_document_ids: tuple[str, ...]
    document_coverage_percent: float
    field_record_count: int
    value_type_counts: Mapping[str, int]
    source_counts: Mapping[str, int]


@dataclass(frozen=True, slots=True)
class GroundTruthSetView:
    ground_truth_set_id: str
    organization_id: str
    project_id: str
    dataset_version_id: str
    version_key: str
    schema_version_id: str
    status: str
    coverage: Mapping[str, object]
    created_by_user_id: str
    locked_at: datetime | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class GroundTruthRecordView:
    record_id: str
    organization_id: str
    project_id: str
    ground_truth_set_id: str
    document_id: str
    page_id: str | None
    field_key: str
    expected_value: object
    value_type: str
    bbox: Mapping[str, object] | None
    source: str
    created_by_user_id: str
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class GroundTruthImportResult:
    ground_truth_set: GroundTruthSetView
    records: tuple[GroundTruthRecordView, ...]
    coverage: CoverageSummary


class DatasetStore(Protocol):
    def project_scope(self, project_id: ProjectId) -> ProjectScope | None:
        """Return active project scope."""

    def create_dataset(
        self, command: DatasetCreateCommand, scope: ProjectScope, *, now: datetime
    ) -> DatasetView:
        """Create a logical dataset."""

    def list_datasets(self, project_id: ProjectId) -> tuple[DatasetView, ...]:
        """List project datasets."""

    def dataset(self, dataset_id: str) -> DatasetView | None:
        """Return a dataset."""

    def create_dataset_version(
        self, command: DatasetVersionCreateCommand, dataset: DatasetView, *, now: datetime
    ) -> DatasetVersionView:
        """Create an immutable dataset version."""

    def list_dataset_versions(self, dataset_id: str) -> tuple[DatasetVersionView, ...]:
        """List dataset versions."""

    def dataset_version(self, dataset_version_id: str) -> DatasetVersionView | None:
        """Return a dataset version."""

    def list_dataset_documents(
        self, dataset_version_id: str
    ) -> tuple[DatasetDocumentView, ...]:
        """List frozen dataset members."""

    def create_ground_truth_set(
        self,
        command: GroundTruthSetCreateCommand,
        dataset_version: DatasetVersionView,
        *,
        now: datetime,
    ) -> GroundTruthSetView:
        """Create a draft ground-truth set."""

    def list_ground_truth_sets(
        self, dataset_version_id: str
    ) -> tuple[GroundTruthSetView, ...]:
        """List ground-truth sets for a dataset version."""

    def upsert_ground_truth_records(
        self, command: GroundTruthRecordUpsertCommand, *, now: datetime
    ) -> GroundTruthImportResult:
        """Upsert draft ground-truth records."""

    def lock_ground_truth_set(
        self, ground_truth_set_id: str, *, now: datetime
    ) -> GroundTruthSetView:
        """Lock a draft ground-truth set."""


class DatasetService:
    def __init__(self, store: DatasetStore) -> None:
        self._store = store

    def create_dataset(
        self, command: DatasetCreateCommand, *, now: datetime | None = None
    ) -> DatasetView:
        scope = self._require_project(command.project_id)
        _validate_non_empty(command.name, "name")
        _enum_value(DatasetPurpose, command.purpose, "dataset purpose")
        return self._store.create_dataset(command, scope, now=now or _now())

    def list_datasets(self, project_id: ProjectId) -> tuple[DatasetView, ...]:
        self._require_project(project_id)
        return self._store.list_datasets(project_id)

    def create_dataset_version(
        self, command: DatasetVersionCreateCommand, *, now: datetime | None = None
    ) -> DatasetVersionView:
        dataset = self._require_dataset(command.dataset_id)
        _validate_non_empty(command.version_key, "version_key")
        if not command.document_ids:
            raise DatasetValidationError("dataset version must include at least one document")
        _reject_duplicate_ids(tuple(document_id.value for document_id in command.document_ids))
        _require_json_object(command.selection_rule, "selection_rule")
        return self._store.create_dataset_version(command, dataset, now=now or _now())

    def list_dataset_versions(self, dataset_id: str) -> tuple[DatasetVersionView, ...]:
        self._require_dataset(dataset_id)
        return self._store.list_dataset_versions(dataset_id)

    def dataset_version(self, dataset_version_id: str) -> DatasetVersionView:
        return self._require_dataset_version(dataset_version_id)

    def list_dataset_documents(
        self, dataset_version_id: str
    ) -> tuple[DatasetDocumentView, ...]:
        self._require_dataset_version(dataset_version_id)
        return self._store.list_dataset_documents(dataset_version_id)

    def create_ground_truth_set(
        self, command: GroundTruthSetCreateCommand, *, now: datetime | None = None
    ) -> GroundTruthSetView:
        dataset_version = self._require_dataset_version(command.dataset_version_id)
        _validate_non_empty(command.version_key, "version_key")
        _validate_non_empty(command.schema_version_id, "schema_version_id")
        return self._store.create_ground_truth_set(
            command,
            dataset_version,
            now=now or _now(),
        )

    def list_ground_truth_sets(
        self, dataset_version_id: str
    ) -> tuple[GroundTruthSetView, ...]:
        self._require_dataset_version(dataset_version_id)
        return self._store.list_ground_truth_sets(dataset_version_id)

    def upsert_ground_truth_records(
        self, command: GroundTruthRecordUpsertCommand, *, now: datetime | None = None
    ) -> GroundTruthImportResult:
        if not command.records:
            raise DatasetValidationError("ground-truth import must include at least one record")
        seen: set[tuple[str, str]] = set()
        for record in command.records:
            validate_ground_truth_record(record)
            key = (record.document_id.value, record.field_key)
            if key in seen:
                raise DatasetValidationError(
                    "duplicate document_id and field_key in one import payload"
                )
            seen.add(key)
        return self._store.upsert_ground_truth_records(command, now=now or _now())

    def lock_ground_truth_set(
        self, ground_truth_set_id: str, *, now: datetime | None = None
    ) -> GroundTruthSetView:
        _validate_non_empty(ground_truth_set_id, "ground_truth_set_id")
        return self._store.lock_ground_truth_set(ground_truth_set_id, now=now or _now())

    def _require_project(self, project_id: ProjectId) -> ProjectScope:
        scope = self._store.project_scope(project_id)
        if scope is None:
            raise DatasetNotFoundError(f"project {project_id.value} was not found")
        return scope

    def _require_dataset(self, dataset_id: str) -> DatasetView:
        _validate_non_empty(dataset_id, "dataset_id")
        dataset = self._store.dataset(dataset_id)
        if dataset is None:
            raise DatasetNotFoundError(f"dataset {dataset_id} was not found")
        return dataset

    def _require_dataset_version(self, dataset_version_id: str) -> DatasetVersionView:
        _validate_non_empty(dataset_version_id, "dataset_version_id")
        dataset_version = self._store.dataset_version(dataset_version_id)
        if dataset_version is None:
            raise DatasetNotFoundError(
                f"dataset version {dataset_version_id} was not found"
            )
        return dataset_version


def validate_ground_truth_record(record: GroundTruthRecordInput) -> None:
    _validate_non_empty(record.field_key, "field_key")
    _enum_value(GroundTruthValueType, record.value_type, "ground-truth value type")
    _enum_value(GroundTruthSource, record.source, "ground-truth source")
    _validate_expected_value(record.expected_value, GroundTruthValueType(record.value_type))
    if record.bbox is not None:
        _validate_bbox(record.bbox)


def selection_hash(document_ids: Sequence[DocumentId], selection_rule: Mapping[str, object]) -> str:
    _reject_duplicate_ids(tuple(document_id.value for document_id in document_ids))
    canonical = {
        "document_ids": sorted(document_id.value for document_id in document_ids),
        "selection_rule": _jsonable(selection_rule),
    }
    payload = json.dumps(canonical, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def coverage_summary(
    *,
    dataset_version_id: str,
    ground_truth_set_id: str,
    dataset_document_ids: Sequence[str],
    records: Sequence[GroundTruthRecordView],
) -> CoverageSummary:
    all_document_ids = tuple(sorted(dataset_document_ids))
    labeled_document_ids = {record.document_id for record in records}
    missing = tuple(
        document_id for document_id in all_document_ids if document_id not in labeled_document_ids
    )
    total = len(all_document_ids)
    labeled = total - len(missing)
    percent = round((labeled / total * 100), 6) if total else 0.0
    return CoverageSummary(
        dataset_version_id=dataset_version_id,
        ground_truth_set_id=ground_truth_set_id,
        total_documents=total,
        labeled_documents=labeled,
        missing_document_ids=missing,
        document_coverage_percent=percent,
        field_record_count=len(records),
        value_type_counts=dict(Counter(record.value_type for record in records)),
        source_counts=dict(Counter(record.source for record in records)),
    )


def coverage_to_json(coverage: CoverageSummary) -> dict[str, object]:
    return {
        "dataset_version_id": coverage.dataset_version_id,
        "ground_truth_set_id": coverage.ground_truth_set_id,
        "total_documents": coverage.total_documents,
        "labeled_documents": coverage.labeled_documents,
        "missing_document_ids": list(coverage.missing_document_ids),
        "document_coverage_percent": coverage.document_coverage_percent,
        "field_record_count": coverage.field_record_count,
        "value_type_counts": dict(coverage.value_type_counts),
        "source_counts": dict(coverage.source_counts),
    }


def _validate_expected_value(value: object, value_type: GroundTruthValueType) -> None:
    if isinstance(value, dict) and value.get("missing") is True:
        return
    if value_type is GroundTruthValueType.STRING and not isinstance(value, str):
        raise DatasetValidationError("string expected_value must be a string")
    if value_type is GroundTruthValueType.NUMBER and (
        not isinstance(value, int | float) or isinstance(value, bool)
    ):
        raise DatasetValidationError("number expected_value must be numeric")
    if value_type is GroundTruthValueType.BOOLEAN and not isinstance(value, bool):
        raise DatasetValidationError("boolean expected_value must be a boolean")
    if value_type is GroundTruthValueType.DATE and not isinstance(value, str):
        raise DatasetValidationError("date expected_value must be an ISO date string")
    if value_type is GroundTruthValueType.CURRENCY and not isinstance(
        value, str | int | float | dict
    ):
        raise DatasetValidationError("currency expected_value must be string, number, or object")
    if value_type is GroundTruthValueType.ADDRESS and not isinstance(value, str | dict):
        raise DatasetValidationError("address expected_value must be string or object")
    _jsonable(value)


def _validate_bbox(bbox: Mapping[str, object]) -> None:
    required = ("x", "y", "width", "height")
    if set(required) - set(bbox):
        raise DatasetValidationError("bbox must include x, y, width, and height")
    numeric_values: list[float] = []
    for key in required:
        value = bbox[key]
        if not isinstance(value, int | float) or isinstance(value, bool):
            raise DatasetValidationError("bbox coordinates must be numeric")
        numeric_values.append(float(value))
    x, y, width, height = numeric_values
    if float(x) < 0 or float(y) < 0 or float(width) <= 0 or float(height) <= 0:
        raise DatasetValidationError("bbox coordinates must be non-negative with positive size")


def _enum_value(enum_type: type[StrEnum], value: str, label: str) -> None:
    try:
        enum_type(value)
    except ValueError as error:
        raise DatasetValidationError(f"unsupported {label}: {value}") from error


def _validate_non_empty(value: str, label: str) -> None:
    if not value.strip():
        raise DatasetValidationError(f"{label} must be a non-empty string")


def _reject_duplicate_ids(values: Sequence[str]) -> None:
    duplicates = [value for value, count in Counter(values).items() if count > 1]
    if duplicates:
        raise DatasetValidationError(
            f"duplicate ids are not allowed: {', '.join(sorted(duplicates))}"
        )


def _require_json_object(value: Mapping[str, object], label: str) -> None:
    if not isinstance(value, Mapping):
        raise DatasetValidationError(f"{label} must be an object")
    _jsonable(value)


def _jsonable(value: object) -> object:
    try:
        json.dumps(value, sort_keys=True)
    except TypeError as error:
        raise DatasetValidationError("value must be JSON serializable") from error
    return value


def _now() -> datetime:
    return datetime.now(tz=UTC)
