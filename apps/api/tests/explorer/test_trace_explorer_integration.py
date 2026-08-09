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
    ArtifactObjectNotFound,
    CatalogedArtifact,
    ObjectMetadata,
    PresignedAccess,
    SignedAccessMode,
    StorageLocator,
    StoredObject,
)
from docscope_api.application.explorer import (
    TraceExplorerNotFoundError,
    TraceExplorerService,
    TraceListFilters,
    TraceListRequest,
    decode_cursor,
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
)
from docscope_api.config import get_settings
from docscope_api.infrastructure.database.artifact_catalog import SqlArtifactCatalog
from docscope_api.infrastructure.database.explorer import SqlTraceExplorerStore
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

NOW = datetime(2026, 8, 8, 15, tzinfo=UTC)
SCOPE = ProjectScope(OrganizationId("org_p07_test"), ProjectId("project_p07_test"))
OTHER_PROJECT_ID = ProjectId("project_p07_other")
DOCUMENT_ID = DocumentId("document_p07_test")
PAGE_ID = PageId("page_p07_test_1")
INPUT_ARTIFACT_ID = ArtifactId("artifact_p07_input")


class MemoryStorage:
    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, ObjectMetadata]] = {}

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
        if locator.value not in self.objects:
            raise ArtifactObjectNotFound(f"object {locator.value} was not found")
        data, metadata = self.objects[locator.value]
        return StoredObject(metadata=metadata, body=BytesIO(data))

    def head(self, locator: StorageLocator) -> ObjectMetadata:
        if locator.value not in self.objects:
            raise ArtifactObjectNotFound(f"object {locator.value} was not found")
        return self.objects[locator.value][1]

    def exists(self, locator: StorageLocator) -> bool:
        return locator.value in self.objects

    def delete(self, locator: StorageLocator) -> None:
        self.objects.pop(locator.value, None)

    def presign(
        self,
        locator: StorageLocator,
        *,
        mode: SignedAccessMode,
        expires_in: timedelta,
        content_type: str | None = None,
    ) -> PresignedAccess:
        return PresignedAccess(
            url=f"https://storage.example.test/{locator.value}",
            mode=mode,
            expires_at=NOW + expires_in,
        )


class MemoryAuditRecorder:
    def __init__(self) -> None:
        self.records: list[tuple[str, str, str]] = []

    def record_artifact_access(
        self,
        scope: ProjectScope,
        artifact_id: ArtifactId,
        *,
        action: str,
        outcome: str,
    ) -> None:
        self.records.append((scope.project_id.value, artifact_id.value, f"{action}:{outcome}"))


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
    reason="local Postgres is not available for P07 explorer integration tests",
)


def _seed(connection: Connection) -> None:
    _cleanup(connection)
    connection.execute(
        users.insert().values(
            id="user_p07_test",
            email="p07@example.test",
            name="P07 Test",
            status="active",
            created_at=NOW,
            updated_at=NOW,
        )
    )
    connection.execute(
        organizations.insert().values(
            id=SCOPE.organization_id.value,
            name="P07 Test Org",
            slug="p07-test-org",
            plan="free",
            created_at=NOW,
            updated_at=NOW,
        )
    )
    for project_id, slug in (
        (SCOPE.project_id.value, "p07-project"),
        (OTHER_PROJECT_ID.value, "p07-other-project"),
    ):
        connection.execute(
            projects.insert().values(
                id=project_id,
                organization_id=SCOPE.organization_id.value,
                name=f"{project_id} Project",
                slug=slug,
                document_type=DocumentType.CUSTOM.value,
                description=None,
                environment=ProjectEnvironment.DEVELOPMENT.value,
                created_by_user_id=UserId("user_p07_test").value,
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
            storage_locator=StorageLocator("s3://docscope-local/artifacts/input-p07"),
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
            artifact_lineage.c.parent_artifact_id.in_(
                sa.select(artifacts.c.id).where(artifacts.c.organization_id == organization_id)
            )
            | artifact_lineage.c.child_artifact_id.in_(
                sa.select(artifacts.c.id).where(artifacts.c.organization_id == organization_id)
            )
        )
    )
    connection.execute(artifacts.delete().where(artifacts.c.organization_id == organization_id))
    connection.execute(pages.delete().where(pages.c.organization_id == organization_id))
    connection.execute(documents.delete().where(documents.c.organization_id == organization_id))
    connection.execute(projects.delete().where(projects.c.organization_id == organization_id))
    connection.execute(organizations.delete().where(organizations.c.id == organization_id))
    connection.execute(users.delete().where(users.c.id == "user_p07_test"))


def _artifact_service(
    connection: Connection,
    storage: MemoryStorage,
) -> ArtifactCatalogService:
    return ArtifactCatalogService(
        storage=storage,
        key_policy=DeterministicArtifactKeyPolicy(bucket="docscope-local"),
        catalog=SqlArtifactCatalog(connection),
        authorizer=AllowAllArtifactAccess(),
        signed_url_ttl=timedelta(minutes=5),
        max_content_length=1024 * 1024,
    )


def _ingest(
    connection: Connection,
    storage: MemoryStorage,
    *,
    suffix: str,
    received_at: datetime,
) -> None:
    trace = _trace(suffix=suffix)
    TraceIngestionService(
        store=SqlTraceIngestionStore(connection),
        artifact_service=_artifact_service(connection, storage),
    ).ingest(
        TraceIngestionCommand(
            trace=trace,
            raw_payload={"trace_id": trace.trace_id.value, "suffix": suffix},
            idempotency_key=f"idem_p07_{suffix}",
            received_at=received_at,
        )
    )


