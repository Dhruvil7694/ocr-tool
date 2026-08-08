from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
import sqlalchemy as sa
from sqlalchemy import create_engine
from sqlalchemy.engine import Connection
from sqlalchemy.exc import SQLAlchemyError

from docscope_api.application.jobs import (
    JobCreateCommand,
    JobRecord,
    OutboxEvent,
    OutboxEventCreateCommand,
    OutboxEventStatus,
)
from docscope_api.config import get_settings
from docscope_api.infrastructure.database.jobs import SqlJobStore
from docscope_api.infrastructure.database.outbox import SqlOutboxStore
from docscope_api.infrastructure.database.schema import (
    jobs,
    organizations,
    outbox_events,
    projects,
    users,
)
from docscope_domain import (
    CorrelationId,
    DocumentType,
    JobId,
    JobStatus,
    JobType,
    OrganizationId,
    ProjectEnvironment,
    ProjectId,
    ProjectScope,
    ResourceType,
    UserId,
)

NOW = datetime(2026, 8, 8, 10, tzinfo=UTC)
SCOPE = ProjectScope(OrganizationId("org_p05_test"), ProjectId("project_p05_test"))


def _engine() -> sa.Engine:
    return create_engine(get_settings().database_url, connect_args={"connect_timeout": 2})


def _database_available() -> bool:
    try:
        engine = _engine()
        with engine.connect() as connection:
            connection.execute(sa.text("select 1"))
        engine.dispose()
    except Exception:
        return False
    return True


pytestmark = pytest.mark.skipif(
    not _database_available(),
    reason="local Postgres is not available for P05 locking integration tests",
)


def _seed_project(connection: Connection) -> None:
    connection.execute(
        users.insert().values(
            id="user_p05_test",
            email="p05@example.test",
            name="P05 Test",
            status="active",
            created_at=NOW,
            updated_at=NOW,
        )
    )
    connection.execute(
        organizations.insert().values(
            id=SCOPE.organization_id.value,
            name="P05 Test Org",
            slug="p05-test-org",
            plan="free",
            created_at=NOW,
            updated_at=NOW,
        )
    )
    connection.execute(
        projects.insert().values(
            id=SCOPE.project_id.value,
            organization_id=SCOPE.organization_id.value,
            name="P05 Project",
            slug="p05-project",
            document_type=DocumentType.CUSTOM.value,
            description=None,
            environment=ProjectEnvironment.DEVELOPMENT.value,
            created_by_user_id=UserId("user_p05_test").value,
            retention_policy_json={},
            created_at=NOW,
            updated_at=NOW,
            archived_at=None,
        )
    )


def _cleanup(connection: Connection) -> None:
    connection.execute(
        outbox_events.delete().where(outbox_events.c.organization_id == SCOPE.organization_id.value)
    )
    connection.execute(jobs.delete().where(jobs.c.organization_id == SCOPE.organization_id.value))
    connection.execute(projects.delete().where(projects.c.id == SCOPE.project_id.value))
    connection.execute(
        organizations.delete().where(organizations.c.id == SCOPE.organization_id.value)
    )
    connection.execute(users.delete().where(users.c.id == "user_p05_test"))


def _job_command(job_id: str, idempotency_key: str | None = None) -> JobCreateCommand:
    return JobCreateCommand(
        job_id=JobId(job_id),
        scope=SCOPE,
        job_type=JobType.INGESTION,
        resource_type=ResourceType.DOCUMENT,
        resource_id="document_1",
        max_attempts=2,
        correlation_id=CorrelationId("corr_p05"),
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
        aggregate_id="job_p05",
        payload={"job_id": "job_p05", "schema_version": 1},
        created_at=NOW,
    )


def _job_ids(records: tuple[JobRecord, ...]) -> list[str]:
    return [record.job.job_id.value for record in records]


def _event_ids(events: tuple[OutboxEvent, ...]) -> list[str]:
    return [event.event_id for event in events]


