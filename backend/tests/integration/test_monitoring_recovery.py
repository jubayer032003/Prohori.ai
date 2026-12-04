import asyncio
import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import delete, select

from prohori.adapters.persistence.database import Database
from prohori.adapters.persistence.models import (
    Base,
    EventStoreRow,
    IncidentProjectionRow,
    IncidentRow,
    OutboxRow,
    ServiceRow,
)
from prohori.adapters.persistence.monitoring import LocalInbox, SqlMonitoringStore
from prohori.adapters.persistence.monitoring_models import EvaluationJob, LocalNotification
from prohori.adapters.persistence.reliability import SqlReliabilityStore
from prohori.adapters.persistence.reliability_models import EvaluationRow, ReliabilityBase
from prohori.application.incident_commands import StartInvestigation
from prohori.application.monitoring import Monitor
from prohori.application.reliability import ReliabilityService
from prohori.config import Settings
from prohori.domain.exceptions import InvalidTransition
from prohori.domain.lifecycle.incident import IncidentStatus

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not os.getenv("TEST_DATABASE_URL"), reason="Requires PostgreSQL test database"
    ),
]


class TestClock:
    __test__ = False
    time = datetime(2020, 1, 1, tzinfo=UTC)

    def now(self):
        return self.time


class FailOnce:
    def __init__(self, inbox):
        self.inbox = inbox
        self.failed = False

    async def publish(self, event):
        if not self.failed:
            self.failed = True
            raise ConnectionError("simulated adapter failure")
        await self.inbox.publish(event)


async def test_atomic_claim_lease_recovery_and_retry_delivery():
    db = Database(os.environ["TEST_DATABASE_URL"])
    clock = TestClock()
    service = f"phase31-{uuid4().hex}"
    at = clock.now()
    monitor_store = SqlMonitoringStore(db)
    try:
        async with db.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
            await connection.run_sync(ReliabilityBase.metadata.create_all)
        async with db.session() as session, session.begin():
            session.add(
                ServiceRow(
                    id=service,
                    name=service,
                    owning_team="test",
                    edge_path=True,
                    critical_path=False,
                    created_at=at,
                )
            )
        await asyncio.gather(
            *(monitor_store.enqueue((service,), at, at, timedelta(minutes=1)) for _ in range(2))
        )
        claims = await asyncio.gather(*(monitor_store.claim(at) for _ in range(2)))
        claimed = [job for job in claims if job is not None]
        assert len(claimed) == 1 and claimed[0].service == service
        clock.time += timedelta(seconds=91)
        restarted = SqlMonitoringStore(db)
        recovered = await restarted.claim(clock.now())
        assert recovered is not None and recovered.service == service
        assert recovered.token != claimed[0].token
        reliability = ReliabilityService(SqlReliabilityStore(db), clock, Settings().slo)
        options = {"end": at, "scheduled": True, "dry_run": False}
        first = await reliability.evaluate(service, **options)
        again = await reliability.evaluate(service, **options)
        assert again == first and first["incident_id"]
        await restarted.finish(recovered, clock.now(), first["id"], None)
        await monitor_store.finish(claimed[0], clock.now(), None, "stale owner")
        notifier = FailOnce(LocalInbox(db, clock))
        monitor = Monitor(
            restarted,
            None,
            notifier,
            reliability,
            clock,
            [],
            timedelta(minutes=1),
            timedelta(seconds=15),
            False,
        )
        await monitor.notify()
        await monitor.notify()
        clock.time += timedelta(seconds=3)
        await monitor.notify()
        async with db.session() as session:
            job = await session.get(EvaluationJob, (service, at))
            assert job.status == "completed" and job.attempts == 2 and job.error is None
            row = await session.get(OutboxRow, f"{first['incident_id']}:1")
            assert row.attempt_count == 2 and row.status == "delivered"
            assert [entry["error"] for entry in row.payload["delivery_history"]] == [
                "ConnectionError",
                None,
            ]
            assert await session.get(LocalNotification, row.id) is not None
        command = StartInvestigation(SqlReliabilityStore(db), clock)
        with pytest.raises(InvalidTransition):
            await command.handle(first["incident_id"], "resolve", "phase4-test")
        started, repeated = await asyncio.gather(
            *(
                command.handle(first["incident_id"], "begin_attribution", "phase4-test")
                for _ in range(2)
            )
        )
        assert started.status == repeated.status == IncidentStatus.ATTRIBUTING
        assert started.version == repeated.version == 2
        async with db.session() as session:
            event_id = f"{first['incident_id']}:2"
            event = await session.scalar(
                select(EventStoreRow).where(EventStoreRow.event_id == event_id)
            )
            assert event.event_type == "incident_attribution_started"
            assert await session.get(OutboxRow, event_id) is not None
            projection = await session.get(IncidentProjectionRow, first["incident_id"])
            assert projection.data["status"] == "ATTRIBUTING"
            assert projection.data["evaluation_id"] == first["id"]
    finally:
        async with db.session() as session, session.begin():
            evaluations = select(EvaluationRow.id).where(EvaluationRow.service_id == service)
            incidents = select(IncidentProjectionRow.incident_id).where(
                IncidentProjectionRow.data["service"].astext == service
            )
            outbox = select(OutboxRow.id).where(OutboxRow.correlation_id.in_(evaluations))
            await session.execute(delete(LocalNotification).where(LocalNotification.id.in_(outbox)))
            await session.execute(
                delete(OutboxRow).where(OutboxRow.correlation_id.in_(evaluations))
            )
            await session.execute(
                delete(EventStoreRow).where(EventStoreRow.correlation_id.in_(evaluations))
            )
            ids = list(await session.scalars(incidents))
            await session.execute(
                delete(IncidentProjectionRow).where(IncidentProjectionRow.incident_id.in_(ids))
            )
            await session.execute(delete(IncidentRow).where(IncidentRow.id.in_(ids)))
            await session.execute(delete(EvaluationJob).where(EvaluationJob.service_id == service))
            await session.execute(delete(EvaluationRow).where(EvaluationRow.service_id == service))
            await session.execute(delete(ServiceRow).where(ServiceRow.id == service))
        await db.close()
