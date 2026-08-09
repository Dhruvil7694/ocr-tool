"""SQL persistence for P09 datasets and ground truth."""

from __future__ import annotations

import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.engine import Connection, RowMapping
from sqlalchemy.exc import IntegrityError

from docscope_api.application.datasets import (
    CoverageSummary,
    DatasetConflictError,
    DatasetCreateCommand,
    DatasetDocumentView,
    DatasetImmutableError,
    DatasetNotFoundError,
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
    GroundTruthStatus,
    coverage_summary,
    coverage_to_json,
    selection_hash,
)
from docscope_api.infrastructure.database.schema import (
    dataset_version_documents,
    dataset_versions,
    datasets,
    documents,
    ground_truth_records,
    ground_truth_sets,
    pages,
    projects,
    schema_versions,
)
from docscope_domain import OrganizationId, ProjectId, ProjectScope


class SqlDatasetStore:
    """Persists immutable dataset versions and locked ground-truth sets."""

    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def project_scope(self, project_id: ProjectId) -> ProjectScope | None:
        row = (
            self._connection.execute(
                sa.select(projects.c.organization_id, projects.c.id).where(
                    projects.c.id == project_id.value,
                    projects.c.archived_at.is_(None),
                )
            )
            .mappings()
            .first()
        )
        if row is None:
            return None
        return ProjectScope(
            organization_id=OrganizationId(str(row["organization_id"])),
            project_id=ProjectId(str(row["id"])),
        )

    def create_dataset(
        self, command: DatasetCreateCommand, scope: ProjectScope, *, now: datetime
    ) -> DatasetView:
        dataset_id = f"dataset_{uuid.uuid4().hex[:24]}"
        try:
            self._connection.execute(
                datasets.insert().values(
                    id=dataset_id,
                    organization_id=scope.organization_id.value,
                    project_id=scope.project_id.value,
                    name=command.name,
                    description=command.description,
                    purpose=command.purpose,
                    created_by_user_id=command.created_by_user_id.value,
                    created_at=now,
                    updated_at=now,
                )
            )
        except IntegrityError as error:
            raise DatasetConflictError("dataset name already exists in project") from error
        dataset = self.dataset(dataset_id)
        if dataset is None:
            raise DatasetNotFoundError("created dataset was not found")
        return dataset

    def list_datasets(self, project_id: ProjectId) -> tuple[DatasetView, ...]:
        rows = (
            self._connection.execute(
                sa.select(datasets)
                .where(datasets.c.project_id == project_id.value)
                .order_by(datasets.c.created_at.asc(), datasets.c.id.asc())
            )
            .mappings()
            .all()
        )
        return tuple(_dataset(row) for row in rows)

    def dataset(self, dataset_id: str) -> DatasetView | None:
        row = (
            self._connection.execute(sa.select(datasets).where(datasets.c.id == dataset_id))
            .mappings()
            .first()
        )
        return _dataset(row) if row is not None else None

    def create_dataset_version(
        self, command: DatasetVersionCreateCommand, dataset: DatasetView, *, now: datetime
    ) -> DatasetVersionView:
        document_ids = tuple(document_id.value for document_id in command.document_ids)
        document_rows = self._document_rows(
            project_id=ProjectId(dataset.project_id),
            document_ids=document_ids,
        )
        if len(document_rows) != len(document_ids):
            missing = sorted(set(document_ids) - {str(row["id"]) for row in document_rows})
            raise DatasetValidationError(
                f"documents do not exist in dataset project scope: {', '.join(missing)}"
            )
        stable_hash = selection_hash(command.document_ids, command.selection_rule)
        existing = self._dataset_version_by_key(command.dataset_id, command.version_key)
        if existing is not None:
            existing_documents = self.list_dataset_documents(existing.dataset_version_id)
            existing_document_ids = tuple(document.document_id for document in existing_documents)
            if existing.selection_hash == stable_hash and tuple(sorted(document_ids)) == tuple(
                sorted(existing_document_ids)
            ):
                return existing
            raise DatasetConflictError(
                "dataset version_key already exists with different membership"
            )

        dataset_version_id = f"dataset_version_{uuid.uuid4().hex[:24]}"
        self._connection.execute(
            dataset_versions.insert().values(
                id=dataset_version_id,
                organization_id=dataset.organization_id,
                project_id=dataset.project_id,
                dataset_id=command.dataset_id,
                version_key=command.version_key,
                selection_rule_json={
                    **dict(command.selection_rule),
                    "document_ids": sorted(document_ids),
                    "source": command.selection_rule.get("source", "explicit"),
                },
                document_count=len(document_ids),
                selection_hash=stable_hash,
                frozen_at=now,
                created_by_user_id=command.created_by_user_id.value,
                created_at=now,
            )
        )
        self._connection.execute(
            dataset_version_documents.insert(),
            [
                {
                    "dataset_version_id": dataset_version_id,
                    "document_id": document_id,
                    "created_at": now,
                }
                for document_id in sorted(document_ids)
            ],
        )
        created = self.dataset_version(dataset_version_id)
        if created is None:
            raise DatasetNotFoundError("created dataset version was not found")
        return created

    def list_dataset_versions(self, dataset_id: str) -> tuple[DatasetVersionView, ...]:
        rows = (
            self._connection.execute(
                sa.select(dataset_versions)
                .where(dataset_versions.c.dataset_id == dataset_id)
                .order_by(dataset_versions.c.frozen_at.asc(), dataset_versions.c.id.asc())
            )
            .mappings()
            .all()
        )
        return tuple(_dataset_version(row) for row in rows)

    def dataset_version(self, dataset_version_id: str) -> DatasetVersionView | None:
        row = (
            self._connection.execute(
                sa.select(dataset_versions).where(dataset_versions.c.id == dataset_version_id)
            )
            .mappings()
            .first()
        )
        return _dataset_version(row) if row is not None else None

    def list_dataset_documents(
        self, dataset_version_id: str
    ) -> tuple[DatasetDocumentView, ...]:
        rows = (
            self._connection.execute(
                sa.select(
                    documents,
                    dataset_version_documents.c.created_at.label("member_created_at"),
                )
                .select_from(
                    dataset_version_documents.join(
                        documents,
                        documents.c.id == dataset_version_documents.c.document_id,
                    )
                )
                .where(dataset_version_documents.c.dataset_version_id == dataset_version_id)
                .order_by(documents.c.id.asc())
            )
            .mappings()
            .all()
        )
        return tuple(_dataset_document(row) for row in rows)

    def create_ground_truth_set(
        self,
        command: GroundTruthSetCreateCommand,
        dataset_version: DatasetVersionView,
        *,
        now: datetime,
    ) -> GroundTruthSetView:
        self._require_schema_version(dataset_version, command.schema_version_id)
        existing = self._ground_truth_set_by_key(
            command.dataset_version_id,
            command.version_key,
        )
        if existing is not None:
            if existing.schema_version_id == command.schema_version_id:
                return existing
            raise DatasetConflictError(
                "ground-truth set version_key already exists with different schema_version_id"
            )

        ground_truth_set_id = f"ground_truth_set_{uuid.uuid4().hex[:24]}"
        coverage = coverage_to_json(
            CoverageSummary(
                dataset_version_id=dataset_version.dataset_version_id,
                ground_truth_set_id=ground_truth_set_id,
                total_documents=dataset_version.document_count,
                labeled_documents=0,
                missing_document_ids=tuple(
                    document.document_id
                    for document in self.list_dataset_documents(dataset_version.dataset_version_id)
                ),
                document_coverage_percent=0.0,
                field_record_count=0,
                value_type_counts={},
                source_counts={},
            )
        )
        self._connection.execute(
            ground_truth_sets.insert().values(
                id=ground_truth_set_id,
                organization_id=dataset_version.organization_id,
                project_id=dataset_version.project_id,
                dataset_version_id=command.dataset_version_id,
                version_key=command.version_key,
                schema_version_id=command.schema_version_id,
                status=GroundTruthStatus.DRAFT.value,
                coverage_json=coverage,
                created_by_user_id=command.created_by_user_id.value,
                locked_at=None,
                created_at=now,
            )
        )
        created = self.ground_truth_set(ground_truth_set_id, lock=False)
        if created is None:
            raise DatasetNotFoundError("created ground-truth set was not found")
        return created

    def list_ground_truth_sets(
        self, dataset_version_id: str
    ) -> tuple[GroundTruthSetView, ...]:
        rows = (
            self._connection.execute(
                sa.select(ground_truth_sets)
                .where(ground_truth_sets.c.dataset_version_id == dataset_version_id)
                .order_by(ground_truth_sets.c.created_at.asc(), ground_truth_sets.c.id.asc())
            )
            .mappings()
            .all()
        )
        return tuple(_ground_truth_set(row) for row in rows)

    def ground_truth_set(
        self, ground_truth_set_id: str, *, lock: bool
    ) -> GroundTruthSetView | None:
        query = sa.select(ground_truth_sets).where(ground_truth_sets.c.id == ground_truth_set_id)
        if lock:
            query = query.with_for_update()
        row = self._connection.execute(query).mappings().first()
        return _ground_truth_set(row) if row is not None else None

    def upsert_ground_truth_records(
        self, command: GroundTruthRecordUpsertCommand, *, now: datetime
    ) -> GroundTruthImportResult:
        ground_truth_set = self.ground_truth_set(command.ground_truth_set_id, lock=True)
        if ground_truth_set is None:
            raise DatasetNotFoundError(
                f"ground-truth set {command.ground_truth_set_id} was not found"
            )
        if ground_truth_set.status != GroundTruthStatus.DRAFT.value:
            raise DatasetImmutableError("locked ground-truth sets cannot be mutated")
        dataset_document_ids = self._dataset_document_ids(ground_truth_set.dataset_version_id)
        dataset_document_id_set = set(dataset_document_ids)
        for record in command.records:
            if record.document_id.value not in dataset_document_id_set:
                raise DatasetValidationError(
                    f"document {record.document_id.value} is not in the dataset version"
                )
            self._require_page_reference(ground_truth_set, record)
            self._upsert_record(ground_truth_set, record, command.created_by_user_id.value, now)
        records = self._records(command.ground_truth_set_id)
        coverage = coverage_summary(
            dataset_version_id=ground_truth_set.dataset_version_id,
            ground_truth_set_id=ground_truth_set.ground_truth_set_id,
            dataset_document_ids=dataset_document_ids,
            records=records,
        )
        self._connection.execute(
            ground_truth_sets.update()
            .where(ground_truth_sets.c.id == command.ground_truth_set_id)
            .values(coverage_json=coverage_to_json(coverage))
        )
        updated = self.ground_truth_set(command.ground_truth_set_id, lock=False)
        if updated is None:
            raise DatasetNotFoundError("ground-truth set disappeared during import")
        return GroundTruthImportResult(
            ground_truth_set=updated,
            records=records,
            coverage=coverage,
        )

    def lock_ground_truth_set(
        self, ground_truth_set_id: str, *, now: datetime
    ) -> GroundTruthSetView:
        ground_truth_set = self.ground_truth_set(ground_truth_set_id, lock=True)
        if ground_truth_set is None:
            raise DatasetNotFoundError(f"ground-truth set {ground_truth_set_id} was not found")
        if ground_truth_set.status == GroundTruthStatus.LOCKED.value:
            return ground_truth_set
        if ground_truth_set.status != GroundTruthStatus.DRAFT.value:
            raise DatasetValidationError("only draft ground-truth sets can be locked")
        dataset_document_ids = self._dataset_document_ids(ground_truth_set.dataset_version_id)
        records = self._records(ground_truth_set_id)
        coverage = coverage_summary(
            dataset_version_id=ground_truth_set.dataset_version_id,
            ground_truth_set_id=ground_truth_set.ground_truth_set_id,
            dataset_document_ids=dataset_document_ids,
            records=records,
        )
        self._connection.execute(
            ground_truth_sets.update()
            .where(ground_truth_sets.c.id == ground_truth_set_id)
            .values(
                status=GroundTruthStatus.LOCKED.value,
                locked_at=now,
                coverage_json=coverage_to_json(coverage),
            )
        )
        locked = self.ground_truth_set(ground_truth_set_id, lock=False)
        if locked is None:
            raise DatasetNotFoundError("ground-truth set disappeared during lock")
        return locked

    def _document_rows(
        self, *, project_id: ProjectId, document_ids: tuple[str, ...]
    ) -> tuple[RowMapping, ...]:
        rows = (
            self._connection.execute(
                sa.select(documents).where(
                    documents.c.project_id == project_id.value,
                    documents.c.id.in_(document_ids),
                    documents.c.status != "archived",
                )
            )
            .mappings()
            .all()
        )
        return tuple(rows)

    def _dataset_version_by_key(
        self, dataset_id: str, version_key: str
    ) -> DatasetVersionView | None:
        row = (
            self._connection.execute(
                sa.select(dataset_versions).where(
                    dataset_versions.c.dataset_id == dataset_id,
                    dataset_versions.c.version_key == version_key,
                )
            )
            .mappings()
            .first()
        )
        return _dataset_version(row) if row is not None else None

    def _ground_truth_set_by_key(
        self, dataset_version_id: str, version_key: str
    ) -> GroundTruthSetView | None:
        row = (
            self._connection.execute(
                sa.select(ground_truth_sets).where(
                    ground_truth_sets.c.dataset_version_id == dataset_version_id,
                    ground_truth_sets.c.version_key == version_key,
                )
            )
            .mappings()
            .first()
        )
        return _ground_truth_set(row) if row is not None else None

    def _require_schema_version(
        self, dataset_version: DatasetVersionView, schema_version_id: str
    ) -> None:
        row = (
            self._connection.execute(
                sa.select(schema_versions.c.id).where(
                    schema_versions.c.id == schema_version_id,
                    schema_versions.c.project_id == dataset_version.project_id,
                    schema_versions.c.organization_id == dataset_version.organization_id,
                )
            )
            .mappings()
            .first()
        )
        if row is None:
            raise DatasetValidationError("schema_version_id does not exist in dataset scope")

    def _dataset_document_ids(self, dataset_version_id: str) -> tuple[str, ...]:
        rows = (
            self._connection.execute(
                sa.select(dataset_version_documents.c.document_id)
                .where(dataset_version_documents.c.dataset_version_id == dataset_version_id)
                .order_by(dataset_version_documents.c.document_id.asc())
            )
            .mappings()
            .all()
        )
        return tuple(str(row["document_id"]) for row in rows)

    def _require_page_reference(
        self, ground_truth_set: GroundTruthSetView, record: GroundTruthRecordInput
    ) -> None:
        if record.page_id is None:
            return
        row = (
            self._connection.execute(
                sa.select(pages.c.id).where(
                    pages.c.id == record.page_id,
                    pages.c.project_id == ground_truth_set.project_id,
                    pages.c.document_id == record.document_id.value,
                )
            )
            .mappings()
            .first()
        )
        if row is None:
            raise DatasetValidationError("page_id does not belong to the labeled document")

    def _upsert_record(
        self,
        ground_truth_set: GroundTruthSetView,
        record: GroundTruthRecordInput,
        created_by_user_id: str,
        now: datetime,
    ) -> None:
        record_id = _record_id(
            ground_truth_set.ground_truth_set_id,
            record.document_id.value,
            record.field_key,
        )
        values = {
            "id": record_id,
            "organization_id": ground_truth_set.organization_id,
            "project_id": ground_truth_set.project_id,
            "ground_truth_set_id": ground_truth_set.ground_truth_set_id,
            "document_id": record.document_id.value,
            "page_id": record.page_id,
            "field_key": record.field_key,
            "expected_value": record.expected_value,
            "value_type": record.value_type,
            "bbox_json": dict(record.bbox) if record.bbox is not None else None,
            "source": record.source,
            "created_by_user_id": created_by_user_id,
            "created_at": now,
            "updated_at": now,
        }
        existing = (
            self._connection.execute(
                sa.select(ground_truth_records.c.id).where(ground_truth_records.c.id == record_id)
            )
            .mappings()
            .first()
        )
        if existing is None:
            self._connection.execute(ground_truth_records.insert().values(**values))
            return
        update_values = dict(values)
        update_values.pop("id")
        update_values.pop("created_at")
        self._connection.execute(
            ground_truth_records.update()
            .where(ground_truth_records.c.id == record_id)
            .values(**update_values)
        )

    def _records(self, ground_truth_set_id: str) -> tuple[GroundTruthRecordView, ...]:
        rows = (
            self._connection.execute(
                sa.select(ground_truth_records)
                .where(ground_truth_records.c.ground_truth_set_id == ground_truth_set_id)
                .order_by(
                    ground_truth_records.c.document_id.asc(),
                    ground_truth_records.c.field_key.asc(),
                )
            )
            .mappings()
            .all()
        )
        return tuple(_ground_truth_record(row) for row in rows)


