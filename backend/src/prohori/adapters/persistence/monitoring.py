from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from uuid import uuid4

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert

from prohori.adapters.persistence.database import Database
from prohori.adapters.persistence.models import (
    EventStoreRow,
    EvidenceRow,
    ObservationRow,
    OutboxRow,
    ServiceRow,
)
from prohori.adapters.persistence.monitoring_models import (
    EvaluationJob,
    LocalNotification,
    MonitoringCursor,
)
from prohori.adapters.persistence.reliability_models import ReliabilityPolicyRow
from prohori.application.monitoring import Scan, ScheduledEvaluation
from prohori.application.tracing import trace_parent
from prohori.domain.entities.models import DomainEvent
from prohori.domain.ports.contracts import Clock

CURSOR = "loki-reliability-v1"
MAX_ATTEMPTS = 4


class SqlBatch:
    def __init__(self, session, cursor: MonitoringCursor) -> None:
        self.session = session
        self.cursor = cursor
        self.watermark = cursor.watermark

    async def accept(self, scan: Scan, end: datetime, now: datetime) -> None:
        services = set(await self.session.scalars(select(ServiceRow.id)))
        observations, evidence = [], []
        self.cursor.rejected += scan.rejected
        parent = trace_parent()
        for row in scan.observations:
            if row.service not in services:
                self.cursor.rejected += 1
                continue
            identity = f"live-{row.identity}"
            payload = {
                "provenance": "operator-captured",
                "source": CURSOR,
                "attributes": row.attributes,
                "original_timestamp": row.occurred_at.isoformat(),
                "ingestion_unix_ns": row.received_ns,
                "processing_timestamp": now.isoformat(),
                **({"collect_trace_parent": parent} if parent else {}),
            }
            observations.append(
                {
                    "id": identity,
                    "service_id": row.service,
                    "observation_type": row.kind,
                    "observed_at": row.occurred_at,
                    "deduplication_key": identity,
                    "payload": payload,
                }
            )
            evidence.append(
                {
                    "id": f"ev-{row.identity}",
                    "observation_id": identity,
                    "evidence_type": row.kind,
                    "source": CURSOR,
                    "locator": f"loki:{row.received_ns}:{row.identity}",
                    "payload": {**payload, "raw": row.raw},
                    "occurred_at": row.occurred_at,
                }
            )
        if observations:
            await self.session.execute(
                insert(ObservationRow).on_conflict_do_nothing(), observations
            )
            await self.session.execute(insert(EvidenceRow).on_conflict_do_nothing(), evidence)
        self.cursor.watermark = end
        self.cursor.last_success = now
        self.cursor.error = None

    def fail(self, reason: str) -> None:
        self.cursor.error = reason


class SqlDelivery:
    def __init__(self, row: OutboxRow, event: EventStoreRow, now: datetime) -> None:
        self.row, self.now = row, now
        self.event = DomainEvent(
            event.event_id,
            event.event_type,
            event.aggregate_id,
            event.aggregate_version,
            event.occurred_at,
            event.correlation_id,
            event.causation_id,
            event.payload,
        )

    def complete(self, error: str | None) -> None:
        self.row.attempt_count += 1
        attempt = {"attempted_at": self.now.isoformat(), "error": error}
        self.row.payload = {
            **self.row.payload,
            "delivery_error": error,
            "last_attempt_at": self.now.isoformat(),
            "delivery_history": [*self.row.payload.get("delivery_history", []), attempt],
        }
        if error is None:
            self.row.status = "delivered"
        elif self.row.attempt_count >= MAX_ATTEMPTS:
            self.row.status = "failed"
        else:
            self.row.available_at = self.now + timedelta(seconds=2**self.row.attempt_count)


