from __future__ import annotations

from datetime import UTC, datetime

import pytest
import sqlalchemy as sa
from sqlalchemy import create_engine
from sqlalchemy.engine import Connection
from sqlalchemy.exc import SQLAlchemyError

from docscope_api.application.datasets import (
    DatasetConflictError,
    DatasetCreateCommand,
    DatasetImmutableError,
    DatasetService,
    DatasetValidationError,
    DatasetVersionCreateCommand,
    GroundTruthRecordInput,
    GroundTruthRecordUpsertCommand,
    GroundTruthSetCreateCommand,
)
from docscope_api.config import get_settings
from docscope_api.infrastructure.database.datasets import SqlDatasetStore
from docscope_api.infrastructure.database.schema import (
    dataset_version_documents,
    dataset_versions,
    datasets,
    documents,
    ground_truth_records,
    ground_truth_sets,
    organizations,
    pages,
    projects,
    schema_versions,
    users,
)
from docscope_domain import DocumentId, ProjectId, UserId

NOW = datetime(2026, 8, 9, 15, tzinfo=UTC)
ORG_ID = "org_p09_test"
PROJECT_ID = "project_p09_test"
OTHER_PROJECT_ID = "project_p09_other"
USER_ID = "user_p09_test"
DOCUMENT_1_ID = "document_p09_test_1"
DOCUMENT_2_ID = "document_p09_test_2"
OUTSIDE_DOCUMENT_ID = "document_p09_outside"
PAGE_1_ID = "page_p09_test_1"
PAGE_2_ID = "page_p09_test_2"
SCHEMA_VERSION_ID = "schema_version_p09_test"


def _database_available() -> bool:
    try:
        engine = create_engine(get_settings().database_url, connect_args={"connect_timeout": 2})
        with engine.connect() as connection:
            connection.execute(sa.text("select 1"))
        engine.dispose()
    except Exception:
        return False
    return True


pytestmark = pytest.mark.skipif(
    not _database_available(),
    reason="local Postgres is not available for P09 dataset integration tests",
)


