import os
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from prohori.adapters.persistence.database import Database
from prohori.adapters.persistence.models import (
    Base,
    EventStoreRow,
    IdempotencyRecordRow,
    IncidentRow,
    OutboxRow,
)

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not os.getenv("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL not configured"
    ),
]


async def create_database() -> Database:
    database = Database(os.environ["TEST_DATABASE_URL"])
    async with database.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    return database


async def test_idempotency_key_is_unique_in_postgresql() -> None:
    database = await create_database()
    key = f"integration-idempotency-{uuid4()}"
    try:
        async with database.session() as session:
            session.add(
                IdempotencyRecordRow(
                    key=key,
                    operation="action",
                    request_hash="a",
                    response={"outcome": "applied"},
                    created_at=datetime.now(UTC),
                )
            )
            await session.commit()
        with pytest.raises(IntegrityError):
            async with database.session() as session:
                session.add(
                    IdempotencyRecordRow(
                        key=key,
                        operation="action",
                        request_hash="b",
                        response={"outcome": "duplicate"},
                        created_at=datetime.now(UTC),
                    )
                )
                await session.commit()
    finally:
        async with database.session() as session:
            await session.execute(
                delete(IdempotencyRecordRow).where(IdempotencyRecordRow.key == key)
            )
            await session.commit()
        await database.close()


async def test_event_store_rejects_duplicate_aggregate_version() -> None:
    database = await create_database()
    aggregate_id = f"INC-{uuid4()}"
    first_event_id = str(uuid4())
    second_event_id = str(uuid4())
    now = datetime.now(UTC)
    try:
        async with database.session() as session:
            session.add(
                EventStoreRow(
                    event_id=first_event_id,
                    aggregate_id=aggregate_id,
                    aggregate_version=1,
                    event_type="incident_detected",
                    correlation_id=str(uuid4()),
                    causation_id=None,
                    occurred_at=now,
                    payload={},
                )
            )
            await session.commit()
        with pytest.raises(IntegrityError):
            async with database.session() as session:
                session.add(
                    EventStoreRow(
                        event_id=second_event_id,
                        aggregate_id=aggregate_id,
                        aggregate_version=1,
                        event_type="indicator_computed",
                        correlation_id=str(uuid4()),
                        causation_id=first_event_id,
                        occurred_at=now,
                        payload={},
                    )
                )
                await session.commit()
    finally:
        async with database.session() as session:
            await session.execute(
                delete(EventStoreRow).where(EventStoreRow.aggregate_id == aggregate_id)
            )
            await session.commit()
        await database.close()


async def test_state_event_and_outbox_are_atomic() -> None:
    database = await create_database()
    rolled_back_incident = f"INC-ROLLBACK-{uuid4()}"
    rolled_back_outbox = str(uuid4())
    committed_incident = f"INC-COMMIT-{uuid4()}"
    committed_event = str(uuid4())
    committed_outbox = str(uuid4())
    correlation_id = str(uuid4())
    now = datetime.now(UTC)

    class ExpectedRollback(Exception):
        pass

    try:
        with pytest.raises(ExpectedRollback):
            async with database.session() as session, session.begin():
                session.add(
                    IncidentRow(
                        id=rolled_back_incident,
                        summary="Rollback probe",
                        severity="SEV-3",
                        status="DETECTED",
                        autonomy_level="L0",
                        aggregate_version=0,
                        error_budget_consumed=None,
                        created_at=now,
                        updated_at=now,
                    )
                )
                session.add(
                    OutboxRow(
                        id=rolled_back_outbox,
                        aggregate_id=rolled_back_incident,
                        event_type="incident_detected",
                        correlation_id=correlation_id,
                        causation_id=None,
                        status="pending",
                        attempt_count=0,
                        lease_expires_at=None,
                        available_at=now,
                        payload={},
                    )
                )
                raise ExpectedRollback

        async with database.session() as session:
            assert await session.get(IncidentRow, rolled_back_incident) is None
            assert await session.get(OutboxRow, rolled_back_outbox) is None

        async with database.session() as session, session.begin():
            session.add(
                IncidentRow(
                    id=committed_incident,
                    summary="Atomic commit probe",
                    severity="SEV-3",
                    status="DETECTED",
                    autonomy_level="L0",
                    aggregate_version=1,
                    error_budget_consumed=None,
                    created_at=now,
                    updated_at=now,
                )
            )
            session.add(
                EventStoreRow(
                    event_id=committed_event,
                    aggregate_id=committed_incident,
                    aggregate_version=1,
                    event_type="incident_detected",
                    correlation_id=correlation_id,
                    causation_id=None,
                    occurred_at=now,
                    payload={},
                )
            )
            session.add(
                OutboxRow(
                    id=committed_outbox,
                    aggregate_id=committed_incident,
                    event_type="incident_detected",
                    correlation_id=correlation_id,
                    causation_id=committed_event,
                    status="pending",
                    attempt_count=0,
                    lease_expires_at=None,
                    available_at=now,
                    payload={},
                )
            )

        async with database.session() as session:
            assert await session.get(IncidentRow, committed_incident) is not None
            event = await session.scalar(
                select(EventStoreRow).where(EventStoreRow.event_id == committed_event)
            )
            outbox = await session.get(OutboxRow, committed_outbox)
            assert event is not None
            assert outbox is not None
            assert outbox.status == "pending"
            assert outbox.attempt_count == 0
            assert outbox.correlation_id == event.correlation_id
    finally:
        async with database.session() as session:
            await session.execute(delete(OutboxRow).where(OutboxRow.id == committed_outbox))
            await session.execute(
                delete(EventStoreRow).where(EventStoreRow.aggregate_id == committed_incident)
            )
            await session.execute(delete(IncidentRow).where(IncidentRow.id == committed_incident))
            await session.commit()
        await database.close()
