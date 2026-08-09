"""P09 dataset and ground-truth API."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, is_dataclass
from datetime import datetime
from typing import Annotated, Any, cast

from fastapi import APIRouter, Header, HTTPException, Response, status
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Field

from docscope_api.application.datasets import (
    DatasetConflictError,
    DatasetCreateCommand,
    DatasetDocumentView,
    DatasetError,
    DatasetImmutableError,
    DatasetNotFoundError,
    DatasetService,
    DatasetValidationError,
    DatasetVersionCreateCommand,
    DatasetVersionView,
    DatasetView,
    GroundTruthImportResult,
    GroundTruthRecordInput,
    GroundTruthRecordUpsertCommand,
    GroundTruthSetCreateCommand,
    GroundTruthSetView,
)
from docscope_api.config import Settings
from docscope_api.infrastructure.database.datasets import SqlDatasetStore
from docscope_api.infrastructure.database.engine import create_configured_engine
from docscope_domain import DocumentId, ProjectId, UserId


class ErrorEnvelope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    error: dict[str, str]


class DatasetCreatePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    purpose: str = Field(min_length=1)
    description: str | None = None
    created_by_user_id: str = Field(min_length=1)


class DatasetVersionCreatePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version_key: str = Field(min_length=1)
    document_ids: list[str] = Field(min_length=1)
    selection_rule: dict[str, object] = Field(default_factory=dict)
    created_by_user_id: str = Field(min_length=1)


class GroundTruthSetCreatePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version_key: str = Field(min_length=1)
    schema_version_id: str = Field(min_length=1)
    created_by_user_id: str = Field(min_length=1)


class GroundTruthRecordPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(min_length=1)
    field_key: str = Field(min_length=1)
    expected_value: Any
    value_type: str = Field(min_length=1)
    source: str = Field(min_length=1)
    page_id: str | None = None
    bbox: dict[str, object] | None = None


class GroundTruthRecordUpsertPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    records: list[GroundTruthRecordPayload] = Field(min_length=1)
    created_by_user_id: str = Field(min_length=1)


def build_dataset_router(
    settings: Settings,
    *,
    service_factory: Callable[[], DatasetService] | None = None,
) -> APIRouter:
    resolved_factory = service_factory or (lambda: _build_service(settings))
    router = APIRouter(prefix="/api/v1", tags=["datasets"])

    @router.get(
        "/projects/{project_id}/datasets",
        responses={404: {"model": ErrorEnvelope}, 422: {"model": ErrorEnvelope}},
    )
    def list_datasets(project_id: str) -> dict[str, object]:
        return _handle_items(lambda: resolved_factory().list_datasets(ProjectId(project_id)))

    @router.post(
        "/projects/{project_id}/datasets",
        status_code=status.HTTP_201_CREATED,
        responses={404: {"model": ErrorEnvelope}, 409: {"model": ErrorEnvelope}},
    )
    def create_dataset(
        project_id: str,
        payload: DatasetCreatePayload,
        response: Response,
    ) -> dict[str, object]:
        created = _read_or_raise(
            lambda: resolved_factory().create_dataset(
                DatasetCreateCommand(
                    project_id=ProjectId(project_id),
                    name=payload.name,
                    purpose=payload.purpose,
                    description=payload.description,
                    created_by_user_id=UserId(payload.created_by_user_id),
                )
            )
        )
        response.status_code = status.HTTP_201_CREATED
        return _to_response(created)

    @router.get(
        "/datasets/{dataset_id}/versions",
        responses={404: {"model": ErrorEnvelope}},
    )
    def list_dataset_versions(dataset_id: str) -> dict[str, object]:
        return _handle_items(lambda: resolved_factory().list_dataset_versions(dataset_id))

    @router.post(
        "/datasets/{dataset_id}/versions",
        status_code=status.HTTP_201_CREATED,
        responses={
            404: {"model": ErrorEnvelope},
            409: {"model": ErrorEnvelope},
            422: {"model": ErrorEnvelope},
        },
    )
    def create_dataset_version(
        dataset_id: str,
        payload: DatasetVersionCreatePayload,
        response: Response,
        idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
    ) -> dict[str, object]:
        _ = idempotency_key
        created = _read_or_raise(
            lambda: resolved_factory().create_dataset_version(
                DatasetVersionCreateCommand(
                    dataset_id=dataset_id,
                    version_key=payload.version_key,
                    document_ids=tuple(
                        DocumentId(document_id) for document_id in payload.document_ids
                    ),
                    selection_rule=payload.selection_rule,
                    created_by_user_id=UserId(payload.created_by_user_id),
                )
            )
        )
        response.status_code = status.HTTP_201_CREATED
        return _to_response(created)

    @router.get(
        "/dataset-versions/{dataset_version_id}",
        responses={404: {"model": ErrorEnvelope}},
    )
    def get_dataset_version(dataset_version_id: str) -> dict[str, object]:
        return _handle(lambda: resolved_factory().dataset_version(dataset_version_id))

    @router.get(
        "/dataset-versions/{dataset_version_id}/documents",
        responses={404: {"model": ErrorEnvelope}},
    )
    def list_dataset_documents(dataset_version_id: str) -> dict[str, object]:
        return _handle_items(lambda: resolved_factory().list_dataset_documents(dataset_version_id))

    @router.get(
        "/dataset-versions/{dataset_version_id}/ground-truth-sets",
        responses={404: {"model": ErrorEnvelope}},
    )
    def list_ground_truth_sets(dataset_version_id: str) -> dict[str, object]:
        return _handle_items(lambda: resolved_factory().list_ground_truth_sets(dataset_version_id))

    @router.post(
        "/dataset-versions/{dataset_version_id}/ground-truth-sets",
        status_code=status.HTTP_201_CREATED,
        responses={
            404: {"model": ErrorEnvelope},
            409: {"model": ErrorEnvelope},
            422: {"model": ErrorEnvelope},
        },
    )
    def create_ground_truth_set(
        dataset_version_id: str,
        payload: GroundTruthSetCreatePayload,
        response: Response,
    ) -> dict[str, object]:
        created = _read_or_raise(
            lambda: resolved_factory().create_ground_truth_set(
                GroundTruthSetCreateCommand(
                    dataset_version_id=dataset_version_id,
                    version_key=payload.version_key,
                    schema_version_id=payload.schema_version_id,
                    created_by_user_id=UserId(payload.created_by_user_id),
                )
            )
        )
        response.status_code = status.HTTP_201_CREATED
        return _to_response(created)

    @router.put(
        "/ground-truth-sets/{ground_truth_set_id}/records",
        responses={
            404: {"model": ErrorEnvelope},
            409: {"model": ErrorEnvelope},
            422: {"model": ErrorEnvelope},
        },
    )
    def upsert_ground_truth_records(
        ground_truth_set_id: str,
        payload: GroundTruthRecordUpsertPayload,
    ) -> dict[str, object]:
        return _handle(
            lambda: resolved_factory().upsert_ground_truth_records(
                GroundTruthRecordUpsertCommand(
                    ground_truth_set_id=ground_truth_set_id,
                    records=tuple(
                        GroundTruthRecordInput(
                            document_id=DocumentId(record.document_id),
                            field_key=record.field_key,
                            expected_value=record.expected_value,
                            value_type=record.value_type,
                            source=record.source,
                            page_id=record.page_id,
                            bbox=record.bbox,
                        )
                        for record in payload.records
                    ),
                    created_by_user_id=UserId(payload.created_by_user_id),
                )
            )
        )

    @router.post(
        "/ground-truth-sets/{ground_truth_set_id}/lock",
        responses={404: {"model": ErrorEnvelope}, 409: {"model": ErrorEnvelope}},
    )
    def lock_ground_truth_set(ground_truth_set_id: str) -> dict[str, object]:
        return _handle(lambda: resolved_factory().lock_ground_truth_set(ground_truth_set_id))

    return router


def _handle(read: Callable[[], object]) -> dict[str, object]:
    return _to_response(_read_or_raise(read))


def _handle_items(read: Callable[[], object]) -> dict[str, object]:
    return {"items": jsonable_encoder(_read_or_raise(read))}


def _read_or_raise(read: Callable[[], object]) -> object:
    try:
        return read()
    except DatasetValidationError as error:
        raise _http_error(status.HTTP_422_UNPROCESSABLE_ENTITY, error.code, str(error)) from error
    except DatasetNotFoundError as error:
        raise _http_error(status.HTTP_404_NOT_FOUND, error.code, str(error)) from error
    except (DatasetConflictError, DatasetImmutableError) as error:
        raise _http_error(status.HTTP_409_CONFLICT, error.code, str(error)) from error
    except ValueError as error:
        raise _http_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "VALIDATION_FAILED",
            str(error),
        ) from error
    except DatasetError as error:
        raise _http_error(status.HTTP_500_INTERNAL_SERVER_ERROR, error.code, str(error)) from error


def _to_response(value: object) -> dict[str, object]:
    data: object = asdict(cast(Any, value)) if is_dataclass(value) else value
    encoded = jsonable_encoder(data)
    if not isinstance(encoded, dict):
        return {"value": encoded}
    return encoded


def _http_error(status_code: int, code: str, message: str) -> HTTPException:
    return HTTPException(
        status_code=status_code,
        detail={"error": {"code": code, "message": message}},
    )


def _build_service(settings: Settings) -> DatasetService:
    engine = create_configured_engine(settings)
    connection = engine.connect()
    transaction = connection.begin()
    service = DatasetService(store=SqlDatasetStore(connection))
    return _TransactionalDatasetService(
        service=service,
        transaction=transaction,
        connection_close=connection.close,
        dispose_engine=engine.dispose,
    )


class _TransactionalDatasetService(DatasetService):
    def __init__(
        self,
        *,
        service: DatasetService,
        transaction: Any,
        connection_close: Callable[[], None],
        dispose_engine: Callable[[], None],
    ) -> None:
        self._service = service
        self._transaction = transaction
        self._connection_close = connection_close
        self._dispose_engine = dispose_engine

    def create_dataset(
        self,
        command: DatasetCreateCommand,
        *,
        now: datetime | None = None,
    ) -> DatasetView:
        return self._commit_after(lambda: self._service.create_dataset(command, now=now))

    def list_datasets(self, project_id: ProjectId) -> tuple[DatasetView, ...]:
        return self._close_after(lambda: self._service.list_datasets(project_id))

    def create_dataset_version(
        self,
        command: DatasetVersionCreateCommand,
        *,
        now: datetime | None = None,
    ) -> DatasetVersionView:
        return self._commit_after(lambda: self._service.create_dataset_version(command, now=now))

    def list_dataset_versions(self, dataset_id: str) -> tuple[DatasetVersionView, ...]:
        return self._close_after(lambda: self._service.list_dataset_versions(dataset_id))

    def dataset_version(self, dataset_version_id: str) -> DatasetVersionView:
        return self._close_after(lambda: self._service.dataset_version(dataset_version_id))

    def list_dataset_documents(self, dataset_version_id: str) -> tuple[DatasetDocumentView, ...]:
        return self._close_after(lambda: self._service.list_dataset_documents(dataset_version_id))

    def create_ground_truth_set(
        self,
        command: GroundTruthSetCreateCommand,
        *,
        now: datetime | None = None,
    ) -> GroundTruthSetView:
        return self._commit_after(lambda: self._service.create_ground_truth_set(command, now=now))

    def list_ground_truth_sets(self, dataset_version_id: str) -> tuple[GroundTruthSetView, ...]:
        return self._close_after(lambda: self._service.list_ground_truth_sets(dataset_version_id))

    def upsert_ground_truth_records(
        self,
        command: GroundTruthRecordUpsertCommand,
        *,
        now: datetime | None = None,
    ) -> GroundTruthImportResult:
        return self._commit_after(
            lambda: self._service.upsert_ground_truth_records(command, now=now)
        )

    def lock_ground_truth_set(
        self,
        ground_truth_set_id: str,
        *,
        now: datetime | None = None,
    ) -> GroundTruthSetView:
        return self._commit_after(
            lambda: self._service.lock_ground_truth_set(ground_truth_set_id, now=now)
        )

    def _commit_after[ResultT](self, read: Callable[[], ResultT]) -> ResultT:
        try:
            result = read()
            self._transaction.commit()
            return result
        except Exception:
            self._transaction.rollback()
            raise
        finally:
            self._connection_close()
            self._dispose_engine()

    def _close_after[ResultT](self, read: Callable[[], ResultT]) -> ResultT:
        try:
            return read()
        finally:
            self._transaction.rollback()
            self._connection_close()
            self._dispose_engine()