def test_dataset_ground_truth_lifecycle_is_immutable_and_covered() -> None:
    engine = create_engine(get_settings().database_url)
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                _seed(connection)
                service = DatasetService(SqlDatasetStore(connection))

                dataset = service.create_dataset(
                    DatasetCreateCommand(
                        project_id=ProjectId(PROJECT_ID),
                        name="Golden invoices",
                        purpose="golden",
                        description="Stable invoice benchmark",
                        created_by_user_id=UserId(USER_ID),
                    ),
                    now=NOW,
                )
                version = service.create_dataset_version(
                    DatasetVersionCreateCommand(
                        dataset_id=dataset.dataset_id,
                        version_key="v1",
                        document_ids=(DocumentId(DOCUMENT_2_ID), DocumentId(DOCUMENT_1_ID)),
                        selection_rule={"source": "manual"},
                        created_by_user_id=UserId(USER_ID),
                    ),
                    now=NOW,
                )
                retry = service.create_dataset_version(
                    DatasetVersionCreateCommand(
                        dataset_id=dataset.dataset_id,
                        version_key="v1",
                        document_ids=(DocumentId(DOCUMENT_1_ID), DocumentId(DOCUMENT_2_ID)),
                        selection_rule={"source": "manual"},
                        created_by_user_id=UserId(USER_ID),
                    ),
                    now=NOW,
                )

                assert retry == version
                assert version.document_count == 2
                document_ids = [
                    document.document_id
                    for document in service.list_dataset_documents(version.dataset_version_id)
                ]
                assert document_ids == [
                    DOCUMENT_1_ID,
                    DOCUMENT_2_ID,
                ]

                with pytest.raises(DatasetConflictError, match="version_key"):
                    service.create_dataset_version(
                        DatasetVersionCreateCommand(
                            dataset_id=dataset.dataset_id,
                            version_key="v1",
                            document_ids=(DocumentId(DOCUMENT_1_ID),),
                            selection_rule={"source": "manual"},
                            created_by_user_id=UserId(USER_ID),
                        ),
                        now=NOW,
                    )

                ground_truth_set = service.create_ground_truth_set(
                    GroundTruthSetCreateCommand(
                        dataset_version_id=version.dataset_version_id,
                        version_key="labels-v1",
                        schema_version_id=SCHEMA_VERSION_ID,
                        created_by_user_id=UserId(USER_ID),
                    ),
                    now=NOW,
                )
                imported = service.upsert_ground_truth_records(
                    GroundTruthRecordUpsertCommand(
                        ground_truth_set_id=ground_truth_set.ground_truth_set_id,
                        records=(
                            GroundTruthRecordInput(
                                document_id=DocumentId(DOCUMENT_1_ID),
                                page_id=PAGE_1_ID,
                                field_key="invoice_number",
                                expected_value="INV-001",
                                value_type="string",
                                source="human",
                                bbox={"x": 10, "y": 20, "width": 100, "height": 24},
                            ),
                        ),
                        created_by_user_id=UserId(USER_ID),
                    ),
                    now=NOW,
                )

                assert imported.coverage.total_documents == 2
                assert imported.coverage.labeled_documents == 1
                assert imported.coverage.missing_document_ids == (DOCUMENT_2_ID,)
                assert imported.records[0].field_key == "invoice_number"

                with pytest.raises(DatasetValidationError, match="not in the dataset"):
                    service.upsert_ground_truth_records(
                        GroundTruthRecordUpsertCommand(
                            ground_truth_set_id=ground_truth_set.ground_truth_set_id,
                            records=(
                                GroundTruthRecordInput(
                                    document_id=DocumentId(OUTSIDE_DOCUMENT_ID),
                                    field_key="invoice_number",
                                    expected_value="INV-999",
                                    value_type="string",
                                    source="human",
                                ),
                            ),
                            created_by_user_id=UserId(USER_ID),
                        ),
                        now=NOW,
                    )

                with pytest.raises(DatasetValidationError, match="page_id"):
                    service.upsert_ground_truth_records(
                        GroundTruthRecordUpsertCommand(
                            ground_truth_set_id=ground_truth_set.ground_truth_set_id,
                            records=(
                                GroundTruthRecordInput(
                                    document_id=DocumentId(DOCUMENT_1_ID),
                                    page_id=PAGE_2_ID,
                                    field_key="total",
                                    expected_value="100.00",
                                    value_type="currency",
                                    source="human",
                                ),
                            ),
                            created_by_user_id=UserId(USER_ID),
                        ),
                        now=NOW,
                    )

                locked = service.lock_ground_truth_set(
                    ground_truth_set.ground_truth_set_id,
                    now=NOW,
                )
                locked_again = service.lock_ground_truth_set(
                    ground_truth_set.ground_truth_set_id,
                    now=datetime(2026, 8, 9, 16, tzinfo=UTC),
                )

                assert locked.status == "locked"
                assert locked_again.locked_at == locked.locked_at

                with pytest.raises(DatasetImmutableError):
                    service.upsert_ground_truth_records(
                        GroundTruthRecordUpsertCommand(
                            ground_truth_set_id=ground_truth_set.ground_truth_set_id,
                            records=(
                                GroundTruthRecordInput(
                                    document_id=DocumentId(DOCUMENT_2_ID),
                                    field_key="invoice_number",
                                    expected_value="INV-002",
                                    value_type="string",
                                    source="human",
                                ),
                            ),
                            created_by_user_id=UserId(USER_ID),
                        ),
                        now=NOW,
                    )

                replacement = service.create_ground_truth_set(
                    GroundTruthSetCreateCommand(
                        dataset_version_id=version.dataset_version_id,
                        version_key="labels-v2",
                        schema_version_id=SCHEMA_VERSION_ID,
                        created_by_user_id=UserId(USER_ID),
                    ),
                    now=NOW,
                )

                assert replacement.status == "draft"
                assert _count(connection, datasets) == 1
                assert _count(connection, dataset_versions) == 1
                assert _membership_count(connection, version.dataset_version_id) == 2
                assert _count(connection, ground_truth_sets) == 2
                assert _count(connection, ground_truth_records) == 1
            finally:
                transaction.rollback()
    except SQLAlchemyError as error:
        pytest.skip(f"local Postgres schema unavailable for P09 integration: {error}")
    finally:
        engine.dispose()