def _trace(*, suffix: str) -> CanonicalTrace:
    return CanonicalTrace(
        schema_version=1,
        trace_id=TraceId(f"trace_p07_{suffix}"),
        execution_id=PipelineExecutionId(f"run_p07_{suffix}"),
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
        finished_at=NOW + timedelta(seconds=5),
        stages=(
            CanonicalTraceStage(
                stage_id=PipelineStageId(f"stage_ocr_{suffix}"),
                stage_type=CanonicalStageType.OCR,
                order=1,
                status=CanonicalStageStatus.SUCCEEDED,
                started_at=NOW,
                finished_at=NOW + timedelta(seconds=2),
                input_artifact_ids=(INPUT_ARTIFACT_ID,),
                output_artifact_ids=(),
                parent_stage_ids=(),
                provider="external",
                provider_version="1.0",
                metadata={"provider_family": "test"},
            ),
        ),
        artifacts=(CanonicalArtifactRef(INPUT_ARTIFACT_ID, role="source_document"),),
        fields=(
            CanonicalField(
                field_id=f"field_p07_invoice_number_{suffix}",
                field_key="invoice_number",
                field_label="Invoice Number",
                value_type=CanonicalFieldValueType.STRING,
                value_text="INV-001",
                page_id=PAGE_ID,
                bbox_id=f"box_p07_invoice_number_{suffix}",
            ),
        ),
        boxes=(
            CanonicalBox(
                box_id=f"box_p07_invoice_number_{suffix}",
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
                table_id=f"table_p07_items_{suffix}",
                page_id=PAGE_ID,
                row_count=1,
                column_count=2,
                cells=({"row": 1, "column": 1, "text": "Widget"},),
            ),
        ),
        errors=(),
        warnings=("low confidence on optional field",),
        metadata={"source": "integration"},
    )


def test_explorer_reads_ingested_trace_with_lineage_access_and_pagination() -> None:
    engine = create_engine(get_settings().database_url)
    storage = MemoryStorage()
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                _seed(connection)
                _ingest(connection, storage, suffix="a", received_at=NOW)
                _ingest(connection, storage, suffix="b", received_at=NOW + timedelta(seconds=1))
                audit_recorder = MemoryAuditRecorder()
                service = TraceExplorerService(
                    store=SqlTraceExplorerStore(connection),
                    artifact_service=_artifact_service(connection, storage),
                    audit_recorder=audit_recorder,
                )

                page = service.list_traces(
                    TraceListRequest(
                        project_id=SCOPE.project_id,
                        filters=TraceListFilters(provider="external"),
                        limit=1,
                    )
                )
                assert page.has_more is True
                assert page.items[0].run_id == "run_p07_b"
                assert page.next_cursor is not None
                second_page = service.list_traces(
                    TraceListRequest(
                        project_id=SCOPE.project_id,
                        filters=TraceListFilters(provider="external"),
                        limit=1,
                        cursor=decode_cursor(page.next_cursor),
                    )
                )
                assert second_page.items[0].run_id == "run_p07_a"

                detail = service.trace_detail(
                    SCOPE.project_id,
                    PipelineExecutionId("run_p07_a"),
                )
                assert detail.replay_status.status == "complete"
                assert detail.stages[0].stage_id == "stage_ocr_a"
                assert detail.fields[0].bbox_id == "box_p07_invoice_number_a"
                assert detail.boxes[0].page_id == PAGE_ID.value
                assert detail.tables[0].cells_artifact_id is not None
                assert len(detail.lineage.nodes) >= 3
                assert len(detail.lineage.edges) >= 3

                normalized_artifact = next(
                    artifact
                    for artifact in detail.artifacts
                    if artifact.kind == ArtifactKind.NORMALIZED_TRACE.value
                )
                artifact_detail = service.artifact_detail(
                    SCOPE.project_id,
                    ArtifactId(normalized_artifact.artifact_id),
                )
                assert artifact_detail.artifact.artifact_id == normalized_artifact.artifact_id
                assert artifact_detail.artifact.retained is True
                access = service.artifact_access(
                    SCOPE.project_id,
                    ArtifactId(normalized_artifact.artifact_id),
                )
                assert access.mode == "read"
                assert "storage.example.test" in access.url
                assert audit_recorder.records[-1] == (
                    SCOPE.project_id.value,
                    normalized_artifact.artifact_id,
                    "artifact.presign_read:allowed",
                )

                with pytest.raises(TraceExplorerNotFoundError):
                    service.artifact_detail(
                        OTHER_PROJECT_ID,
                        ArtifactId(normalized_artifact.artifact_id),
                    )
                with pytest.raises(TraceExplorerNotFoundError):
                    service.artifact_access(
                        OTHER_PROJECT_ID,
                        ArtifactId(normalized_artifact.artifact_id),
                    )

                storage.objects.pop(
                    _deterministic_locator(
                        "normalized_trace",
                        normalized_artifact.artifact_id,
                    )
                )
                partial = service.trace_detail(SCOPE.project_id, PipelineExecutionId("run_p07_a"))
                assert partial.replay_status.status == "partial"
            finally:
                transaction.rollback()
    except SQLAlchemyError as error:
        pytest.skip(f"local Postgres schema unavailable for P07 explorer integration: {error}")
    finally:
        engine.dispose()


def _deterministic_locator(kind: str, artifact_id: str) -> str:
    return (
        "s3://docscope-local/artifacts/organizations/"
        f"{SCOPE.organization_id.value}/projects/{SCOPE.project_id.value}/"
        f"artifacts/{kind}/{artifact_id}/v1"
    )
