from __future__ import annotations

from datetime import UTC, datetime

from fastapi.testclient import TestClient

from docscope_api.application.datasets import (
    CoverageSummary,
    DatasetDocumentView,
    DatasetImmutableError,
    DatasetNotFoundError,
    DatasetService,
    DatasetValidationError,
    DatasetVersionCreateCommand,
    DatasetVersionView,
    DatasetView,
    GroundTruthImportResult,
    GroundTruthRecordUpsertCommand,
    GroundTruthRecordView,
    GroundTruthSetCreateCommand,
    GroundTruthSetView,
)
from docscope_api.config import Settings
from docscope_api.main import create_app
from docscope_domain import ProjectId

NOW = datetime(2026, 8, 9, 14, tzinfo=UTC)


class FakeDatasetService(DatasetService):
    def __init__(
        self,
        *,
        not_found: bool = False,
        invalid: bool = False,
        locked: bool = False,
    ) -> None:
        self.not_found = not_found
        self.invalid = invalid
        self.locked = locked
        self.version_commands: list[DatasetVersionCreateCommand] = []
        self.ground_truth_commands: list[GroundTruthSetCreateCommand] = []
        self.import_commands: list[GroundTruthRecordUpsertCommand] = []

    def list_datasets(self, project_id: ProjectId) -> tuple[DatasetView, ...]:
        if self.not_found:
            raise DatasetNotFoundError("project was not found")
        return (_dataset(project_id.value),)

    def create_dataset_version(
        self, command: DatasetVersionCreateCommand, *, now: datetime | None = None
    ) -> DatasetVersionView:
        if self.invalid:
            raise DatasetValidationError("bad dataset version")
        self.version_commands.append(command)
        return _dataset_version(
            dataset_id=command.dataset_id,
            document_count=len(command.document_ids),
        )

    def dataset_version(self, dataset_version_id: str) -> DatasetVersionView:
        if self.not_found:
            raise DatasetNotFoundError("dataset version was not found")
        return _dataset_version(dataset_version_id=dataset_version_id)

    def list_dataset_documents(self, dataset_version_id: str) -> tuple[DatasetDocumentView, ...]:
        return ()

    def create_ground_truth_set(
        self, command: GroundTruthSetCreateCommand, *, now: datetime | None = None
    ) -> GroundTruthSetView:
        self.ground_truth_commands.append(command)
        return _ground_truth_set(dataset_version_id=command.dataset_version_id)

    def list_ground_truth_sets(self, dataset_version_id: str) -> tuple[GroundTruthSetView, ...]:
        return (_ground_truth_set(dataset_version_id=dataset_version_id),)

    def upsert_ground_truth_records(
        self, command: GroundTruthRecordUpsertCommand, *, now: datetime | None = None
    ) -> GroundTruthImportResult:
        if self.locked:
            raise DatasetImmutableError("locked ground-truth sets cannot be mutated")
        self.import_commands.append(command)
        record = _record(document_id=command.records[0].document_id.value)
        coverage = CoverageSummary(
            dataset_version_id="dataset_version_p09_api",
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
        self, ground_truth_set_id: str, *, now: datetime | None = None
    ) -> GroundTruthSetView:
        return _ground_truth_set(ground_truth_set_id=ground_truth_set_id, status="locked")


def test_list_datasets_returns_project_scoped_items() -> None:
    client = TestClient(
        create_app(
            Settings(environment="test"),
            dataset_service_factory=lambda: FakeDatasetService(),
        )
    )

    response = client.get("/api/v1/projects/project_p09_api/datasets")

    assert response.status_code == 200
    assert response.json()["items"][0]["project_id"] == "project_p09_api"


def test_create_dataset_version_parses_membership_payload() -> None:
    fake = FakeDatasetService()
    client = TestClient(
        create_app(Settings(environment="test"), dataset_service_factory=lambda: fake)
    )

    response = client.post(
        "/api/v1/datasets/dataset_p09_api/versions",
        json={
            "version_key": "v1",
            "document_ids": ["document_1", "document_2"],
            "selection_rule": {"source": "manual"},
            "created_by_user_id": "user_p09_api",
        },
    )

    assert response.status_code == 201
    assert response.json()["document_count"] == 2
    assert fake.version_commands[0].document_ids[1].value == "document_2"


