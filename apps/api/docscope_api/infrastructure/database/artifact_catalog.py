"""Narrow artifact catalog persistence for P04."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import sqlalchemy as sa
from sqlalchemy.engine import Connection

from docscope_api.application.artifacts import (
    ArtifactObjectNotFound,
    CatalogedArtifact,
    StorageLocator,
)
from docscope_api.infrastructure.database.mappers import (
    artifact_from_row,
    artifact_lineage_from_row,
    artifact_lineage_to_row,
    artifact_to_row,
)
from docscope_api.infrastructure.database.schema import artifact_lineage, artifacts
from docscope_domain import ArtifactId, ArtifactLineage, ProjectScope


class SqlArtifactCatalog:
    """Persists artifact catalog rows and lineage edges without owning object bytes."""

    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def add(self, record: CatalogedArtifact) -> None:
        self._connection.execute(
            artifacts.insert().values(
                artifact_to_row(record.artifact, storage_uri=record.storage_locator.value)
            )
        )
        if record.lineage:
            self._connection.execute(
                artifact_lineage.insert(),
                [artifact_lineage_to_row(edge) for edge in record.lineage],
            )

    def get(self, scope: ProjectScope, artifact_id: ArtifactId) -> CatalogedArtifact | None:
        row = (
            self._connection.execute(
                sa.select(artifacts).where(
                    artifacts.c.id == artifact_id.value,
                    artifacts.c.organization_id == scope.organization_id.value,
                    artifacts.c.project_id == scope.project_id.value,
                )
            )
            .mappings()
            .first()
        )
        if row is None:
            return None
        return CatalogedArtifact(
            artifact=artifact_from_row(dict(row)),
            storage_locator=StorageLocator(str(row["storage_uri"])),
            lineage=self.parents(artifact_id) + self.children(artifact_id),
        )

    def require(self, scope: ProjectScope, artifact_id: ArtifactId) -> CatalogedArtifact:
        record = self.get(scope, artifact_id)
        if record is None:
            raise ArtifactObjectNotFound(f"artifact {artifact_id.value} was not found")
        return record

    def parents(self, artifact_id: ArtifactId) -> tuple[ArtifactLineage, ...]:
        rows = self._lineage_rows({"child_artifact_id": artifact_id.value})
        return tuple(artifact_lineage_from_row(row) for row in rows)

    def children(self, artifact_id: ArtifactId) -> tuple[ArtifactLineage, ...]:
        rows = self._lineage_rows({"parent_artifact_id": artifact_id.value})
        return tuple(artifact_lineage_from_row(row) for row in rows)

    def _lineage_rows(self, filters: Mapping[str, str]) -> list[Mapping[str, Any]]:
        statement = sa.select(artifact_lineage)
        for column_name, value in filters.items():
            statement = statement.where(artifact_lineage.c[column_name] == value)
        return [dict(row) for row in self._connection.execute(statement).mappings()]
