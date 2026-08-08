from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime

import pytest

from docscope_api.application.jobs import (
    DispatchResult,
    EventPublisher,
    InvalidJobOperation,
    JobCreateCommand,
    JobRecord,
    JobService,
    OutboxDispatcher,
    OutboxEvent,
    OutboxEventCreateCommand,
    OutboxEventStatus,
    OutboxPayloadError,
    RecordingEventPublisher,
)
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
)

NOW = datetime(2026, 8, 8, 9, tzinfo=UTC)
SCOPE = ProjectScope(OrganizationId("org_jobs"), ProjectId("project_jobs"))


class FakeJobStore:
    def __init__(self) -> None:
        self.records: dict[str, JobRecord] = {}
        self.idempotency: dict[str, str] = {}

    def create(self, command: JobCreateCommand) -> JobRecord:
        if command.idempotency_key is not None and command.idempotency_key in self.idempotency:
            return self.records[self.idempotency[command.idempotency_key]]
        record = JobRecord(
            job=Job(
                job_id=command.job_id,
                scope=command.scope,
                job_type=command.job_type,
                resource_type=command.resource_type,
                resource_id=command.resource_id,
                status=JobStatus.QUEUED,
                attempt=0,
                max_attempts=command.max_attempts,
                correlation_id=command.correlation_id,
                created_at=command.created_at,
            ),
            idempotency_key=command.idempotency_key,
            progress={},
            error_code=None,
            error_message=None,
        )
        self.records[command.job_id.value] = record
        if command.idempotency_key is not None:
            self.idempotency[command.idempotency_key] = command.job_id.value
        return record

    def get(self, scope: ProjectScope, job_id: JobId) -> JobRecord | None:
        return self.records.get(job_id.value)

    def claim_next(self, *, now: datetime, limit: int) -> tuple[JobRecord, ...]:
        claimed: list[JobRecord] = []
        for record in self.records.values():
            if len(claimed) >= limit:
                break
            if (
                record.job.status is JobStatus.QUEUED
                and record.job.attempt < record.job.max_attempts
            ):
                updated = replace(
                    record,
                    job=replace(
                        record.job,
                        status=JobStatus.RUNNING,
                        attempt=record.job.attempt + 1,
                        started_at=now,
                        completed_at=None,
                    ),
                    error_code=None,
                    error_message=None,
                )
                self.records[record.job.job_id.value] = updated
                claimed.append(updated)
        return tuple(claimed)

    def mark_succeeded(self, scope: ProjectScope, job_id: JobId, *, now: datetime) -> JobRecord:
        record = self.records[job_id.value]
        if record.job.status is not JobStatus.RUNNING:
            raise InvalidJobOperation("only running jobs can succeed")
        updated = replace(
            record,
            job=replace(record.job, status=JobStatus.SUCCEEDED, completed_at=now),
        )
        self.records[job_id.value] = updated
        return updated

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
        record = self.records[job_id.value]
        if record.job.status is not JobStatus.RUNNING:
            raise InvalidJobOperation("only running jobs can fail")
        should_retry = retryable and record.job.attempt < record.job.max_attempts
        updated = replace(
            record,
            job=replace(
                record.job,
                status=JobStatus.QUEUED if should_retry else JobStatus.FAILED,
                started_at=None if should_retry else record.job.started_at,
                completed_at=None if should_retry else now,
            ),
            error_code=error_code,
            error_message=error_message,
        )
        self.records[job_id.value] = updated
        return updated

    def recover_stale_running(
        self,
        *,
        stale_before: datetime,
        now: datetime,
        limit: int,
    ) -> int:
        return 0


class FakeOutboxStore:
    def __init__(self) -> None:
        self.events: dict[str, OutboxEvent] = {}

    def add(self, command: OutboxEventCreateCommand) -> OutboxEvent:
        event = OutboxEvent(
            event_id=command.event_id,
            organization_id=command.organization_id,
            project_id=command.project_id,
            event_type=command.event_type,
            aggregate_type=command.aggregate_type,
            aggregate_id=command.aggregate_id,
            payload=command.payload,
            status=OutboxEventStatus.PENDING,
            attempt=0,
            created_at=command.created_at,
            dispatched_at=None,
        )
        self.events[event.event_id] = event
        return event

    def claim_pending(self, *, limit: int) -> tuple[OutboxEvent, ...]:
        pending = [
            event for event in self.events.values() if event.status is OutboxEventStatus.PENDING
        ]
        return tuple(pending[:limit])

    def mark_dispatched(self, event_id: str, *, now: datetime) -> OutboxEvent:
        event = self.events[event_id]
        updated = replace(
            event,
            status=OutboxEventStatus.DISPATCHED,
            attempt=event.attempt + 1,
            dispatched_at=now,
        )
        self.events[event_id] = updated
        return updated

    def record_failure(self, event_id: str, *, max_attempts: int) -> OutboxEvent:
        event = self.events[event_id]
        next_attempt = event.attempt + 1
        updated = replace(
            event,
            status=OutboxEventStatus.FAILED
            if next_attempt >= max_attempts
            else OutboxEventStatus.PENDING,
            attempt=next_attempt,
        )
        self.events[event_id] = updated
        return updated


