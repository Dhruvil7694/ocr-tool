"""SQL-backed P05 job repository with deterministic retry semantics."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy.engine import Connection, RowMapping
from sqlalchemy.exc import IntegrityError

from docscope_api.application.jobs import (
    InvalidJobOperation,
    JobCreateCommand,
    JobNotFound,
    JobRecord,
)
from docscope_api.infrastructure.database.schema import jobs
from docscope_domain import (
    CorrelationId,
    Job,
    JobId,
    JobStatus,
    JobType,
    OrganizationId,
    ProjectId,
    ProjectScope,
    ResourceType,
    require_aware_datetime,
)
from docscope_domain.value_objects import require_non_empty


class SqlJobStore:
    """Persists and claims jobs using PostgreSQL row locks and P03 schema fields."""

    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def create(self, command: JobCreateCommand) -> JobRecord:
        existing = self._get_by_idempotency(command.scope, command.idempotency_key)
        if existing is not None:
            return existing

        row: dict[str, Any] = {
            "id": command.job_id.value,
            "organization_id": command.scope.organization_id.value,
            "project_id": command.scope.project_id.value,
            "job_type": command.job_type.value,
            "resource_type": command.resource_type.value,
            "resource_id": command.resource_id,
            "status": JobStatus.QUEUED.value,
            "attempt": 0,
            "max_attempts": command.max_attempts,
            "idempotency_key": command.idempotency_key,
            "progress_json": {},
            "correlation_id": command.correlation_id.value,
            "error_code": None,
            "error_message": None,
            "created_at": command.created_at,
            "started_at": None,
            "completed_at": None,
        }
        try:
            self._connection.execute(jobs.insert().values(**row))
        except IntegrityError:
            existing = self._get_by_idempotency(command.scope, command.idempotency_key)
            if existing is not None:
                return existing
            raise
        created = self.get(command.scope, command.job_id)
        if created is None:
            raise JobNotFound(f"job {command.job_id.value} was not persisted")
        return created

    def get(self, scope: ProjectScope, job_id: JobId) -> JobRecord | None:
        row = (
            self._connection.execute(
                sa.select(jobs).where(
                    jobs.c.organization_id == scope.organization_id.value,
                    jobs.c.project_id == scope.project_id.value,
                    jobs.c.id == job_id.value,
                )
            )
            .mappings()
            .first()
        )
        return _record_from_row(row) if row is not None else None

    def claim_next(self, *, now: datetime, limit: int) -> tuple[JobRecord, ...]:
        require_aware_datetime(now, "now")
        if limit < 1:
            raise InvalidJobOperation("claim limit must be positive")
        rows = (
            self._connection.execute(
                sa.select(jobs)
                .where(
                    jobs.c.status == JobStatus.QUEUED.value,
                    jobs.c.attempt < jobs.c.max_attempts,
                )
                .order_by(jobs.c.created_at, jobs.c.id)
                .limit(limit)
                .with_for_update(skip_locked=True)
            )
            .mappings()
            .all()
        )
        records: list[JobRecord] = []
        for row in rows:
            next_attempt = int(row["attempt"]) + 1
            self._connection.execute(
                jobs.update()
                .where(jobs.c.id == str(row["id"]))
                .values(
                    status=JobStatus.RUNNING.value,
                    attempt=next_attempt,
                    started_at=now,
                    completed_at=None,
                    error_code=None,
                    error_message=None,
                )
            )
            records.append(self._must_get_by_id(str(row["id"])))
        return tuple(records)

    def mark_succeeded(self, scope: ProjectScope, job_id: JobId, *, now: datetime) -> JobRecord:
        row = self._lock_scoped(scope, job_id)
        if row["status"] != JobStatus.RUNNING.value:
            raise InvalidJobOperation("only running jobs can succeed")
        self._connection.execute(
            jobs.update()
            .where(jobs.c.id == job_id.value)
            .values(status=JobStatus.SUCCEEDED.value, completed_at=now)
        )
        return self._must_get_by_id(job_id.value)

    def record_failure(
        self,
        scope: ProjectScope,
        job_id: JobId,
        *,
        now: datetime,
        error_code: str,
        error_message: str,
        retryable: bool,
    ) -> JobRecord:
        require_non_empty(error_code, "error code")
        require_non_empty(error_message, "error message")
        row = self._lock_scoped(scope, job_id)
        if row["status"] != JobStatus.RUNNING.value:
            raise InvalidJobOperation("only running jobs can fail or retry")
        attempt = int(row["attempt"])
        max_attempts = int(row["max_attempts"])
        should_retry = retryable and attempt < max_attempts
        values: dict[str, object] = {
            "status": JobStatus.QUEUED.value if should_retry else JobStatus.FAILED.value,
            "error_code": error_code,
            "error_message": error_message,
            "started_at": None if should_retry else row["started_at"],
            "completed_at": None if should_retry else now,
        }
        self._connection.execute(jobs.update().where(jobs.c.id == job_id.value).values(**values))
        return self._must_get_by_id(job_id.value)

    def recover_stale_running(
        self,
        *,
        stale_before: datetime,
        now: datetime,
        limit: int,
    ) -> int:
        require_aware_datetime(stale_before, "stale_before")
        require_aware_datetime(now, "now")
        if limit < 1:
            raise InvalidJobOperation("recovery limit must be positive")
        rows = (
            self._connection.execute(
                sa.select(jobs)
                .where(
                    jobs.c.status == JobStatus.RUNNING.value,
                    jobs.c.started_at <= stale_before,
                )
                .order_by(jobs.c.started_at, jobs.c.id)
                .limit(limit)
                .with_for_update(skip_locked=True)
            )
            .mappings()
            .all()
        )
        for row in rows:
            retryable = int(row["attempt"]) < int(row["max_attempts"])
            self._connection.execute(
                jobs.update()
                .where(jobs.c.id == str(row["id"]))
                .values(
                    status=JobStatus.QUEUED.value if retryable else JobStatus.FAILED.value,
                    started_at=None if retryable else row["started_at"],
                    completed_at=None if retryable else now,
                    error_code="stale_running_job",
                    error_message="running job exceeded recovery threshold",
                )
            )
        return len(rows)

    def _get_by_idempotency(
        self,
        scope: ProjectScope,
        idempotency_key: str | None,
    ) -> JobRecord | None:
        if idempotency_key is None:
            return None
        row = (
            self._connection.execute(
                sa.select(jobs).where(
                    jobs.c.project_id == scope.project_id.value,
                    jobs.c.idempotency_key == idempotency_key,
                )
            )
            .mappings()
            .first()
        )
        return _record_from_row(row) if row is not None else None

    def _lock_scoped(self, scope: ProjectScope, job_id: JobId) -> RowMapping:
        row = (
            self._connection.execute(
                sa.select(jobs)
                .where(
                    jobs.c.organization_id == scope.organization_id.value,
                    jobs.c.project_id == scope.project_id.value,
                    jobs.c.id == job_id.value,
                )
                .with_for_update()
            )
            .mappings()
            .first()
        )
        if row is None:
            raise JobNotFound(f"job {job_id.value} was not found")
        return row

    def _must_get_by_id(self, job_id: str) -> JobRecord:
        row = (
            self._connection.execute(sa.select(jobs).where(jobs.c.id == job_id)).mappings().first()
        )
        if row is None:
            raise JobNotFound(f"job {job_id} was not found")
        return _record_from_row(row)


def _record_from_row(row: RowMapping) -> JobRecord:
    return JobRecord(
        job=Job(
            job_id=JobId(str(row["id"])),
            scope=ProjectScope(
                organization_id=OrganizationId(str(row["organization_id"])),
                project_id=ProjectId(str(row["project_id"])),
            ),
            job_type=JobType(str(row["job_type"])),
            resource_type=ResourceType(str(row["resource_type"])),
            resource_id=str(row["resource_id"]),
            status=JobStatus(str(row["status"])),
            attempt=int(row["attempt"]),
            max_attempts=int(row["max_attempts"]),
            correlation_id=CorrelationId(str(row["correlation_id"])),
            created_at=row["created_at"],
            started_at=row["started_at"],
            completed_at=row["completed_at"],
        ),
        idempotency_key=str(row["idempotency_key"]) if row["idempotency_key"] is not None else None,
        progress=row["progress_json"],
        error_code=str(row["error_code"]) if row["error_code"] is not None else None,
        error_message=str(row["error_message"]) if row["error_message"] is not None else None,
    )
