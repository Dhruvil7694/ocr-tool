from __future__ import annotations

from datetime import UTC, datetime

import pytest

from docscope_api.application.datasets import (
    CoverageSummary,
    DatasetCreateCommand,
    DatasetDocumentView,
    DatasetNotFoundError,
    DatasetService,
    DatasetValidationError,
    DatasetVersionCreateCommand,
    DatasetVersionView,
    DatasetView,
    GroundTruthImportResult,
    GroundTruthRecordInput,
    GroundTruthRecordUpsertCommand,
    GroundTruthRecordView,
    GroundTruthSetCreateCommand,
    GroundTruthSetView,
    coverage_summary,
    selection_hash,
    validate_ground_truth_record,
)
from docscope_domain import DocumentId, OrganizationId, ProjectId, ProjectScope, UserId

NOW = datetime(2026, 8, 9, 13, tzinfo=UTC)
SCOPE = ProjectScope(OrganizationId("org_p09_unit"), ProjectId("project_p09_unit"))


class FakeDatasetStore:
    def __init__(self) -> None:
        self._dataset = _dataset()
        self._dataset_version = _dataset_version()
        self.import_commands: list[GroundTruthRecordUpsertCommand] = []

    def project_scope(self, project_id: ProjectId) -> ProjectScope | None:
        return SCOPE if project_id == SCOPE.project_id else None

    def create_dataset(
        self, command: DatasetCreateCommand, scope: ProjectScope, *, now: datetime
    ) -> DatasetView:
        return _dataset(name=command.name, purpose=command.purpose, created_at=now)

    def list_datasets(self, project_id: ProjectId) -> tuple[DatasetView, ...]:
        return (self._dataset,)

    def dataset(self, dataset_id: str) -> DatasetView | None:
        return self._dataset if dataset_id == self._dataset.dataset_id else None

    def create_dataset_version(
        self, command: DatasetVersionCreateCommand, dataset: DatasetView, *, now: datetime
    ) -> DatasetVersionView:
        return _dataset_version(document_count=len(command.document_ids), frozen_at=now)

    def list_dataset_versions(self, dataset_id: str) -> tuple[DatasetVersionView, ...]:
        return (self._dataset_version,)

    def dataset_version(self, dataset_version_id: str) -> DatasetVersionView | None:
        return (
            self._dataset_version
            if dataset_version_id == self._dataset_version.dataset_version_id
            else None
        )

    def list_dataset_documents(self, dataset_version_id: str) -> tuple[DatasetDocumentView, ...]:
        return ()

    def create_ground_truth_set(
        self,
        command: GroundTruthSetCreateCommand,
        dataset_version: DatasetVersionView,
        *,
        now: datetime,
    ) -> GroundTruthSetView:
        return _ground_truth_set()

    def list_ground_truth_sets(self, dataset_version_id: str) -> tuple[GroundTruthSetView, ...]:
        return (_ground_truth_set(),)

    def upsert_ground_truth_records(
        self, command: GroundTruthRecordUpsertCommand, *, now: datetime
    ) -> GroundTruthImportResult:
        self.import_commands.append(command)
        record = _record(command.records[0].document_id.value, command.records[0].field_key)
        coverage = CoverageSummary(
            dataset_version_id="dataset_version_p09_unit",
            ground_truth_set_id=command.ground_truth_set_id,
            total_documents=1,
            labeled_documents=1,
            missing_document_ids=(),
            document_coverage_percent=100.0,
            field_record_count=1,
            value_type_counts={"string": 1},
            source_counts={"human": 1},
        )
        return GroundTruthImportResult(_ground_truth_set(), (record,), coverage)

    def lock_ground_truth_set(
        self, ground_truth_set_id: str, *, now: datetime
    ) -> GroundTruthSetView:
        return _ground_truth_set(status="locked", locked_at=now)


def test_selection_hash_is_stable_for_document_order_and_rule_key_order() -> None:
    first = selection_hash(
        (DocumentId("document_b"), DocumentId("document_a")),
        {"source": "manual", "tags": ["golden", "invoice"]},
    )
    second = selection_hash(
        (DocumentId("document_a"), DocumentId("document_b")),
        {"tags": ["golden", "invoice"], "source": "manual"},
    )

    assert first == second
    assert first.startswith("sha256:")


def test_create_dataset_version_rejects_duplicate_document_ids_before_store() -> None:
    service = DatasetService(FakeDatasetStore())

    with pytest.raises(DatasetValidationError, match="duplicate ids"):
        service.create_dataset_version(
            DatasetVersionCreateCommand(
                dataset_id="dataset_p09_unit",
                version_key="v1",
                document_ids=(DocumentId("document_1"), DocumentId("document_1")),
                selection_rule={},
                created_by_user_id=UserId("user_p09_unit"),
            ),
            now=NOW,
        )


def test_unknown_dataset_blocks_version_creation() -> None:
    service = DatasetService(FakeDatasetStore())

    with pytest.raises(DatasetNotFoundError):
        service.create_dataset_version(
            DatasetVersionCreateCommand(
                dataset_id="missing",
                version_key="v1",
                document_ids=(DocumentId("document_1"),),
                selection_rule={},
                created_by_user_id=UserId("user_p09_unit"),
            ),
            now=NOW,
        )