def test_dataset_version_validation_errors_use_standard_envelope() -> None:
    client = TestClient(
        create_app(
            Settings(environment="test"),
            dataset_service_factory=lambda: FakeDatasetService(invalid=True),
        )
    )

    response = client.post(
        "/api/v1/datasets/dataset_p09_api/versions",
        json={
            "version_key": "v1",
            "document_ids": ["document_1"],
            "selection_rule": {"source": "manual"},
            "created_by_user_id": "user_p09_api",
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_FAILED"


def test_ground_truth_record_import_returns_coverage_and_records() -> None:
    fake = FakeDatasetService()
    client = TestClient(
        create_app(Settings(environment="test"), dataset_service_factory=lambda: fake)
    )

    response = client.put(
        "/api/v1/ground-truth-sets/ground_truth_set_p09_api/records",
        json={
            "created_by_user_id": "user_p09_api",
            "records": [
                {
                    "document_id": "document_1",
                    "field_key": "invoice_number",
                    "expected_value": "INV-001",
                    "value_type": "string",
                    "source": "human",
                    "bbox": {"x": 1, "y": 2, "width": 3, "height": 4},
                }
            ],
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["coverage"]["document_coverage_percent"] == 100.0
    assert body["records"][0]["document_id"] == "document_1"
    assert fake.import_commands[0].records[0].bbox == {"x": 1, "y": 2, "width": 3, "height": 4}


def test_locked_ground_truth_import_returns_conflict() -> None:
    client = TestClient(
        create_app(
            Settings(environment="test"),
            dataset_service_factory=lambda: FakeDatasetService(locked=True),
        )
    )

    response = client.put(
        "/api/v1/ground-truth-sets/ground_truth_set_p09_api/records",
        json={
            "created_by_user_id": "user_p09_api",
            "records": [
                {
                    "document_id": "document_1",
                    "field_key": "invoice_number",
                    "expected_value": "INV-001",
                    "value_type": "string",
                    "source": "human",
                }
            ],
        },
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "IMMUTABLE_RESOURCE"


def test_missing_dataset_version_returns_not_found_envelope() -> None:
    client = TestClient(
        create_app(
            Settings(environment="test"),
            dataset_service_factory=lambda: FakeDatasetService(not_found=True),
        )
    )

    response = client.get("/api/v1/dataset-versions/missing")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def _dataset(project_id: str = "project_p09_api") -> DatasetView:
    return DatasetView(
        dataset_id="dataset_p09_api",
        organization_id="org_p09_api",
        project_id=project_id,
        name="Golden invoices",
        description=None,
        purpose="golden",
        created_by_user_id="user_p09_api",
        created_at=NOW,
        updated_at=NOW,
    )


def _dataset_version(
    *,
    dataset_version_id: str = "dataset_version_p09_api",
    dataset_id: str = "dataset_p09_api",
    document_count: int = 1,
) -> DatasetVersionView:
    return DatasetVersionView(
        dataset_version_id=dataset_version_id,
        organization_id="org_p09_api",
        project_id="project_p09_api",
        dataset_id=dataset_id,
        version_key="v1",
        selection_rule={"source": "manual"},
        document_count=document_count,
        selection_hash="sha256:" + "a" * 64,
        frozen_at=NOW,
        created_by_user_id="user_p09_api",
        created_at=NOW,
    )


def _ground_truth_set(
    *,
    ground_truth_set_id: str = "ground_truth_set_p09_api",
    dataset_version_id: str = "dataset_version_p09_api",
    status: str = "draft",
) -> GroundTruthSetView:
    return GroundTruthSetView(
        ground_truth_set_id=ground_truth_set_id,
        organization_id="org_p09_api",
        project_id="project_p09_api",
        dataset_version_id=dataset_version_id,
        version_key="labels-v1",
        schema_version_id="schema_version_p09_api",
        status=status,
        coverage={},
        created_by_user_id="user_p09_api",
        locked_at=NOW if status == "locked" else None,
        created_at=NOW,
    )


def _record(*, document_id: str = "document_1") -> GroundTruthRecordView:
    return GroundTruthRecordView(
        record_id="ground_truth_record_p09_api",
        organization_id="org_p09_api",
        project_id="project_p09_api",
        ground_truth_set_id="ground_truth_set_p09_api",
        document_id=document_id,
        page_id=None,
        field_key="invoice_number",
        expected_value="INV-001",
        value_type="string",
        bbox=None,
        source="human",
        created_by_user_id="user_p09_api",
        created_at=NOW,
        updated_at=NOW,
    )
