"""SQL-backed transactional outbox store for P05."""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.engine import Connection, RowMapping

from docscope_api.application.jobs import (
    InvalidJobOperation,
    OutboxEvent,
    OutboxEventCreateCommand,
    OutboxEventStatus,
)
from docscope_api.infrastructure.database.schema import outbox_events
from docscope_domain import OrganizationId, ProjectId


class SqlOutboxStore:
    """Persists and claims outbox records using transaction-scoped row locks."""

    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def add(self, command: OutboxEventCreateCommand) -> OutboxEvent:
        self._connection.execute(
            outbox_events.insert().values(
                id=command.event_id,
                organization_id=command.organization_id.value,
                project_id=command.project_id.value if command.project_id is not None else None,
                event_type=command.event_type,
                aggregate_type=command.aggregate_type,
                aggregate_id=command.aggregate_id,
                payload_json=dict(command.payload),
                status=OutboxEventStatus.PENDING.value,
                attempt=0,
                created_at=command.created_at,
                dispatched_at=None,
            )
        )
        return self._must_get(command.event_id)

    def claim_pending(self, *, limit: int) -> tuple[OutboxEvent, ...]:
        if limit < 1:
            raise InvalidJobOperation("outbox claim limit must be positive")
        rows = (
            self._connection.execute(
                sa.select(outbox_events)
                .where(outbox_events.c.status == OutboxEventStatus.PENDING.value)
                .order_by(outbox_events.c.created_at, outbox_events.c.id)
                .limit(limit)
                .with_for_update(skip_locked=True)
            )
            .mappings()
            .all()
        )
        return tuple(_event_from_row(row) for row in rows)

    def mark_dispatched(self, event_id: str, *, now: datetime) -> OutboxEvent:
        row = self._lock_event(event_id)
        if row["status"] != OutboxEventStatus.PENDING.value:
            raise InvalidJobOperation("only pending outbox events can be dispatched")
        self._connection.execute(
            outbox_events.update()
            .where(outbox_events.c.id == event_id)
            .values(
                status=OutboxEventStatus.DISPATCHED.value,
                attempt=int(row["attempt"]) + 1,
                dispatched_at=now,
            )
        )
        return self._must_get(event_id)

    def record_failure(self, event_id: str, *, max_attempts: int) -> OutboxEvent:
        if max_attempts < 1:
            raise InvalidJobOperation("outbox max_attempts must be positive")
        row = self._lock_event(event_id)
        if row["status"] != OutboxEventStatus.PENDING.value:
            raise InvalidJobOperation("only pending outbox events can record delivery failure")
        next_attempt = int(row["attempt"]) + 1
        self._connection.execute(
            outbox_events.update()
            .where(outbox_events.c.id == event_id)
            .values(
                status=OutboxEventStatus.FAILED.value
                if next_attempt >= max_attempts
                else OutboxEventStatus.PENDING.value,
                attempt=next_attempt,
            )
        )
        return self._must_get(event_id)

    def _lock_event(self, event_id: str) -> RowMapping:
        row = (
            self._connection.execute(
                sa.select(outbox_events).where(outbox_events.c.id == event_id).with_for_update()
            )
            .mappings()
            .first()
        )
        if row is None:
            raise InvalidJobOperation(f"outbox event {event_id} was not found")
        return row

    def _must_get(self, event_id: str) -> OutboxEvent:
        row = (
            self._connection.execute(sa.select(outbox_events).where(outbox_events.c.id == event_id))
            .mappings()
            .first()
        )
        if row is None:
            raise InvalidJobOperation(f"outbox event {event_id} was not found")
        return _event_from_row(row)


def _event_from_row(row: RowMapping) -> OutboxEvent:
    project_id = ProjectId(str(row["project_id"])) if row["project_id"] is not None else None
    return OutboxEvent(
        event_id=str(row["id"]),
        organization_id=OrganizationId(str(row["organization_id"])),
        project_id=project_id,
        event_type=str(row["event_type"]),
        aggregate_type=str(row["aggregate_type"]),
        aggregate_id=str(row["aggregate_id"]),
        payload=row["payload_json"],
        status=OutboxEventStatus(str(row["status"])),
        attempt=int(row["attempt"]),
        created_at=row["created_at"],
        dispatched_at=row["dispatched_at"],
    )