class FailingPublisher(EventPublisher):
    def publish(self, event: OutboxEvent) -> None:
        raise RuntimeError("publisher unavailable")


def _job_command(job_id: str, idempotency_key: str | None = None) -> JobCreateCommand:
    return JobCreateCommand(
        job_id=JobId(job_id),
        scope=SCOPE,
        job_type=JobType.INGESTION,
        resource_type=ResourceType.DOCUMENT,
        resource_id="document_1",
        max_attempts=2,
        correlation_id=CorrelationId("corr_1"),
        created_at=NOW,
        idempotency_key=idempotency_key,
    )


def _event_command(event_id: str) -> OutboxEventCreateCommand:
    return OutboxEventCreateCommand(
        event_id=event_id,
        organization_id=SCOPE.organization_id,
        project_id=SCOPE.project_id,
        event_type="job.created",
        aggregate_type="job",
        aggregate_id="job_1",
        payload={"job_id": "job_1", "schema_version": 1},
        created_at=NOW,
    )


def test_job_creation_can_persist_outbox_event_in_same_service_call() -> None:
    jobs = FakeJobStore()
    outbox = FakeOutboxStore()
    service = JobService(jobs=jobs, outbox=outbox)

    record = service.create_job(
        _job_command("job_1", "idem_1"), outbox_event=_event_command("evt_1")
    )
    duplicate = service.create_job(_job_command("job_duplicate", "idem_1"))

    assert record.job.job_id == JobId("job_1")
    assert duplicate.job.job_id == JobId("job_1")
    assert outbox.events["evt_1"].status is OutboxEventStatus.PENDING


def test_job_failure_requeues_until_attempt_limit_then_fails() -> None:
    jobs = FakeJobStore()
    service = JobService(jobs=jobs)
    service.create_job(_job_command("job_1"))

    first_claim = service.claim_jobs(now=NOW, limit=1)[0]
    assert first_claim.job.attempt == 1

    retry = service.fail(
        SCOPE,
        JobId("job_1"),
        now=NOW,
        error_code="transient",
        error_message="temporary database issue",
        retryable=True,
    )
    assert retry.job.status is JobStatus.QUEUED

    service.claim_jobs(now=NOW, limit=1)
    terminal = service.fail(
        SCOPE,
        JobId("job_1"),
        now=NOW,
        error_code="transient",
        error_message="temporary database issue",
        retryable=True,
    )
    assert terminal.job.status is JobStatus.FAILED
    assert terminal.job.completed_at == NOW


def test_terminal_job_is_not_overwritten_as_succeeded() -> None:
    jobs = FakeJobStore()
    service = JobService(jobs=jobs)
    service.create_job(_job_command("job_1"))
    service.claim_jobs(now=NOW, limit=1)
    service.fail(
        SCOPE,
        JobId("job_1"),
        now=NOW,
        error_code="permanent",
        error_message="invalid payload",
        retryable=False,
    )

    with pytest.raises(InvalidJobOperation):
        service.succeed(SCOPE, JobId("job_1"), now=NOW)


def test_outbox_dispatcher_marks_successful_delivery() -> None:
    outbox = FakeOutboxStore()
    outbox.add(_event_command("evt_1"))
    publisher = RecordingEventPublisher()
    dispatcher = OutboxDispatcher(outbox=outbox, publisher=publisher, max_attempts=3)

    result = dispatcher.dispatch_once(limit=10, now=NOW)

    assert result == DispatchResult(
        claimed=1,
        dispatched=1,
        failed=0,
        retryable_failures=0,
        terminal_failures=0,
    )
    assert publisher.events[0].event_id == "evt_1"
    assert outbox.events["evt_1"].status is OutboxEventStatus.DISPATCHED


def test_outbox_dispatcher_bounds_failures() -> None:
    outbox = FakeOutboxStore()
    outbox.add(_event_command("evt_1"))
    dispatcher = OutboxDispatcher(outbox=outbox, publisher=FailingPublisher(), max_attempts=2)

    first = dispatcher.dispatch_once(limit=10, now=NOW)
    second = dispatcher.dispatch_once(limit=10, now=NOW)

    assert first.retryable_failures == 1
    assert second.terminal_failures == 1
    assert outbox.events["evt_1"].status is OutboxEventStatus.FAILED


def test_outbox_payload_must_be_deterministic_json() -> None:
    with pytest.raises(OutboxPayloadError):
        OutboxEventCreateCommand(
            event_id="evt_bad",
            organization_id=SCOPE.organization_id,
            project_id=SCOPE.project_id,
            event_type="job.created",
            aggregate_type="job",
            aggregate_id="job_1",
            payload={"bad": object()},
            created_at=NOW,
        )