def _dataset(row: RowMapping) -> DatasetView:
    return DatasetView(
        dataset_id=str(row["id"]),
        organization_id=str(row["organization_id"]),
        project_id=str(row["project_id"]),
        name=str(row["name"]),
        description=_optional_str(row["description"]),
        purpose=str(row["purpose"]),
        created_by_user_id=str(row["created_by_user_id"]),
        created_at=_datetime(row["created_at"]),
        updated_at=_datetime(row["updated_at"]),
    )


def _dataset_version(row: RowMapping) -> DatasetVersionView:
    return DatasetVersionView(
        dataset_version_id=str(row["id"]),
        organization_id=str(row["organization_id"]),
        project_id=str(row["project_id"]),
        dataset_id=str(row["dataset_id"]),
        version_key=str(row["version_key"]),
        selection_rule=dict(row["selection_rule_json"]),
        document_count=int(row["document_count"]),
        selection_hash=str(row["selection_hash"]),
        frozen_at=_datetime(row["frozen_at"]),
        created_by_user_id=str(row["created_by_user_id"]),
        created_at=_datetime(row["created_at"]),
    )


def _dataset_document(row: RowMapping) -> DatasetDocumentView:
    return DatasetDocumentView(
        document_id=str(row["id"]),
        filename=str(row["filename"]),
        checksum=str(row["checksum"]),
        page_count=int(row["page_count"]),
        status=str(row["status"]),
        created_at=_datetime(row["created_at"]),
        member_created_at=_datetime(row["member_created_at"]),
    )


