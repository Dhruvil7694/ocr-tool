"""Application contracts for P05 jobs and transactional outbox dispatch."""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol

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

logger = logging.getLogger(__name__)


class JobOutboxError(Exception):
    """Base error for project-owned job and outbox failures."""


class JobNotFound(JobOutboxError):
    """Raised when a scoped job lookup fails."""


class InvalidJobOperation(JobOutboxError):
    """Raised when a job operation would violate lifecycle rules."""


class OutboxPayloadError(JobOutboxError):
    """Raised when an outbox payload is not deterministic JSON."""


class OutboxPublishError(JobOutboxError):
    """Raised when an outbox publisher cannot deliver an event."""


class OutboxEventStatus(StrEnum):
    PENDING = "pending"
    DISPATCHED = "dispatched"
    FAILED = "failed"


JsonPayload = Mapping[str, object]


@dataclass(frozen=True, slots=True)
class JobCreateCommand:
    job_id: JobId
    scope: ProjectScope
    job_type: JobType
    resource_type: ResourceType
    resource_id: str
    max_attempts: int
    correlation_id: CorrelationId
    created_at: datetime
    idempotency_key: str | None = None

    def __post_init__(self) -> None:
        require_non_empty(self.resource_id, "resource id")
        if self.max_attempts < 1:
            raise InvalidJobOperation("job max_attempts must be positive")
        require_aware_datetime(self.created_at, "created_at")
        if self.idempotency_key is not None:
            require_non_empty(self.idempotency_key, "idempotency key")


@dataclass(frozen=True, slots=True)
class JobRecord:
    job: Job
    idempotency_key: str | None
    progress: JsonPayload | None
    error_code: str | None
    error_message: str | None


@dataclass(frozen=True, slots=True)
class OutboxEventCreateCommand:
    event_id: str
    organization_id: OrganizationId
    project_id: ProjectId | None
    event_type: str
    aggregate_type: str
    aggregate_id: str
    payload: JsonPayload
    created_at: datetime

    def __post_init__(self) -> None:
        require_non_empty(self.event_id, "event id")
        require_non_empty(self.event_type, "event type")
        require_non_empty(self.aggregate_type, "aggregate type")
        require_non_empty(self.aggregate_id, "aggregate id")
        require_aware_datetime(self.created_at, "created_at")
        ensure_deterministic_payload(self.payload)


@dataclass(frozen=True, slots=True)
class OutboxEvent:
    event_id: str
    organization_id: OrganizationId
    project_id: ProjectId | None
    event_type: str
    aggregate_type: str
    aggregate_id: str
    payload: JsonPayload
    status: OutboxEventStatus
    attempt: int
    created_at: datetime
    dispatched_at: datetime | None


@dataclass(frozen=True, slots=True)
class DispatchResult:
    claimed: int
    dispatched: int
    failed: int
    retryable_failures: int
    terminal_failures: int


class JobStore(Protocol):
    def create(self, command: JobCreateCommand) -> JobRecord: ...

    def get(self, scope: ProjectScope, job_id: JobId) -> JobRecord | None: ...

    def claim_next(self, *, now: datetime, limit: int) -> tuple[JobRecord, ...]: ...

    def mark_succeeded(self, scope: ProjectScope, job_id: JobId, *, now: datetime) -> JobRecord: ...

    def record_failure(
        self,
        scope: ProjectScope,
        job_id: JobId,
        *,
        now: datetime,
        error_code: str,
        error_message: str,
        retryable: bool,
    ) -> JobRecord: ...

    def recover_stale_running(
        self,
        *,
        stale_before: datetime,
        now: datetime,
        limit: int,
    ) -> int: ...


class OutboxStore(Protocol):
    def add(self, command: OutboxEventCreateCommand) -> OutboxEvent: ...

    def claim_pending(self, *, limit: int) -> tuple[OutboxEvent, ...]: ...

    def mark_dispatched(self, event_id: str, *, now: datetime) -> OutboxEvent: ...

    def record_failure(
        self,
        event_id: str,
        *,
        max_attempts: int,
    ) -> OutboxEvent: ...


class EventPublisher(Protocol):
    def publish(self, event: OutboxEvent) -> None: ...


def ensure_deterministic_payload(payload: JsonPayload) -> str:
    try:
        return json.dumps(payload, sort_keys=True, separators=(",", ":"))
    except (TypeError, ValueError) as error:
        raise OutboxPayloadError("outbox payload must be deterministic JSON") from error