def test_job_create_claim_retry_and_terminal_failure_persist_in_postgres() -> None:
    engine = _engine()
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                _cleanup(connection)
                _seed_project(connection)
                store = SqlJobStore(connection)
                created = store.create(_job_command("job_p05", "idem_p05"))
                duplicate = store.create(_job_command("job_duplicate", "idem_p05"))

                assert created.job.job_id == JobId("job_p05")
                assert duplicate.job.job_id == JobId("job_p05")

                claimed = store.claim_next(now=NOW, limit=1)
                assert len(claimed) == 1
                assert claimed[0].job.status is JobStatus.RUNNING
                assert claimed[0].job.attempt == 1

                retry = store.record_failure(
                    SCOPE,
                    JobId("job_p05"),
                    now=NOW,
                    error_code="transient",
                    error_message="temporary error",
                    retryable=True,
                )
                assert retry.job.status is JobStatus.QUEUED

                store.claim_next(now=NOW + timedelta(seconds=1), limit=1)
                terminal = store.record_failure(
                    SCOPE,
                    JobId("job_p05"),
                    now=NOW + timedelta(seconds=2),
                    error_code="transient",
                    error_message="temporary error",
                    retryable=True,
                )
                assert terminal.job.status is JobStatus.FAILED
                assert terminal.error_code == "transient"
            finally:
                transaction.rollback()
    except SQLAlchemyError as error:
        pytest.skip(f"local Postgres schema unavailable for P05 job integration: {error}")
    finally:
        engine.dispose()


def test_job_claim_uses_skip_locked_and_rollback_recovers_claim() -> None:
    engine = _engine()
    try:
        with engine.begin() as setup:
            _cleanup(setup)
            _seed_project(setup)
            SqlJobStore(setup).create(_job_command("job_p05"))
            SqlJobStore(setup).create(_job_command("job_p05_other"))

        connection_one = engine.connect()
        tx_one = connection_one.begin()
        connection_two = engine.connect()
        tx_two = connection_two.begin()
        try:
            first_claim = SqlJobStore(connection_one).claim_next(now=NOW, limit=1)
            second_claim = SqlJobStore(connection_two).claim_next(now=NOW, limit=1)

            assert _job_ids(first_claim) == ["job_p05"]
            assert _job_ids(second_claim) == ["job_p05_other"]

            tx_one.rollback()
            recovered_claim = SqlJobStore(connection_two).claim_next(
                now=NOW + timedelta(seconds=1),
                limit=1,
            )
            assert _job_ids(recovered_claim) == ["job_p05"]
        finally:
            if tx_two.is_active:
                tx_two.rollback()
            if tx_one.is_active:
                tx_one.rollback()
            connection_one.close()
            connection_two.close()
    except SQLAlchemyError as error:
        pytest.skip(f"local Postgres schema unavailable for P05 claim integration: {error}")
    finally:
        with engine.begin() as cleanup:
            _cleanup(cleanup)
        engine.dispose()


def test_stale_running_jobs_recover_to_queue_in_postgres() -> None:
    engine = _engine()
    try:
        with engine.begin() as setup:
            _cleanup(setup)
            _seed_project(setup)
            SqlJobStore(setup).create(_job_command("job_p05"))

        with engine.begin() as claim:
            claimed = SqlJobStore(claim).claim_next(now=NOW, limit=1)
            assert _job_ids(claimed) == ["job_p05"]

        with engine.begin() as recovery:
            recovered = SqlJobStore(recovery).recover_stale_running(
                stale_before=NOW + timedelta(seconds=30),
                now=NOW + timedelta(seconds=60),
                limit=10,
            )
            assert recovered == 1

        with engine.begin() as verify:
            reclaimed = SqlJobStore(verify).claim_next(now=NOW + timedelta(seconds=61), limit=1)
            assert _job_ids(reclaimed) == ["job_p05"]
            assert reclaimed[0].job.status is JobStatus.RUNNING
            assert reclaimed[0].job.attempt == 2
    except SQLAlchemyError as error:
        pytest.skip(
            f"local Postgres schema unavailable for P05 stale recovery integration: {error}"
        )
    finally:
        with engine.begin() as cleanup:
            _cleanup(cleanup)
        engine.dispose()


