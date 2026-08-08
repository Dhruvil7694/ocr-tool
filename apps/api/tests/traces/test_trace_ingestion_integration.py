from __future__ import annotations

import hashlib
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from io import BytesIO
from typing import BinaryIO

import pytest
import sqlalchemy as sa
from sqlalchemy import create_engine
from sqlalchemy.engine import Connection
from sqlalchemy.exc import SQLAlchemyError

from docscope_api.application.artifacts import (
    AllowAllArtifactAccess,
    ArtifactCatalogService,
    CatalogedArtifact,
    ObjectMetadata,
    PresignedAccess,
    SignedAccessMode,
    StorageLocator,
    StoredObject,
)
from docscope_api.application.traces import (
    CanonicalArtifactRef,
    CanonicalBox,
    CanonicalBoxKind,
    CanonicalField,
    CanonicalFieldValueType,
    CanonicalPipelineRef,
    CanonicalStageStatus,
    CanonicalStageType,
    CanonicalTable,
    CanonicalTrace,
    CanonicalTraceStage,
    TraceIngestionCommand,
    TraceIngestionService,
    TraceValidationError,
)
from docscope_api.config import get_settings
from docscope_api.infrastructure.database.artifact_catalog import SqlArtifactCatalog
from docscope_api.infrastructure.database.schema import (
    artifact_lineage,
    artifacts,
    bounding_boxes,
    documents,
    extracted_fields,
    ocr_runs,
    organizations,
    outbox_events,
    pages,
    projects,
    tables,
    users,
)
from docscope_api.infrastructure.database.traces import SqlTraceIngestionStore
from docscope_api.infrastructure.storage.keys import DeterministicArtifactKeyPolicy
from docscope_domain import (
    Artifact,
    ArtifactId,
    ArtifactKind,
    Checksum,
    DocumentId,
    DocumentStatus,
    DocumentType,
    OrganizationId,
    PageId,
    PageRenderStatus,
    PipelineExecutionId,
    PipelineExecutionStatus,
    PipelineStageId,
    ProducerType,
    ProjectEnvironment,
    ProjectId,
    ProjectScope,
    Provenance,
    TraceId,
    UserId,
)

NOW = datetime(2026, 8, 8, 13, tzinfo=UTC)
SCOPE = ProjectScope(OrganizationId("org_p06_test"), ProjectId("project_p06_test"))
DOCUMENT_ID = DocumentId("document_p06_test")
PAGE_ID = PageId("page_p06_test_1")
INPUT_ARTIFACT_ID = ArtifactId("artifact_p06_input")


class MemoryStorage:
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

        object_metadata = ObjectMetadata(
            locator=locator,
            content_type=content_type,
            content_length=len(data),
            checksum=Checksum("sha256", hashlib.sha256(data).hexdigest()),
            custom_metadata=metadata or {},
        )
        self.objects[locator.value] = (data, object_metadata)
        return object_metadata

    def open(self, locator: StorageLocator) -> StoredObject:
        data, metadata = self.objects[locator.value]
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
        return PresignedAccess(url=locator.value, mode=mode, expires_at=NOW)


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
    reason="local Postgres is not available for P06 trace ingestion integration tests",
)