def _ground_truth_set(row: RowMapping) -> GroundTruthSetView:
    return GroundTruthSetView(
        ground_truth_set_id=str(row["id"]),
        organization_id=str(row["organization_id"]),
        project_id=str(row["project_id"]),
        dataset_version_id=str(row["dataset_version_id"]),
        version_key=str(row["version_key"]),
        schema_version_id=str(row["schema_version_id"]),
        status=str(row["status"]),
        coverage=dict(row["coverage_json"]),
        created_by_user_id=str(row["created_by_user_id"]),
        locked_at=_optional_datetime(row["locked_at"]),
        created_at=_datetime(row["created_at"]),
    )


def _ground_truth_record(row: RowMapping) -> GroundTruthRecordView:
    bbox = row["bbox_json"]
    return GroundTruthRecordView(
        record_id=str(row["id"]),
        organization_id=str(row["organization_id"]),
        project_id=str(row["project_id"]),
        ground_truth_set_id=str(row["ground_truth_set_id"]),
        document_id=str(row["document_id"]),
        page_id=_optional_str(row["page_id"]),
        field_key=str(row["field_key"]),
        expected_value=row["expected_value"],
        value_type=str(row["value_type"]),
        bbox=dict(bbox) if bbox is not None else None,
        source=str(row["source"]),
        created_by_user_id=str(row["created_by_user_id"]),
        created_at=_datetime(row["created_at"]),
        updated_at=_datetime(row["updated_at"]),
    )


def _record_id(ground_truth_set_id: str, document_id: str, field_key: str) -> str:
    stable_key = f"{ground_truth_set_id}|{document_id}|{field_key}"
    return f"ground_truth_record_{uuid.uuid5(uuid.NAMESPACE_URL, stable_key).hex[:24]}"


def _optional_str(value: object) -> str | None:
    return None if value is None else str(value)


def _datetime(value: object) -> datetime:
    if not isinstance(value, datetime):
        raise DatasetNotFoundError("database returned an invalid timestamp")
    return value


def _optional_datetime(value: object) -> datetime | None:
    return None if value is None else _datetime(value)