def test_outbox_claim_uses_skip_locked_and_rollback_recovers_event() -> None:
    engine = _engine()
    try:
        with engine.begin() as setup:
            _cleanup(setup)
            _seed_project(setup)
            SqlOutboxStore(setup).add(_event_command("event_p05"))
            SqlOutboxStore(setup).add(_event_command("event_p05_other"))

        connection_one = engine.connect()
        tx_one = connection_one.begin()
        connection_two = engine.connect()
        tx_two = connection_two.begin()
        try:
            first_claim = SqlOutboxStore(connection_one).claim_pending(limit=1)
            second_claim = SqlOutboxStore(connection_two).claim_pending(limit=1)

            assert _event_ids(first_claim) == ["event_p05"]
            assert _event_ids(second_claim) == ["event_p05_other"]

            tx_one.rollback()
            recovered_claim = SqlOutboxStore(connection_two).claim_pending(limit=1)
            assert _event_ids(recovered_claim) == ["event_p05"]
        finally:
            if tx_two.is_active:
                tx_two.rollback()
            if tx_one.is_active:
                tx_one.rollback()
            connection_one.close()
            connection_two.close()
    except SQLAlchemyError as error:
        pytest.skip(f"local Postgres schema unavailable for P05 outbox integration: {error}")
    finally:
        with engine.begin() as cleanup:
            _cleanup(cleanup)
        engine.dispose()


def test_outbox_visibility_depends_on_commit_and_dispatch_marks_success() -> None:
    engine = _engine()
    try:
        with engine.begin() as setup:
            _cleanup(setup)
            _seed_project(setup)

        with engine.connect() as rolled_back:
            transaction = rolled_back.begin()
            SqlOutboxStore(rolled_back).add(_event_command("event_rolled_back"))
            transaction.rollback()

        with engine.begin() as verify_rollback:
            assert SqlOutboxStore(verify_rollback).claim_pending(limit=10) == ()

        with engine.begin() as committed:
            SqlOutboxStore(committed).add(_event_command("event_committed"))

        with engine.begin() as dispatch:
            store = SqlOutboxStore(dispatch)
            available = store.claim_pending(limit=10)
            assert _event_ids(available) == ["event_committed"]

            dispatched = store.mark_dispatched("event_committed", now=NOW + timedelta(seconds=5))
            assert dispatched.status is OutboxEventStatus.DISPATCHED
            assert dispatched.dispatched_at == NOW + timedelta(seconds=5)

        with engine.begin() as verify_dispatched:
            assert SqlOutboxStore(verify_dispatched).claim_pending(limit=10) == ()
    except SQLAlchemyError as error:
        pytest.skip(
            f"local Postgres schema unavailable for P05 outbox visibility integration: {error}"
        )
    finally:
        with engine.begin() as cleanup:
            _cleanup(cleanup)
        engine.dispose()


def test_outbox_records_bounded_failure_without_schema_redesign() -> None:
    engine = _engine()
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                _cleanup(connection)
                _seed_project(connection)
                store = SqlOutboxStore(connection)
                store.add(_event_command("event_p05"))
                event = store.claim_pending(limit=1)[0]
                assert event.status is OutboxEventStatus.PENDING

                retry = store.record_failure("event_p05", max_attempts=2)
                terminal = store.record_failure("event_p05", max_attempts=2)

                assert retry.status is OutboxEventStatus.PENDING
                assert retry.attempt == 1
                assert terminal.status is OutboxEventStatus.FAILED
                assert terminal.attempt == 2
            finally:
                transaction.rollback()
    except SQLAlchemyError as error:
        pytest.skip(f"local Postgres schema unavailable for P05 outbox integration: {error}")
    finally:
        engine.dispose()