class JobService:
    """Coordinates P05 job creation and lifecycle transitions."""

    def __init__(self, *, jobs: JobStore, outbox: OutboxStore | None = None) -> None:
        self._jobs = jobs
        self._outbox = outbox

    def create_job(
        self,
        command: JobCreateCommand,
        *,
        outbox_event: OutboxEventCreateCommand | None = None,
    ) -> JobRecord:
        record = self._jobs.create(command)
        if outbox_event is not None:
            if self._outbox is None:
                raise InvalidJobOperation("outbox store is required to emit a job event")
            self._outbox.add(outbox_event)
        logger.info(
            "job_created",
            extra={
                "job_id": record.job.job_id.value,
                "project_id": record.job.scope.project_id.value,
                "job_type": record.job.job_type.value,
                "correlation_id": record.job.correlation_id.value,
            },
        )
        return record

    def claim_jobs(self, *, now: datetime, limit: int) -> tuple[JobRecord, ...]:
        require_aware_datetime(now, "now")
        records = self._jobs.claim_next(now=now, limit=limit)
        for record in records:
            logger.info(
                "job_claimed",
                extra={
                    "job_id": record.job.job_id.value,
                    "attempt": record.job.attempt,
                    "correlation_id": record.job.correlation_id.value,
                },
            )
        return records

    def succeed(self, scope: ProjectScope, job_id: JobId, *, now: datetime) -> JobRecord:
        record = self._jobs.mark_succeeded(scope, job_id, now=now)
        logger.info(
            "job_succeeded",
            extra={"job_id": job_id.value, "correlation_id": record.job.correlation_id.value},
        )
        return record

    def fail(
        self,
        scope: ProjectScope,
        job_id: JobId,
        *,
        now: datetime,
        error_code: str,
        error_message: str,
        retryable: bool,
    ) -> JobRecord:
        record = self._jobs.record_failure(
            scope,
            job_id,
            now=now,
            error_code=error_code,
            error_message=error_message,
            retryable=retryable,
        )
        event_name = "job_retried" if record.job.status is JobStatus.QUEUED else "job_failed"
        logger.info(
            event_name,
            extra={
                "job_id": job_id.value,
                "attempt": record.job.attempt,
                "max_attempts": record.job.max_attempts,
                "error_code": error_code,
                "correlation_id": record.job.correlation_id.value,
            },
        )
        return record

    def recover_stale_running(
        self,
        *,
        stale_before: datetime,
        now: datetime,
        limit: int,
    ) -> int:
        recovered = self._jobs.recover_stale_running(
            stale_before=stale_before,
            now=now,
            limit=limit,
        )
        logger.info("jobs_stale_recovered", extra={"recovered": recovered})
        return recovered


class OutboxDispatcher:
    """Dispatches already-committed outbox events through a project-owned publisher."""

    def __init__(
        self, *, outbox: OutboxStore, publisher: EventPublisher, max_attempts: int
    ) -> None:
        if max_attempts < 1:
            raise InvalidJobOperation("outbox max_attempts must be positive")
        self._outbox = outbox
        self._publisher = publisher
        self._max_attempts = max_attempts

    def dispatch_once(self, *, limit: int, now: datetime) -> DispatchResult:
        require_aware_datetime(now, "now")
        events = self._outbox.claim_pending(limit=limit)
        dispatched = 0
        retryable_failures = 0
        terminal_failures = 0

        for event in events:
            try:
                self._publisher.publish(event)
                self._outbox.mark_dispatched(event.event_id, now=now)
                dispatched += 1
                logger.info(
                    "outbox_event_dispatched",
                    extra={
                        "event_id": event.event_id,
                        "event_type": event.event_type,
                        "attempt": event.attempt + 1,
                    },
                )
            except Exception as error:
                updated = self._outbox.record_failure(
                    event.event_id,
                    max_attempts=self._max_attempts,
                )
                if updated.status is OutboxEventStatus.FAILED:
                    terminal_failures += 1
                else:
                    retryable_failures += 1
                logger.warning(
                    "outbox_event_delivery_failed",
                    extra={
                        "event_id": event.event_id,
                        "event_type": event.event_type,
                        "attempt": updated.attempt,
                        "terminal": updated.status is OutboxEventStatus.FAILED,
                        "error_type": type(error).__name__,
                    },
                )

        return DispatchResult(
            claimed=len(events),
            dispatched=dispatched,
            failed=retryable_failures + terminal_failures,
            retryable_failures=retryable_failures,
            terminal_failures=terminal_failures,
        )


class RecordingEventPublisher:
    """Test/local publisher that records events without external side effects."""

    def __init__(self) -> None:
        self.events: list[OutboxEvent] = []

    def publish(self, event: OutboxEvent) -> None:
        self.events.append(event)