class SqlMonitoringStore:
    def __init__(self, database: Database) -> None:
        self.database = database

    @asynccontextmanager
    async def ingestion(self, initial: datetime):
        async with self.database.session() as session, session.begin():
            if await session.get(MonitoringCursor, CURSOR) is None:
                await session.execute(
                    insert(MonitoringCursor)
                    .values(id=CURSOR, watermark=initial, rejected=0)
                    .on_conflict_do_nothing()
                )
            cursor = await session.scalar(
                select(MonitoringCursor)
                .where(MonitoringCursor.id == CURSOR)
                .with_for_update(skip_locked=True)
            )
            yield SqlBatch(session, cursor) if cursor else None

    async def enqueue(self, services, boundary, now, interval) -> None:
        if not services:
            return
        async with self.database.session() as session, session.begin():
            catalog = (
                await session.execute(
                    select(ServiceRow.id, ReliabilityPolicyRow.options)
                    .outerjoin(
                        ReliabilityPolicyRow, ReliabilityPolicyRow.service_id == ServiceRow.id
                    )
                    .where(ServiceRow.id.in_(services))
                )
            ).all()
            latest = dict(
                (
                    await session.execute(
                        select(EvaluationJob.service_id, func.max(EvaluationJob.scheduled_at))
                        .where(EvaluationJob.service_id.in_(services))
                        .group_by(EvaluationJob.service_id)
                    )
                ).all()
            )
            for service, options in catalog:
                previous = latest.get(service)
                if previous and previous >= boundary:
                    continue
                slot = max(previous + interval, boundary - 3 * interval) if previous else boundary
                while slot <= boundary:
                    await session.execute(
                        insert(EvaluationJob)
                        .values(
                            service_id=service,
                            scheduled_at=slot,
                            available_at=now,
                            status="pending",
                            attempts=0,
                            policy_options=options or {},
                        )
                        .on_conflict_do_nothing()
                    )
                    slot += interval

    async def claim(self, now: datetime) -> ScheduledEvaluation | None:
        async with self.database.session() as session, session.begin():
            await session.execute(
                update(EvaluationJob)
                .where(
                    EvaluationJob.status == "running",
                    EvaluationJob.lease_until <= now,
                    EvaluationJob.attempts >= MAX_ATTEMPTS,
                )
                .values(
                    status="failed",
                    finished_at=now,
                    error="retry_budget_exhausted",
                    lease_until=None,
                    lease_token=None,
                )
            )
            row = await session.scalar(
                select(EvaluationJob)
                .where(
                    or_(
                        and_(EvaluationJob.status == "pending", EvaluationJob.available_at <= now),
                        and_(EvaluationJob.status == "running", EvaluationJob.lease_until <= now),
                    ),
                    EvaluationJob.attempts < MAX_ATTEMPTS,
                )
                .order_by(EvaluationJob.scheduled_at, EvaluationJob.service_id)
                .limit(1)
                .with_for_update(skip_locked=True)
            )
            if row is None:
                return None
            row.status, row.started_at = "running", now
            row.lease_token, row.lease_until = uuid4().hex, now + timedelta(seconds=90)
            row.attempts += 1
            return ScheduledEvaluation(
                row.service_id, row.scheduled_at, row.lease_token, row.policy_options
            )

    async def finish(self, job, now, identity, error) -> None:
        async with self.database.session() as session, session.begin():
            row = await session.get(
                EvaluationJob, (job.service, job.scheduled_at), with_for_update=True
            )
            if row is None or row.lease_token != job.token:
                return
            row.lease_token = row.lease_until = None
            row.evaluation_id, row.error = identity, error
            if error and row.attempts < MAX_ATTEMPTS:
                row.status, row.available_at = "pending", now + timedelta(seconds=2**row.attempts)
            else:
                row.status, row.finished_at = ("failed" if error else "completed"), now

    @asynccontextmanager
    async def delivery(self, now):
        async with self.database.session() as session, session.begin():
            pair = (
                await session.execute(
                    select(OutboxRow, EventStoreRow)
                    .join(EventStoreRow, EventStoreRow.event_id == OutboxRow.id)
                    .where(
                        OutboxRow.status == "pending",
                        OutboxRow.available_at <= now,
                        OutboxRow.payload["notify_operator"].astext == "true",
                    )
                    .order_by(OutboxRow.available_at, OutboxRow.id)
                    .limit(1)
                    .with_for_update(skip_locked=True, key_share=True, of=OutboxRow)
                )
            ).first()
            yield SqlDelivery(*pair, now) if pair else None

    async def status(self) -> dict:
        async with self.database.session() as session:
            cursor = await session.get(MonitoringCursor, CURSOR)
            jobs = list(
                await session.scalars(
                    select(EvaluationJob)
                    .order_by(EvaluationJob.scheduled_at.desc(), EvaluationJob.service_id)
                    .limit(20)
                )
            )
            deliveries = (
                await session.execute(
                    select(OutboxRow, LocalNotification.delivered_at)
                    .outerjoin(LocalNotification, LocalNotification.id == OutboxRow.id)
                    .where(OutboxRow.payload["notify_operator"].astext == "true")
                    .order_by(OutboxRow.available_at.desc())
                    .limit(20)
                )
            ).all()
        return {
            "ingestion": {
                key: getattr(cursor, key)
                for key in ("watermark", "last_success", "error", "rejected")
            }
            if cursor
            else None,
            "jobs": [
                {
                    key: getattr(job, key)
                    for key in (
                        "service_id",
                        "scheduled_at",
                        "status",
                        "attempts",
                        "started_at",
                        "finished_at",
                        "evaluation_id",
                        "error",
                    )
                }
                for job in jobs
            ],
            "notifications": [
                {
                    "id": row.id,
                    "incident_id": row.aggregate_id,
                    "evaluation_id": row.correlation_id,
                    "severity": row.payload["severity"],
                    "condition": row.payload["condition"],
                    "evidence_ids": row.payload.get("evidence_ids", []),
                    "status": row.status,
                    "attempts": row.attempt_count,
                    "delivered_at": delivered_at,
                    "error": row.payload.get("delivery_error"),
                    "delivery_history": row.payload.get("delivery_history", []),
                }
                for row, delivered_at in deliveries
            ],
        }


class LocalInbox:
    def __init__(self, database: Database, clock: Clock) -> None:
        self.database, self.clock = database, clock

    async def publish(self, event: DomainEvent) -> None:
        async with self.database.session() as session, session.begin():
            await session.execute(
                insert(LocalNotification)
                .values(
                    id=event.id,
                    delivered_at=self.clock.now(),
                    payload=event.payload,
                )
                .on_conflict_do_nothing()
            )
