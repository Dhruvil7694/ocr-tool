"""Trace and artifact explorer read models for P07."""

from __future__ import annotations

import base64
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Protocol

from docscope_api.application.artifacts import (
    ArtifactAccessDenied,
    ArtifactCatalogService,
    ArtifactObjectNotFound,
    ArtifactStorageError,
    PresignedAccess,
)
from docscope_domain import ArtifactId, PipelineExecutionId, ProjectId, ProjectScope
from docscope_domain.value_objects import require_aware_datetime

DEFAULT_TRACE_LIST_LIMIT = 25
MAX_TRACE_LIST_LIMIT = 100
MAX_LINEAGE_DEPTH = 4


class TraceExplorerError(Exception):
    """Base error for P07 read-only trace exploration."""

    code = "TRACE_EXPLORER_ERROR"


class TraceExplorerValidationError(TraceExplorerError):
    code = "VALIDATION_FAILED"


class TraceExplorerNotFoundError(TraceExplorerError):
    code = "NOT_FOUND"


class TraceExplorerAccessDeniedError(TraceExplorerError):
    code = "ACCESS_DENIED"


class TraceExplorerStorageError(TraceExplorerError):
    code = "ARTIFACT_UNAVAILABLE"


JsonObject = Mapping[str, object]


@dataclass(frozen=True, slots=True)
class CursorPosition:
    created_at: datetime
    run_id: str

    def __post_init__(self) -> None:
        require_aware_datetime(self.created_at, "cursor.created_at")
        if not self.run_id.strip():
            raise TraceExplorerValidationError("cursor run id must not be empty")


@dataclass(frozen=True, slots=True)
class TraceListFilters:
    status: str | None = None
    document_id: str | None = None
    pipeline_version_id: str | None = None
    provider: str | None = None
    execution_id: str | None = None
    started_from: datetime | None = None
    started_to: datetime | None = None

    def __post_init__(self) -> None:
        if self.started_from is not None:
            require_aware_datetime(self.started_from, "started_from")
        if self.started_to is not None:
            require_aware_datetime(self.started_to, "started_to")
        if (
            self.started_from is not None
            and self.started_to is not None
            and self.started_to < self.started_from
        ):
            raise TraceExplorerValidationError("started_to cannot precede started_from")


@dataclass(frozen=True, slots=True)
class TraceListRequest:
    project_id: ProjectId
    filters: TraceListFilters
    limit: int = DEFAULT_TRACE_LIST_LIMIT
    cursor: CursorPosition | None = None

    def __post_init__(self) -> None:
        if self.limit < 1 or self.limit > MAX_TRACE_LIST_LIMIT:
            raise TraceExplorerValidationError(
                f"limit must be between 1 and {MAX_TRACE_LIST_LIMIT}"
            )


@dataclass(frozen=True, slots=True)
class PipelineVersionView:
    pipeline_version_id: str | None
    name: str | None
    version_key: str | None
    engine_name: str
    engine_version: str
    prompt_version_id: str | None
    schema_version_id: str | None
    plugin_version_id: str | None


@dataclass(frozen=True, slots=True)
class TraceSummary:
    run_id: str
    organization_id: str
    project_id: str
    document_id: str
    document_filename: str
    status: str
    engine_name: str
    engine_version: str
    pipeline_version_id: str | None
    external_run_id: str | None
    started_at: datetime | None
    completed_at: datetime | None
    duration_ms: int | None
    error_code: str | None
    error_message: str | None
    artifact_count: int
    field_count: int
    box_count: int
    table_count: int
    created_at: datetime


@dataclass(frozen=True, slots=True)
class TraceListPage:
    items: tuple[TraceSummary, ...]
    next_cursor: str | None
    has_more: bool


@dataclass(frozen=True, slots=True)
class ReplayStatusView:
    status: str
    missing_artifact_ids: tuple[str, ...]
    reason: str | None = None