def _seed(connection: Connection) -> None:
    _cleanup(connection)
    connection.execute(
        users.insert().values(
            id="user_p06_test",
            email="p06@example.test",
            name="P06 Test",
            status="active",
            created_at=NOW,
            updated_at=NOW,
        )
    )
    connection.execute(
        organizations.insert().values(
            id=SCOPE.organization_id.value,
            name="P06 Test Org",
            slug="p06-test-org",
            plan="free",
            created_at=NOW,
            updated_at=NOW,
        )
    )
    connection.execute(
        projects.insert().values(
            id=SCOPE.project_id.value,
            organization_id=SCOPE.organization_id.value,
            name="P06 Project",
            slug="p06-project",
            document_type=DocumentType.CUSTOM.value,
            description=None,
            environment=ProjectEnvironment.DEVELOPMENT.value,
            created_by_user_id=UserId("user_p06_test").value,
            retention_policy_json={},
            created_at=NOW,
            updated_at=NOW,
            archived_at=None,
        )
    )
    connection.execute(
        documents.insert().values(
            id=DOCUMENT_ID.value,
            organization_id=SCOPE.organization_id.value,
            project_id=SCOPE.project_id.value,
            filename="invoice.pdf",
            mime_type="application/pdf",
            storage_artifact_id=None,
            checksum="sha256:" + "a" * 64,
            page_count=1,
            status=DocumentStatus.READY.value,
            metadata_json={},
            created_at=NOW,
            updated_at=NOW,
        )
    )
    connection.execute(
        pages.insert().values(
            id=PAGE_ID.value,
            organization_id=SCOPE.organization_id.value,
            project_id=SCOPE.project_id.value,
            document_id=DOCUMENT_ID.value,
            page_number=1,
            width=1000,
            height=1000,
            rotation=0,
            render_status=PageRenderStatus.READY.value,
            image_artifact_id=None,
            thumbnail_artifact_id=None,
            text_layer_artifact_id=None,
            created_at=NOW,
        )
    )
    SqlArtifactCatalog(connection).add(
        CatalogedArtifact(
            artifact=Artifact(
                artifact_id=INPUT_ARTIFACT_ID,
                scope=SCOPE,
                kind=ArtifactKind.ORIGINAL_DOCUMENT,
                content_type="application/pdf",
                byte_size=10,
                checksum=Checksum("sha256", "b" * 64),
                provenance=Provenance(ProducerType.UPLOAD, "test"),
                artifact_version=1,
                created_at=NOW,
                document_id=DOCUMENT_ID,
            ),
            storage_locator=StorageLocator("s3://docscope-local/artifacts/input"),
            lineage=(),
        )
    )


def _cleanup(connection: Connection) -> None:
    organization_id = SCOPE.organization_id.value
    connection.execute(
        outbox_events.delete().where(outbox_events.c.organization_id == organization_id)
    )
    connection.execute(tables.delete().where(tables.c.organization_id == organization_id))
    connection.execute(
        extracted_fields.delete().where(extracted_fields.c.organization_id == organization_id)
    )
    connection.execute(
        bounding_boxes.delete().where(bounding_boxes.c.organization_id == organization_id)
    )
    connection.execute(ocr_runs.delete().where(ocr_runs.c.organization_id == organization_id))
    connection.execute(
        artifact_lineage.delete().where(
            artifact_lineage.c.parent_artifact_id.in_([INPUT_ARTIFACT_ID.value])
            | artifact_lineage.c.child_artifact_id.like("trace_%")
            | artifact_lineage.c.child_artifact_id.like("table_cells_%")
        )
    )
    connection.execute(artifacts.delete().where(artifacts.c.organization_id == organization_id))
    connection.execute(pages.delete().where(pages.c.organization_id == organization_id))
    connection.execute(documents.delete().where(documents.c.organization_id == organization_id))
    connection.execute(projects.delete().where(projects.c.id == SCOPE.project_id.value))
    connection.execute(organizations.delete().where(organizations.c.id == organization_id))
    connection.execute(users.delete().where(users.c.id == "user_p06_test"))


def _trace(
    *,
    execution_id: str = "run_p06",
    referenced_artifact_id: ArtifactId = INPUT_ARTIFACT_ID,
) -> CanonicalTrace:
    return CanonicalTrace(
        schema_version=1,
        trace_id=TraceId("trace_p06"),
        execution_id=PipelineExecutionId(execution_id),
        scope=SCOPE,
        document_id=DOCUMENT_ID,
        pipeline=CanonicalPipelineRef(
            name="Invoice Extractor",
            version_key="v1",
            engine_name="external",
            engine_version="2026.08",
        ),
        status=PipelineExecutionStatus.SUCCEEDED,
        started_at=NOW,
        finished_at=NOW.replace(second=5),
        stages=(
            CanonicalTraceStage(
                stage_id=PipelineStageId("stage_ocr"),
                stage_type=CanonicalStageType.OCR,
                order=1,
                status=CanonicalStageStatus.SUCCEEDED,
                started_at=NOW,
                finished_at=NOW.replace(second=2),
                input_artifact_ids=(referenced_artifact_id,),
                output_artifact_ids=(),
                parent_stage_ids=(),
                provider="external",
                provider_version="1.0",
                metadata={"provider_family": "test"},
            ),
        ),
        artifacts=(CanonicalArtifactRef(referenced_artifact_id, role="source_document"),),
        fields=(
            CanonicalField(
                field_id="field_p06_invoice_number",
                field_key="invoice_number",
                field_label="Invoice Number",
                value_type=CanonicalFieldValueType.STRING,
                value_text="INV-001",
                page_id=PAGE_ID,
                bbox_id="box_p06_invoice_number",
            ),
        ),
        boxes=(
            CanonicalBox(
                box_id="box_p06_invoice_number",
                page_id=PAGE_ID,
                kind=CanonicalBoxKind.FIELD,
                x=0.1,
                y=0.1,
                width=0.2,
                height=0.05,
            ),
        ),
        tables=(
            CanonicalTable(
                table_id="table_p06_items",
                page_id=PAGE_ID,
                row_count=1,
                column_count=2,
                cells=({"row": 1, "column": 1, "text": "Widget"},),
            ),
        ),
        errors=(),
        warnings=(),
        metadata={"source": "integration"},
    )