def _seed(connection: Connection) -> None:
    _cleanup(connection)
    connection.execute(
        users.insert().values(
            id=USER_ID,
            email="p09@example.test",
            name="P09 Test",
            status="active",
            created_at=NOW,
            updated_at=NOW,
        )
    )
    connection.execute(
        organizations.insert().values(
            id=ORG_ID,
            name="P09 Test Org",
            slug="p09-test-org",
            plan="free",
            created_at=NOW,
            updated_at=NOW,
        )
    )
    connection.execute(
        projects.insert(),
        [
            _project(PROJECT_ID, "p09-project"),
            _project(OTHER_PROJECT_ID, "p09-other-project"),
        ],
    )
    connection.execute(
        schema_versions.insert().values(
            id=SCHEMA_VERSION_ID,
            organization_id=ORG_ID,
            project_id=PROJECT_ID,
            name="Invoice schema",
            version_key="v1",
            schema_json_artifact_id=None,
            schema_hash="sha256:" + "c" * 64,
            created_by_user_id=USER_ID,
            created_at=NOW,
        )
    )
    connection.execute(
        documents.insert(),
        [
            _document(DOCUMENT_1_ID, PROJECT_ID, "invoice-1.pdf", "sha256:" + "1" * 64),
            _document(DOCUMENT_2_ID, PROJECT_ID, "invoice-2.pdf", "sha256:" + "2" * 64),
            _document(
                OUTSIDE_DOCUMENT_ID,
                OTHER_PROJECT_ID,
                "invoice-outside.pdf",
                "sha256:" + "3" * 64,
            ),
        ],
    )
    connection.execute(
        pages.insert(),
        [
            _page(PAGE_1_ID, PROJECT_ID, DOCUMENT_1_ID, 1),
            _page(PAGE_2_ID, PROJECT_ID, DOCUMENT_2_ID, 1),
            _page("page_p09_outside", OTHER_PROJECT_ID, OUTSIDE_DOCUMENT_ID, 1),
        ],
    )


def _cleanup(connection: Connection) -> None:
    connection.execute(
        ground_truth_records.delete().where(ground_truth_records.c.organization_id == ORG_ID)
    )
    connection.execute(
        ground_truth_sets.delete().where(ground_truth_sets.c.organization_id == ORG_ID)
    )
    connection.execute(
        dataset_version_documents.delete().where(
            dataset_version_documents.c.document_id.in_(
                (DOCUMENT_1_ID, DOCUMENT_2_ID, OUTSIDE_DOCUMENT_ID)
            )
        )
    )


def _membership_count(connection: Connection, dataset_version_id: str) -> int:
    return int(
        connection.execute(
            sa.select(sa.func.count())
            .select_from(dataset_version_documents)
            .where(dataset_version_documents.c.dataset_version_id == dataset_version_id)
        ).scalar_one()
    )
    connection.execute(
        dataset_versions.delete().where(dataset_versions.c.organization_id == ORG_ID)
    )
    connection.execute(datasets.delete().where(datasets.c.organization_id == ORG_ID))
    connection.execute(schema_versions.delete().where(schema_versions.c.organization_id == ORG_ID))
    connection.execute(pages.delete().where(pages.c.organization_id == ORG_ID))
    connection.execute(documents.delete().where(documents.c.organization_id == ORG_ID))
    connection.execute(projects.delete().where(projects.c.organization_id == ORG_ID))
    connection.execute(organizations.delete().where(organizations.c.id == ORG_ID))
    connection.execute(users.delete().where(users.c.id == USER_ID))


def _project(project_id: str, slug: str) -> dict[str, object]:
    return {
        "id": project_id,
        "organization_id": ORG_ID,
        "name": slug.replace("-", " ").title(),
        "slug": slug,
        "document_type": "invoice",
        "description": None,
        "environment": "development",
        "created_by_user_id": USER_ID,
        "retention_policy_json": {},
        "created_at": NOW,
        "updated_at": NOW,
        "archived_at": None,
    }


def _document(
    document_id: str,
    project_id: str,
    filename: str,
    checksum: str,
) -> dict[str, object]:
    return {
        "id": document_id,
        "organization_id": ORG_ID,
        "project_id": project_id,
        "filename": filename,
        "mime_type": "application/pdf",
        "storage_artifact_id": None,
        "checksum": checksum,
        "page_count": 1,
        "status": "ready",
        "metadata_json": {},
        "created_at": NOW,
        "updated_at": NOW,
    }


def _page(page_id: str, project_id: str, document_id: str, page_number: int) -> dict[str, object]:
    return {
        "id": page_id,
        "organization_id": ORG_ID,
        "project_id": project_id,
        "document_id": document_id,
        "page_number": page_number,
        "width": 1000,
        "height": 1000,
        "rotation": 0,
        "render_status": "ready",
        "image_artifact_id": None,
        "thumbnail_artifact_id": None,
        "text_layer_artifact_id": None,
        "created_at": NOW,
    }


def _count(connection: Connection, table: sa.Table) -> int:
    return int(
        connection.execute(
            sa.select(sa.func.count())
            .select_from(table)
            .where(table.c.organization_id == ORG_ID)
        ).scalar_one()
    )