@dataclass(frozen=True, slots=True)
class StageView:
    stage_id: str
    stage_type: str
    order: int
    status: str
    started_at: datetime
    finished_at: datetime
    duration_ms: int
    input_artifact_ids: tuple[str, ...]
    output_artifact_ids: tuple[str, ...]
    parent_stage_ids: tuple[str, ...]
    provider: str | None
    provider_version: str | None
    metadata: JsonObject
    errors: tuple[JsonObject, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ArtifactSummaryView:
    artifact_id: str
    kind: str
    content_type: str
    byte_size: int
    checksum: str
    logical_role: str | None
    artifact_version: int
    document_id: str | None
    page_id: str | None
    run_id: str | None
    producer_type: str
    producer_version: str
    created_at: datetime
    parent_count: int = 0
    child_count: int = 0
    retained: bool = True


@dataclass(frozen=True, slots=True)
class FieldView:
    field_id: str
    field_key: str
    field_label: str
    value_type: str
    value_text: str | None
    normalized_value: object | None
    confidence: float | None
    page_id: str | None
    bbox_id: str | None
    source: JsonObject | None


@dataclass(frozen=True, slots=True)
class BoxView:
    box_id: str
    page_id: str
    kind: str
    label: str | None
    text: str | None
    confidence: float | None
    x: float
    y: float
    width: float
    height: float
    source_ref: str | None


@dataclass(frozen=True, slots=True)
class TableView:
    table_id: str
    page_id: str
    label: str | None
    row_count: int
    column_count: int
    bbox: JsonObject | None
    cells_artifact_id: str | None
    confidence: float | None


@dataclass(frozen=True, slots=True)
class LineageNodeView:
    artifact_id: str
    kind: str
    logical_role: str | None
    content_type: str
    run_id: str | None
    created_at: datetime
    retained: bool = True


@dataclass(frozen=True, slots=True)
class LineageEdgeView:
    parent_artifact_id: str
    child_artifact_id: str
    relationship: str
    created_at: datetime
    producing_stage_id: str | None = None
    consuming_stage_id: str | None = None


@dataclass(frozen=True, slots=True)
class LineageGraphView:
    nodes: tuple[LineageNodeView, ...]
    edges: tuple[LineageEdgeView, ...]


@dataclass(frozen=True, slots=True)
class TraceDetailView:
    summary: TraceSummary
    pipeline: PipelineVersionView
    replay_status: ReplayStatusView
    stages: tuple[StageView, ...]
    artifacts: tuple[ArtifactSummaryView, ...]
    fields: tuple[FieldView, ...]
    boxes: tuple[BoxView, ...]
    tables: tuple[TableView, ...]
    lineage: LineageGraphView
    errors: tuple[JsonObject, ...]
    warnings: tuple[str, ...]
    metadata: JsonObject


@dataclass(frozen=True, slots=True)
class ArtifactDetailView:
    artifact: ArtifactSummaryView
    lineage: LineageGraphView
    access_available: bool


@dataclass(frozen=True, slots=True)
class ArtifactAccessView:
    artifact_id: str
    mode: str
    url: str
    expires_at: datetime


class TraceExplorerStore(Protocol):
    def project_scope(self, project_id: ProjectId) -> ProjectScope | None: ...

    def list_traces(
        self,
        scope: ProjectScope,
        request: TraceListRequest,
    ) -> tuple[TraceSummary, ...]: ...

    def trace_summary(
        self, scope: ProjectScope, run_id: PipelineExecutionId
    ) -> TraceSummary | None: ...

    def pipeline_for_run(
        self,
        scope: ProjectScope,
        run_id: PipelineExecutionId,
    ) -> PipelineVersionView | None: ...

    def artifacts_for_run(
        self,
        scope: ProjectScope,
        run_id: PipelineExecutionId,
    ) -> tuple[ArtifactSummaryView, ...]: ...

    def fields_for_run(
        self,
        scope: ProjectScope,
        run_id: PipelineExecutionId,
    ) -> tuple[FieldView, ...]: ...

    def boxes_for_run(
        self,
        scope: ProjectScope,
        run_id: PipelineExecutionId,
    ) -> tuple[BoxView, ...]: ...

    def tables_for_run(
        self,
        scope: ProjectScope,
        run_id: PipelineExecutionId,
    ) -> tuple[TableView, ...]: ...

    def artifact_detail(
        self,
        scope: ProjectScope,
        artifact_id: ArtifactId,
    ) -> ArtifactSummaryView | None: ...

    def lineage_for_artifacts(
        self,
        scope: ProjectScope,
        artifact_ids: Sequence[ArtifactId],
        *,
        max_depth: int,
    ) -> LineageGraphView: ...


class ArtifactAccessAuditRecorder(Protocol):
    def record_artifact_access(
        self,
        scope: ProjectScope,
        artifact_id: ArtifactId,
        *,
        action: str,
        outcome: str,
    ) -> None: ...


class NoopArtifactAccessAuditRecorder:
    def record_artifact_access(
        self,
        scope: ProjectScope,
        artifact_id: ArtifactId,
        *,
        action: str,
        outcome: str,
    ) -> None:
        return None


class TraceExplorerService:
    """Read-only trace and artifact explorer use cases."""

    def __init__(
        self,
        *,
        store: TraceExplorerStore,
        artifact_service: ArtifactCatalogService,
        audit_recorder: ArtifactAccessAuditRecorder | None = None,
    ) -> None:
        self._store = store
        self._artifact_service = artifact_service
        self._audit_recorder = audit_recorder or NoopArtifactAccessAuditRecorder()

    def list_traces(
        self,
        request: TraceListRequest,
    ) -> TraceListPage:
        scope = self._require_scope(request.project_id)
        rows = self._store.list_traces(
            scope,
            TraceListRequest(
                project_id=request.project_id,
                filters=request.filters,
                limit=request.limit + 1,
                cursor=request.cursor,
            ),
        )
        has_more = len(rows) > request.limit
        items = rows[: request.limit]
        next_cursor = encode_cursor(items[-1]) if has_more and items else None
        return TraceListPage(items=items, next_cursor=next_cursor, has_more=has_more)

    def trace_detail(self, project_id: ProjectId, run_id: PipelineExecutionId) -> TraceDetailView:
        scope = self._require_scope(project_id)
        summary = self._require_trace(scope, run_id)
        pipeline = self._store.pipeline_for_run(scope, run_id) or PipelineVersionView(
            pipeline_version_id=summary.pipeline_version_id,
            name=None,
            version_key=None,
            engine_name=summary.engine_name,
            engine_version=summary.engine_version,
            prompt_version_id=None,
            schema_version_id=None,
            plugin_version_id=None,
        )
        artifacts = self._store.artifacts_for_run(scope, run_id)
        fields = self._store.fields_for_run(scope, run_id)
        boxes = self._store.boxes_for_run(scope, run_id)
        tables = self._store.tables_for_run(scope, run_id)
        lineage = self._store.lineage_for_artifacts(
            scope,
            tuple(ArtifactId(item.artifact_id) for item in artifacts),
            max_depth=MAX_LINEAGE_DEPTH,
        )
        normalized = self._load_normalized_trace(scope, summary, artifacts)
        stages = normalized.stages
        lineage = _enrich_lineage_with_stages(lineage, stages)
        return TraceDetailView(
            summary=summary,
            pipeline=pipeline,
            replay_status=normalized.replay_status,
            stages=stages,
            artifacts=artifacts,
            fields=fields,
            boxes=boxes,
            tables=tables,
            lineage=lineage,
            errors=normalized.errors,
            warnings=normalized.warnings,
            metadata=normalized.metadata,
        )

    def stage_detail(
        self,
        project_id: ProjectId,
        run_id: PipelineExecutionId,
        stage_id: str,
    ) -> StageView:
        detail = self.trace_detail(project_id, run_id)
        for stage in detail.stages:
            if stage.stage_id == stage_id:
                return stage
        raise TraceExplorerNotFoundError(f"stage {stage_id} was not found")

    def artifact_detail(
        self,
        project_id: ProjectId,
        artifact_id: ArtifactId,
    ) -> ArtifactDetailView:
        scope = self._require_scope(project_id)
        artifact = self._store.artifact_detail(scope, artifact_id)
        if artifact is None:
            raise TraceExplorerNotFoundError(f"artifact {artifact_id.value} was not found")
        lineage = self._store.lineage_for_artifacts(
            scope,
            (artifact_id,),
            max_depth=MAX_LINEAGE_DEPTH,
        )
        return ArtifactDetailView(
            artifact=artifact,
            lineage=lineage,
            access_available=True,
        )

    def artifact_access(
        self,
        project_id: ProjectId,
        artifact_id: ArtifactId,
    ) -> ArtifactAccessView:
        scope = self._require_scope(project_id)
        try:
            access = self._artifact_service.presign_read(scope, artifact_id)
        except ArtifactAccessDenied as error:
            self._audit_recorder.record_artifact_access(
                scope,
                artifact_id,
                action="artifact.presign_read",
                outcome="denied",
            )
            raise TraceExplorerAccessDeniedError(str(error)) from error
        except ArtifactObjectNotFound as error:
            raise TraceExplorerNotFoundError(str(error)) from error
        except ArtifactStorageError as error:
            raise TraceExplorerStorageError(str(error)) from error
        self._audit_recorder.record_artifact_access(
            scope,
            artifact_id,
            action="artifact.presign_read",
            outcome="allowed",
        )
        return _access_view(artifact_id, access)

    def _require_scope(self, project_id: ProjectId) -> ProjectScope:
        scope = self._store.project_scope(project_id)
        if scope is None:
            raise TraceExplorerNotFoundError(f"project {project_id.value} was not found")
        return scope

    def _require_trace(
        self,
        scope: ProjectScope,
        run_id: PipelineExecutionId,
    ) -> TraceSummary:
        summary = self._store.trace_summary(scope, run_id)
        if summary is None:
            raise TraceExplorerNotFoundError(f"run {run_id.value} was not found")
        return summary

    def _load_normalized_trace(
        self,
        scope: ProjectScope,
        summary: TraceSummary,
        artifacts: Sequence[ArtifactSummaryView],
    ) -> _NormalizedTraceView:
        normalized_artifact = next(
            (item for item in artifacts if item.kind == "normalized_trace"),
            None,
        )
        if normalized_artifact is None:
            return _partial_trace_view(reason="normalized trace artifact is not cataloged")
        try:
            stored = self._artifact_service.open(scope, ArtifactId(normalized_artifact.artifact_id))
            payload = json.loads(stored.body.read().decode("utf-8"))
        except ArtifactObjectNotFound:
            return _partial_trace_view(
                missing_artifact_ids=(normalized_artifact.artifact_id,),
                reason="normalized trace artifact is missing from storage",
            )
        except ArtifactStorageError:
            return _partial_trace_view(
                missing_artifact_ids=(normalized_artifact.artifact_id,),
                reason="normalized trace artifact is temporarily unavailable",
            )
        except (UnicodeDecodeError, json.JSONDecodeError, AttributeError):
            return _partial_trace_view(
                missing_artifact_ids=(normalized_artifact.artifact_id,),
                reason="normalized trace artifact cannot be decoded",
            )
        if not isinstance(payload, Mapping):
            return _partial_trace_view(
                missing_artifact_ids=(normalized_artifact.artifact_id,),
                reason="normalized trace artifact has invalid shape",
            )
        return _normalized_trace_view(summary, payload)


@dataclass(frozen=True, slots=True)
class _NormalizedTraceView:
    replay_status: ReplayStatusView
    stages: tuple[StageView, ...]
    errors: tuple[JsonObject, ...]
    warnings: tuple[str, ...]
    metadata: JsonObject


def encode_cursor(summary: TraceSummary) -> str:
    payload = {"created_at": summary.created_at.isoformat(), "run_id": summary.run_id}
    return base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode()


def decode_cursor(cursor: str | None) -> CursorPosition | None:
    if cursor is None:
        return None
    try:
        decoded = base64.urlsafe_b64decode(cursor.encode()).decode()
        payload = json.loads(decoded)
        if not isinstance(payload, Mapping):
            raise ValueError
        created_at = datetime.fromisoformat(str(payload["created_at"]))
        run_id = str(payload["run_id"])
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        raise TraceExplorerValidationError("cursor is invalid") from error
    return CursorPosition(created_at=created_at, run_id=run_id)


def decimal_to_float(value: Decimal | float | int | None) -> float | None:
    return float(value) if value is not None else None


def duration_ms(started_at: datetime | None, completed_at: datetime | None) -> int | None:
    if started_at is None or completed_at is None:
        return None
    return int((completed_at - started_at).total_seconds() * 1000)


def _stage_duration_ms(started_at: datetime, finished_at: datetime) -> int:
    return int((finished_at - started_at).total_seconds() * 1000)


def _partial_trace_view(
    *,
    missing_artifact_ids: tuple[str, ...] = (),
    reason: str,
) -> _NormalizedTraceView:
    return _NormalizedTraceView(
        replay_status=ReplayStatusView(
            status="partial",
            missing_artifact_ids=missing_artifact_ids,
            reason=reason,
        ),
        stages=(),
        errors=(),
        warnings=(),
        metadata={},
    )


def _normalized_trace_view(
    summary: TraceSummary, payload: Mapping[str, object]
) -> _NormalizedTraceView:
    stages = tuple(_stage_view(item, payload) for item in _mapping_list(payload.get("stages")))
    return _NormalizedTraceView(
        replay_status=ReplayStatusView(status="complete", missing_artifact_ids=()),
        stages=tuple(sorted(stages, key=lambda item: (item.order, item.stage_id))),
        errors=tuple(_json_object(item) for item in _mapping_list(payload.get("errors"))),
        warnings=tuple(str(item) for item in _sequence(payload.get("warnings"))),
        metadata=_json_object(payload.get("metadata")),
    )


def _stage_view(item: Mapping[str, object], payload: Mapping[str, object]) -> StageView:
    started_at = datetime.fromisoformat(str(item["started_at"]))
    finished_at = datetime.fromisoformat(str(item["finished_at"]))
    stage_id = str(item["stage_id"])
    errors = tuple(
        error
        for error in (_json_object(candidate) for candidate in _mapping_list(payload.get("errors")))
        if error.get("stage_id") == stage_id
    )
    return StageView(
        stage_id=stage_id,
        stage_type=str(item["type"]),
        order=int(str(item["order"])),
        status=str(item["status"]),
        started_at=started_at,
        finished_at=finished_at,
        duration_ms=_stage_duration_ms(started_at, finished_at),
        input_artifact_ids=tuple(str(value) for value in _sequence(item.get("input_artifact_ids"))),
        output_artifact_ids=tuple(
            str(value) for value in _sequence(item.get("output_artifact_ids"))
        ),
        parent_stage_ids=tuple(str(value) for value in _sequence(item.get("parent_stage_ids"))),
        provider=str(item["provider"]) if item.get("provider") is not None else None,
        provider_version=str(item["provider_version"])
        if item.get("provider_version") is not None
        else None,
        metadata=_json_object(item.get("metadata")),
        errors=errors,
        warnings=(),
    )


def _enrich_lineage_with_stages(
    graph: LineageGraphView,
    stages: Sequence[StageView],
) -> LineageGraphView:
    producers: dict[str, str] = {}
    consumers: dict[str, str] = {}
    for stage in stages:
        for artifact_id in stage.output_artifact_ids:
            producers[artifact_id] = stage.stage_id
        for artifact_id in stage.input_artifact_ids:
            consumers[artifact_id] = stage.stage_id
    return LineageGraphView(
        nodes=graph.nodes,
        edges=tuple(
            LineageEdgeView(
                parent_artifact_id=edge.parent_artifact_id,
                child_artifact_id=edge.child_artifact_id,
                relationship=edge.relationship,
                created_at=edge.created_at,
                producing_stage_id=producers.get(edge.child_artifact_id),
                consuming_stage_id=consumers.get(edge.parent_artifact_id),
            )
            for edge in graph.edges
        ),
    )


def _access_view(artifact_id: ArtifactId, access: PresignedAccess) -> ArtifactAccessView:
    return ArtifactAccessView(
        artifact_id=artifact_id.value,
        mode=access.mode.value,
        url=access.url,
        expires_at=access.expires_at,
    )


def _mapping_list(value: object) -> tuple[Mapping[str, object], ...]:
    if not isinstance(value, Sequence) or isinstance(value, str | bytes):
        return ()
    return tuple(item for item in value if isinstance(item, Mapping))


def _sequence(value: object) -> tuple[object, ...]:
    if not isinstance(value, Sequence) or isinstance(value, str | bytes):
        return ()
    return tuple(value)


def _json_object(value: object) -> JsonObject:
    return value if isinstance(value, Mapping) else {}