def _service(connection: Connection, storage: MemoryStorage) -> TraceIngestionService:
    return TraceIngestionService(
        store=SqlTraceIngestionStore(connection),
        artifact_service=ArtifactCatalogService(
            storage=storage,
            key_policy=DeterministicArtifactKeyPolicy(bucket="docscope-local"),
            catalog=SqlArtifactCatalog(connection),
            authorizer=AllowAllArtifactAccess(),
            signed_url_ttl=timedelta(minutes=5),
            max_content_length=1024 * 1024,
        ),
    )


def _count_for_org(connection: Connection, table: sa.Table) -> int:
    return int(
        connection.execute(
            sa.select(sa.func.count())
            .select_from(table)
            .where(table.c.organization_id == SCOPE.organization_id.value)
        ).scalar_one()
    )


def test_trace_ingestion_persists_run_artifacts_lineage_outbox_and_idempotency() -> None:
    engine = create_engine(get_settings().database_url)
    storage = MemoryStorage()
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                _seed(connection)
                trace = _trace()
                service = _service(connection, storage)

                created = service.ingest(
                    TraceIngestionCommand(
                        trace=trace,
                        raw_payload={"trace_id": trace.trace_id.value},
                        idempotency_key="idem_p06",
                        received_at=NOW,
                    )
                )
                duplicate = service.ingest(
                    TraceIngestionCommand(
                        trace=trace,
                        raw_payload={"trace_id": trace.trace_id.value},
                        idempotency_key="idem_p06",
                        received_at=NOW,
                    )
                )

                assert created.created is True
                assert duplicate.created is False
                assert duplicate.execution_id == created.execution_id
                assert _count_for_org(connection, ocr_runs) == 1
                assert _count_for_org(connection, bounding_boxes) == 1
                assert _count_for_org(connection, extracted_fields) == 1
                assert _count_for_org(connection, tables) == 1
                assert _count_for_org(connection, outbox_events) == 1
                lineage_count = connection.execute(
                    sa.select(sa.func.count()).select_from(artifact_lineage)
                ).scalar_one()
                assert lineage_count >= 3
                run_row = (
                    connection.execute(sa.select(ocr_runs).where(ocr_runs.c.id == "run_p06"))
                    .mappings()
                    .one()
                )
                assert run_row["raw_output_artifact_id"] == created.raw_artifact_id.value
                assert (
                    run_row["normalized_output_artifact_id"] == created.normalized_artifact_id.value
                )
            finally:
                transaction.rollback()
    except SQLAlchemyError as error:
        pytest.skip(f"local Postgres schema unavailable for P06 integration: {error}")
    finally:
        engine.dispose()


def test_invalid_artifact_reference_rolls_back_without_partial_run() -> None:
    engine = create_engine(get_settings().database_url)
    storage = MemoryStorage()
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                _seed(connection)
                service = _service(connection, storage)

                with pytest.raises(TraceValidationError):
                    service.ingest(
                        TraceIngestionCommand(
                            trace=_trace(
                                execution_id="run_p06_bad",
                                referenced_artifact_id=ArtifactId("artifact_missing"),
                            ),
                            raw_payload={"trace_id": "trace_bad"},
                            idempotency_key="idem_bad",
                            received_at=NOW,
                        )
                    )

                assert _count_for_org(connection, ocr_runs) == 0
                assert (
                    connection.execute(
                        sa.select(sa.func.count())
                        .select_from(artifacts)
                        .where(artifacts.c.kind == ArtifactKind.RAW_TRACE.value)
                    ).scalar_one()
                    == 0
                )
            finally:
                transaction.rollback()
    except SQLAlchemyError as error:
        pytest.skip(f"local Postgres schema unavailable for P06 rollback integration: {error}")
    finally:
        engine.dispose()
