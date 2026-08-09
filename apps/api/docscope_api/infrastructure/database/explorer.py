"""SQL read models for the P07 trace and artifact explorer."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy.engine import Connection

from docscope_api.application.explorer import (
    ArtifactSummaryView,
    BoxView,
    FieldView,
    LineageEdgeView,
    LineageGraphView,
    LineageNodeView,
    PipelineVersionView,
    TableView,
    TraceListRequest,
    TraceSummary,
    decimal_to_float,
    duration_ms,
)
from docscope_api.infrastructure.database.schema import (
    artifact_lineage,
    artifacts,
    bounding_boxes,
    documents,
    extracted_fields,
    ocr_runs,
    pipeline_versions,
    projects,
    tables,
)
from docscope_domain import ArtifactId, OrganizationId, PipelineExecutionId, ProjectId, ProjectScope


class SqlTraceExplorerStore:
    """Purpose-built read adapter for trace/artifact explorer queries."""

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

    def list_traces(
        self,
        scope: ProjectScope,
        request: TraceListRequest,
    ) -> tuple[TraceSummary, ...]:
        statement = _summary_statement().where(
            ocr_runs.c.organization_id == scope.organization_id.value,
            ocr_runs.c.project_id == scope.project_id.value,
        )
        filters = request.filters
        if filters.status is not None:
            statement = statement.where(ocr_runs.c.status == filters.status)
        if filters.document_id is not None:
            statement = statement.where(ocr_runs.c.document_id == filters.document_id)
        if filters.pipeline_version_id is not None:
            statement = statement.where(
                ocr_runs.c.pipeline_version_id == filters.pipeline_version_id
            )
        if filters.provider is not None:
            statement = statement.where(
                sa.func.lower(ocr_runs.c.engine_name) == filters.provider.lower()
            )
        if filters.execution_id is not None:
            statement = statement.where(ocr_runs.c.id == filters.execution_id)
        if filters.started_from is not None:
            statement = statement.where(ocr_runs.c.started_at >= filters.started_from)
        if filters.started_to is not None:
            statement = statement.where(ocr_runs.c.started_at <= filters.started_to)
        if request.cursor is not None:
            statement = statement.where(
                sa.or_(
                    ocr_runs.c.created_at < request.cursor.created_at,
                    sa.and_(
                        ocr_runs.c.created_at == request.cursor.created_at,
                        ocr_runs.c.id < request.cursor.run_id,
                    ),
                )
            )
        rows = (
            self._connection.execute(
                statement.order_by(ocr_runs.c.created_at.desc(), ocr_runs.c.id.desc()).limit(
                    request.limit
                )
            )
            .mappings()
            .all()
        )
        return tuple(_summary_from_row(dict(row)) for row in rows)

    def trace_summary(
        self, scope: ProjectScope, run_id: PipelineExecutionId
    ) -> TraceSummary | None:
        row = (
            self._connection.execute(
                _summary_statement().where(
                    ocr_runs.c.id == run_id.value,
                    ocr_runs.c.organization_id == scope.organization_id.value,
                    ocr_runs.c.project_id == scope.project_id.value,
                )
            )
            .mappings()
            .first()
        )
        return _summary_from_row(dict(row)) if row is not None else None

    def pipeline_for_run(
        self,
        scope: ProjectScope,
        run_id: PipelineExecutionId,
    ) -> PipelineVersionView | None:
        row = (
            self._connection.execute(
                sa.select(
                    ocr_runs.c.pipeline_version_id,
                    ocr_runs.c.engine_name.label("run_engine_name"),
                    ocr_runs.c.engine_version.label("run_engine_version"),
                    ocr_runs.c.adapter_plugin_version_id,
                    pipeline_versions.c.name,
                    pipeline_versions.c.version_key,
                    pipeline_versions.c.engine_name,
                    pipeline_versions.c.engine_version,
                    pipeline_versions.c.prompt_version_id,
                    pipeline_versions.c.schema_version_id,
                    pipeline_versions.c.adapter_plugin_version_id.label(
                        "pipeline_plugin_version_id"
                    ),
                )
                .select_from(
                    ocr_runs.outerjoin(
                        pipeline_versions,
                        pipeline_versions.c.id == ocr_runs.c.pipeline_version_id,
                    )
                )
                .where(
                    ocr_runs.c.id == run_id.value,
                    ocr_runs.c.organization_id == scope.organization_id.value,
                    ocr_runs.c.project_id == scope.project_id.value,
                )
            )
            .mappings()
            .first()
        )
        if row is None:
            return None
        return PipelineVersionView(
            pipeline_version_id=_optional_str(row["pipeline_version_id"]),
            name=_optional_str(row["name"]),
            version_key=_optional_str(row["version_key"]),
            engine_name=str(row["engine_name"] or row["run_engine_name"]),
            engine_version=str(row["engine_version"] or row["run_engine_version"]),
            prompt_version_id=_optional_str(row["prompt_version_id"]),
            schema_version_id=_optional_str(row["schema_version_id"]),
            plugin_version_id=_optional_str(
                row["pipeline_plugin_version_id"] or row["adapter_plugin_version_id"]
            ),
        )

    def artifacts_for_run(
        self,
        scope: ProjectScope,
        run_id: PipelineExecutionId,
    ) -> tuple[ArtifactSummaryView, ...]:
        run_row = self._run_artifact_ids(scope, run_id)
        if run_row is None:
            return ()
        output_ids = [
            artifact_id
            for artifact_id in (
                run_row["raw_output_artifact_id"],
                run_row["normalized_output_artifact_id"],
            )
            if artifact_id is not None
        ]
        statement = _artifact_statement().where(
            artifacts.c.organization_id == scope.organization_id.value,
            artifacts.c.project_id == scope.project_id.value,
            sa.or_(artifacts.c.ocr_run_id == run_id.value, artifacts.c.id.in_(output_ids)),
        )
        rows = (
            self._connection.execute(statement.order_by(artifacts.c.created_at, artifacts.c.id))
            .mappings()
            .all()
        )
        return tuple(_artifact_from_row(dict(row)) for row in rows)

    def fields_for_run(
        self,
        scope: ProjectScope,
        run_id: PipelineExecutionId,
    ) -> tuple[FieldView, ...]:
        rows = (
            self._connection.execute(
                sa.select(extracted_fields)
                .where(
                    extracted_fields.c.organization_id == scope.organization_id.value,
                    extracted_fields.c.project_id == scope.project_id.value,
                    extracted_fields.c.ocr_run_id == run_id.value,
                )
                .order_by(extracted_fields.c.page_id, extracted_fields.c.field_key)
            )
            .mappings()
            .all()
        )
        return tuple(_field_from_row(dict(row)) for row in rows)

    def boxes_for_run(
        self,
        scope: ProjectScope,
        run_id: PipelineExecutionId,
    ) -> tuple[BoxView, ...]:
        rows = (
            self._connection.execute(
                sa.select(bounding_boxes)
                .where(
                    bounding_boxes.c.organization_id == scope.organization_id.value,
                    bounding_boxes.c.project_id == scope.project_id.value,
                    bounding_boxes.c.ocr_run_id == run_id.value,
                )
                .order_by(bounding_boxes.c.page_id, bounding_boxes.c.id)
            )
            .mappings()
            .all()
        )
        return tuple(_box_from_row(dict(row)) for row in rows)

    def tables_for_run(
        self,
        scope: ProjectScope,
        run_id: PipelineExecutionId,
    ) -> tuple[TableView, ...]:
        rows = (
            self._connection.execute(
                sa.select(tables)
                .where(
                    tables.c.organization_id == scope.organization_id.value,
                    tables.c.project_id == scope.project_id.value,
                    tables.c.ocr_run_id == run_id.value,
                )
                .order_by(tables.c.page_id, tables.c.id)
            )
            .mappings()
            .all()
        )
        return tuple(_table_from_row(dict(row)) for row in rows)

    def artifact_detail(
        self,
        scope: ProjectScope,
        artifact_id: ArtifactId,
    ) -> ArtifactSummaryView | None:
        row = (
            self._connection.execute(
                _artifact_statement().where(
                    artifacts.c.id == artifact_id.value,
                    artifacts.c.organization_id == scope.organization_id.value,
                    artifacts.c.project_id == scope.project_id.value,
                )
            )
            .mappings()
            .first()
        )
        return _artifact_from_row(dict(row)) if row is not None else None

    def lineage_for_artifacts(
        self,
        scope: ProjectScope,
        artifact_ids: Sequence[ArtifactId],
        *,
        max_depth: int,
    ) -> LineageGraphView:
        start_ids = {artifact_id.value for artifact_id in artifact_ids}
        if not start_ids:
            return LineageGraphView(nodes=(), edges=())
        seen_ids = set(start_ids)
        edge_keys: set[tuple[str, str, str]] = set()
        frontier = set(start_ids)
        for _ in range(max_depth):
            rows = self._lineage_rows(scope, frontier)
            next_frontier: set[str] = set()
            for row in rows:
                parent_id = str(row["parent_artifact_id"])
                child_id = str(row["child_artifact_id"])
                edge_keys.add((parent_id, child_id, str(row["relationship"])))
                for artifact_id in (parent_id, child_id):
                    if artifact_id not in seen_ids:
                        seen_ids.add(artifact_id)
                        next_frontier.add(artifact_id)
            if not next_frontier:
                break
            frontier = next_frontier
        nodes = self._lineage_nodes(scope, seen_ids)
        edges = self._lineage_edges(scope, edge_keys)
        return LineageGraphView(nodes=nodes, edges=edges)

    def _run_artifact_ids(
        self,
        scope: ProjectScope,
        run_id: PipelineExecutionId,
    ) -> Mapping[str, Any] | None:
        row = (
            self._connection.execute(
                sa.select(
                    ocr_runs.c.raw_output_artifact_id,
                    ocr_runs.c.normalized_output_artifact_id,
                ).where(
                    ocr_runs.c.id == run_id.value,
                    ocr_runs.c.organization_id == scope.organization_id.value,
                    ocr_runs.c.project_id == scope.project_id.value,
                )
            )
            .mappings()
            .first()
        )
        return dict(row) if row is not None else None

    def _lineage_rows(
        self,
        scope: ProjectScope,
        frontier: set[str],
    ) -> list[Mapping[str, Any]]:
        parent_artifacts = artifacts.alias("parent_artifacts")
        child_artifacts = artifacts.alias("child_artifacts")
        statement = (
            sa.select(artifact_lineage)
            .select_from(
                artifact_lineage.join(
                    parent_artifacts,
                    parent_artifacts.c.id == artifact_lineage.c.parent_artifact_id,
                ).join(
                    child_artifacts,
                    child_artifacts.c.id == artifact_lineage.c.child_artifact_id,
                )
            )
            .where(
                parent_artifacts.c.organization_id == scope.organization_id.value,
                parent_artifacts.c.project_id == scope.project_id.value,
                child_artifacts.c.organization_id == scope.organization_id.value,
                child_artifacts.c.project_id == scope.project_id.value,
                sa.or_(
                    artifact_lineage.c.parent_artifact_id.in_(frontier),
                    artifact_lineage.c.child_artifact_id.in_(frontier),
                ),
            )
        )
        return [dict(row) for row in self._connection.execute(statement).mappings()]

    def _lineage_nodes(
        self,
        scope: ProjectScope,
        artifact_ids: set[str],
    ) -> tuple[LineageNodeView, ...]:
        rows = (
            self._connection.execute(
                sa.select(
                    artifacts.c.id,
                    artifacts.c.kind,
                    artifacts.c.logical_role,
                    artifacts.c.content_type,
                    artifacts.c.ocr_run_id,
                    artifacts.c.created_at,
                )
                .where(
                    artifacts.c.organization_id == scope.organization_id.value,
                    artifacts.c.project_id == scope.project_id.value,
                    artifacts.c.id.in_(artifact_ids),
                )
                .order_by(artifacts.c.created_at, artifacts.c.id)
            )
            .mappings()
            .all()
        )
        return tuple(
            LineageNodeView(
                artifact_id=str(row["id"]),
                kind=str(row["kind"]),
                logical_role=_optional_str(row["logical_role"]),
                content_type=str(row["content_type"]),
                run_id=_optional_str(row["ocr_run_id"]),
                created_at=row["created_at"],
            )
            for row in rows
        )

    def _lineage_edges(
        self,
        scope: ProjectScope,
        edge_keys: set[tuple[str, str, str]],
    ) -> tuple[LineageEdgeView, ...]:
        if not edge_keys:
            return ()
        rows = self._lineage_rows(
            scope,
            {artifact_id for key in edge_keys for artifact_id in (key[0], key[1])},
        )
        filtered = [
            row
            for row in rows
            if (
                str(row["parent_artifact_id"]),
                str(row["child_artifact_id"]),
                str(row["relationship"]),
            )
            in edge_keys
        ]
        return tuple(
            LineageEdgeView(
                parent_artifact_id=str(row["parent_artifact_id"]),
                child_artifact_id=str(row["child_artifact_id"]),
                relationship=str(row["relationship"]),
                created_at=row["created_at"],
            )
            for row in sorted(
                filtered,
                key=lambda item: (
                    str(item["parent_artifact_id"]),
                    str(item["child_artifact_id"]),
                    str(item["relationship"]),
                ),
            )
        )


def _summary_statement() -> sa.Select[tuple[Any, ...]]:
    artifact_count = (
        sa.select(sa.func.count())
        .select_from(artifacts)
        .where(artifacts.c.ocr_run_id == ocr_runs.c.id)
        .scalar_subquery()
    )
    field_count = (
        sa.select(sa.func.count())
        .select_from(extracted_fields)
        .where(extracted_fields.c.ocr_run_id == ocr_runs.c.id)
        .scalar_subquery()
    )
    box_count = (
        sa.select(sa.func.count())
        .select_from(bounding_boxes)
        .where(bounding_boxes.c.ocr_run_id == ocr_runs.c.id)
        .scalar_subquery()
    )
    table_count = (
        sa.select(sa.func.count())
        .select_from(tables)
        .where(tables.c.ocr_run_id == ocr_runs.c.id)
        .scalar_subquery()
    )
    return (
        sa.select(
            ocr_runs.c.id.label("run_id"),
            ocr_runs.c.organization_id,
            ocr_runs.c.project_id,
            ocr_runs.c.document_id,
            documents.c.filename.label("document_filename"),
            ocr_runs.c.status,
            ocr_runs.c.engine_name,
            ocr_runs.c.engine_version,
            ocr_runs.c.pipeline_version_id,
            ocr_runs.c.external_run_id,
            ocr_runs.c.started_at,
            ocr_runs.c.completed_at,
            ocr_runs.c.error_code,
            ocr_runs.c.error_message,
            ocr_runs.c.created_at,
            artifact_count.label("artifact_count"),
            field_count.label("field_count"),
            box_count.label("box_count"),
            table_count.label("table_count"),
        )
        .select_from(ocr_runs.join(documents, documents.c.id == ocr_runs.c.document_id))
        .where(documents.c.project_id == ocr_runs.c.project_id)
    )


def _artifact_statement() -> sa.Select[tuple[Any, ...]]:
    parent_count = (
        sa.select(sa.func.count())
        .select_from(artifact_lineage)
        .where(artifact_lineage.c.child_artifact_id == artifacts.c.id)
        .scalar_subquery()
    )
    child_count = (
        sa.select(sa.func.count())
        .select_from(artifact_lineage)
        .where(artifact_lineage.c.parent_artifact_id == artifacts.c.id)
        .scalar_subquery()
    )
    return sa.select(
        artifacts.c.id,
        artifacts.c.kind,
        artifacts.c.content_type,
        artifacts.c.byte_size,
        artifacts.c.checksum,
        artifacts.c.logical_role,
        artifacts.c.artifact_version,
        artifacts.c.document_id,
        artifacts.c.page_id,
        artifacts.c.ocr_run_id,
        artifacts.c.producer_type,
        artifacts.c.producer_version,
        artifacts.c.retention_expires_at,
        artifacts.c.created_at,
        parent_count.label("parent_count"),
        child_count.label("child_count"),
    )


def _summary_from_row(row: Mapping[str, Any]) -> TraceSummary:
    started_at = row["started_at"]
    completed_at = row["completed_at"]
    return TraceSummary(
        run_id=str(row["run_id"]),
        organization_id=str(row["organization_id"]),
        project_id=str(row["project_id"]),
        document_id=str(row["document_id"]),
        document_filename=str(row["document_filename"]),
        status=str(row["status"]),
        engine_name=str(row["engine_name"]),
        engine_version=str(row["engine_version"]),
        pipeline_version_id=_optional_str(row["pipeline_version_id"]),
        external_run_id=_optional_str(row["external_run_id"]),
        started_at=started_at,
        completed_at=completed_at,
        duration_ms=duration_ms(started_at, completed_at),
        error_code=_optional_str(row["error_code"]),
        error_message=_optional_str(row["error_message"]),
        artifact_count=int(row["artifact_count"]),
        field_count=int(row["field_count"]),
        box_count=int(row["box_count"]),
        table_count=int(row["table_count"]),
        created_at=row["created_at"],
    )


def _artifact_from_row(row: Mapping[str, Any]) -> ArtifactSummaryView:
    expires_at = row["retention_expires_at"]
    return ArtifactSummaryView(
        artifact_id=str(row["id"]),
        kind=str(row["kind"]),
        content_type=str(row["content_type"]),
        byte_size=int(row["byte_size"]),
        checksum=str(row["checksum"]),
        logical_role=_optional_str(row["logical_role"]),
        artifact_version=int(row["artifact_version"]),
        document_id=_optional_str(row["document_id"]),
        page_id=_optional_str(row["page_id"]),
        run_id=_optional_str(row["ocr_run_id"]),
        producer_type=str(row["producer_type"]),
        producer_version=str(row["producer_version"]),
        created_at=row["created_at"],
        parent_count=int(row["parent_count"]),
        child_count=int(row["child_count"]),
        retained=expires_at is None or expires_at > datetime.now(tz=expires_at.tzinfo),
    )


def _field_from_row(row: Mapping[str, Any]) -> FieldView:
    return FieldView(
        field_id=str(row["id"]),
        field_key=str(row["field_key"]),
        field_label=str(row["field_label"]),
        value_type=str(row["value_type"]),
        value_text=_optional_str(row["value_text"]),
        normalized_value=row["normalized_value"],
        confidence=decimal_to_float(row["confidence"]),
        page_id=_optional_str(row["page_id"]),
        bbox_id=_optional_str(row["bbox_id"]),
        source=_json_object(row["source_json"]),
    )


def _box_from_row(row: Mapping[str, Any]) -> BoxView:
    return BoxView(
        box_id=str(row["id"]),
        page_id=str(row["page_id"]),
        kind=str(row["kind"]),
        label=_optional_str(row["label"]),
        text=_optional_str(row["text"]),
        confidence=decimal_to_float(row["confidence"]),
        x=float(row["x"]),
        y=float(row["y"]),
        width=float(row["width"]),
        height=float(row["height"]),
        source_ref=_optional_str(row["source_ref"]),
    )


def _table_from_row(row: Mapping[str, Any]) -> TableView:
    return TableView(
        table_id=str(row["id"]),
        page_id=str(row["page_id"]),
        label=_optional_str(row["label"]),
        row_count=int(row["row_count"]),
        column_count=int(row["column_count"]),
        bbox=_json_object(row["bbox_json"]),
        cells_artifact_id=_optional_str(row["cells_artifact_id"]),
        confidence=decimal_to_float(row["confidence"]),
    )


def _optional_str(value: object) -> str | None:
    return str(value) if value is not None else None


def _json_object(value: object) -> Mapping[str, object] | None:
    return value if isinstance(value, Mapping) else None