def test_ground_truth_record_validation_enforces_type_and_bbox() -> None:
    validate_ground_truth_record(
        GroundTruthRecordInput(
            document_id=DocumentId("document_1"),
            field_key="invoice_number",
            expected_value="INV-001",
            value_type="string",
            source="human",
            bbox={"x": 1, "y": 2, "width": 3, "height": 4},
        )
    )

    with pytest.raises(DatasetValidationError, match="numeric"):
        validate_ground_truth_record(
            GroundTruthRecordInput(
                document_id=DocumentId("document_1"),
                field_key="total",
                expected_value="not-a-number",
                value_type="number",
                source="human",
            )
        )

    with pytest.raises(DatasetValidationError, match="bbox"):
        validate_ground_truth_record(
            GroundTruthRecordInput(
                document_id=DocumentId("document_1"),
                field_key="total",
                expected_value=100,
                value_type="number",
                source="human",
                bbox={"x": 0, "y": 0, "width": 0, "height": 10},
            )
        )


def test_import_rejects_duplicate_document_field_pairs_in_one_payload() -> None:
    store = FakeDatasetStore()
    service = DatasetService(store)

    with pytest.raises(DatasetValidationError, match="duplicate document_id and field_key"):
        service.upsert_ground_truth_records(
            GroundTruthRecordUpsertCommand(
                ground_truth_set_id="ground_truth_set_p09_unit",
                records=(
                    _record_input("document_1", "invoice_number"),
                    _record_input("document_1", "invoice_number"),
                ),
                created_by_user_id=UserId("user_p09_unit"),
            )
        )

    assert store.import_commands == []


def test_coverage_summary_counts_labeled_documents_and_record_dimensions() -> None:
    summary = coverage_summary(
        dataset_version_id="dataset_version_p09_unit",
        ground_truth_set_id="ground_truth_set_p09_unit",
        dataset_document_ids=("document_2", "document_1", "document_3"),
        records=(
            _record("document_1", "invoice_number", value_type="string", source="human"),
            _record("document_2", "total", value_type="currency", source="imported"),
        ),
    )

    assert summary.total_documents == 3
    assert summary.labeled_documents == 2
    assert summary.missing_document_ids == ("document_3",)
    assert summary.document_coverage_percent == 66.666667
    assert summary.value_type_counts == {"string": 1, "currency": 1}
    assert summary.source_counts == {"human": 1, "imported": 1}


def _record_input(document_id: str, field_key: str) -> GroundTruthRecordInput:
    return GroundTruthRecordInput(
        document_id=DocumentId(document_id),
        field_key=field_key,
        expected_value="INV-001",
        value_type="string",
        source="human",
    )


def _dataset(
    *,
    name: str = "Golden invoices",
    purpose: str = "golden",
    created_at: datetime = NOW,
) -> DatasetView:
    return DatasetView(
        dataset_id="dataset_p09_unit",
        organization_id=SCOPE.organization_id.value,
        project_id=SCOPE.project_id.value,
        name=name,
        description=None,
        purpose=purpose,
        created_by_user_id="user_p09_unit",
        created_at=created_at,
        updated_at=created_at,
    )


def _dataset_version(
    *,
    document_count: int = 1,
    frozen_at: datetime = NOW,
) -> DatasetVersionView:
    return DatasetVersionView(
        dataset_version_id="dataset_version_p09_unit",
        organization_id=SCOPE.organization_id.value,
        project_id=SCOPE.project_id.value,
        dataset_id="dataset_p09_unit",
        version_key="v1",
        selection_rule={"source": "manual"},
        document_count=document_count,
        selection_hash="sha256:" + "a" * 64,
        frozen_at=frozen_at,
        created_by_user_id="user_p09_unit",
        created_at=frozen_at,
    )


def _ground_truth_set(
    *,
    status: str = "draft",
    locked_at: datetime | None = None,
) -> GroundTruthSetView:
    return GroundTruthSetView(
        ground_truth_set_id="ground_truth_set_p09_unit",
        organization_id=SCOPE.organization_id.value,
        project_id=SCOPE.project_id.value,
        dataset_version_id="dataset_version_p09_unit",
        version_key="labels-v1",
        schema_version_id="schema_version_p09_unit",
        status=status,
        coverage={},
        created_by_user_id="user_p09_unit",
        locked_at=locked_at,
        created_at=NOW,
    )


def _record(
    document_id: str,
    field_key: str,
    *,
    value_type: str = "string",
    source: str = "human",
) -> GroundTruthRecordView:
    return GroundTruthRecordView(
        record_id=f"record_{document_id}_{field_key}",
        organization_id=SCOPE.organization_id.value,
        project_id=SCOPE.project_id.value,
        ground_truth_set_id="ground_truth_set_p09_unit",
        document_id=document_id,
        page_id=None,
        field_key=field_key,
        expected_value="INV-001",
        value_type=value_type,
        bbox=None,
        source=source,
        created_by_user_id="user_p09_unit",
        created_at=NOW,
        updated_at=NOW,
    )
