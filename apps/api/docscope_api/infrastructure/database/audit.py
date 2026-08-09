"""SQL audit log persistence for security-sensitive actions."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy.engine import Connection

from docscope_api.infrastructure.database.schema import audit_logs
from docscope_api.logging import current_correlation_id
from docscope_domain import ArtifactId, ProjectScope


class SqlAuditRecorder:
    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def record_artifact_access(
        self,
        scope: ProjectScope,
        artifact_id: ArtifactId,
        *,
        action: str,
        outcome: str,
    ) -> None:
        self._connection.execute(
            audit_logs.insert().values(
                id=f"audit_log_{uuid.uuid4().hex}",
                organization_id=scope.organization_id.value,
                project_id=scope.project_id.value,
                actor_user_id=None,
                api_key_id=None,
                action=action,
                resource_type="artifact",
                resource_id=artifact_id.value,
                metadata_json={
                    "outcome": outcome,
                    "correlation_id": current_correlation_id(),
                },
                created_at=datetime.now(tz=UTC),
            )
        )
