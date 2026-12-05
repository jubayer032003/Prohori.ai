import asyncio
from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol

from prohori.application.reliability import ReliabilityService
from prohori.application.tracing import trace_span
from prohori.domain.entities.models import DomainEvent
from prohori.domain.ports.contracts import Clock, Notification


@dataclass(frozen=True, slots=True)
class AcquiredObservation:
    identity: str
    service: str
    kind: str
    occurred_at: datetime
    received_ns: str
    attributes: dict
    raw: str


@dataclass(frozen=True, slots=True)
class Scan:
    observations: tuple[AcquiredObservation, ...]
    rejected: int


class ObservationSource(Protocol):
    async def scan(self, start: datetime, end: datetime) -> Scan: ...


class IngestionBatch(Protocol):
    watermark: datetime

    async def accept(self, scan: Scan, end: datetime, now: datetime) -> None: ...
    def fail(self, reason: str) -> None: ...


@dataclass(frozen=True, slots=True)
class ScheduledEvaluation:
    service: str
    scheduled_at: datetime
    token: str
    options: dict


class MonitoringStore(Protocol):
    def ingestion(
        self, initial: datetime
    ) -> AbstractAsyncContextManager[IngestionBatch | None]: ...
    async def enqueue(
        self, services: tuple[str, ...], boundary: datetime, now: datetime, interval: timedelta
    ) -> None: ...
    async def claim(self, now: datetime) -> ScheduledEvaluation | None: ...
    async def finish(
        self, job: ScheduledEvaluation, now: datetime, identity: str | None, error: str | None
    ) -> None: ...
    def delivery(self, now: datetime) -> AbstractAsyncContextManager["Delivery | None"]: ...
    async def status(self) -> dict: ...


class Delivery(Protocol):
    event: DomainEvent

    def complete(self, error: str | None) -> None: ...


class Monitor:
    def __init__(
        self,
        store: MonitoringStore,
        source: ObservationSource,
        notifier: Notification,
        reliability: ReliabilityService,
        clock: Clock,
        services: list[str],
        interval: timedelta,
        lateness: timedelta,
        ingest: bool,
        dynamic_services: Callable[[], Awaitable[list[str]]] | None = None,
    ) -> None:
        self.store = store
        self.source = source
        self.notifier = notifier
        self.reliability = reliability
        self.clock = clock
        self.services = tuple(dict.fromkeys(services))
        self.interval = interval
        self.lateness = lateness
        self.ingest = ingest
        self.dynamic_services = dynamic_services

    async def acquire(self) -> None:
        now = self.clock.now()
        cutoff = now - timedelta(seconds=2)
        async with self.store.ingestion(cutoff - timedelta(minutes=2)) as batch:
            if batch is None or batch.watermark >= cutoff:
                return
            end = min(cutoff, batch.watermark + timedelta(minutes=2))
            with trace_span(
                "pipeline.collect",
                attributes={
                    "prohori.stage": "collect",
                    "prohori.provenance": "live",
                },
            ) as span:
                try:
                    scan = await self.source.scan(batch.watermark - self.lateness, end)
                except Exception as exc:
                    batch.fail(type(exc).__name__)
                    span.finish("unavailable", error=True, reason=type(exc).__name__)
                    return
                await batch.accept(scan, end, now)
                span.set(**{"prohori.evidence_count": len(scan.observations)})

    async def evaluate(self) -> None:
        now = self.clock.now()
        width = self.interval.total_seconds()
        boundary = datetime.fromtimestamp(
            (now - self.lateness).timestamp() // width * width, tz=now.tzinfo
        )
        extra = await self.dynamic_services() if self.dynamic_services else []
        services = tuple(dict.fromkeys([*self.services, *extra]))
        if services:
            await self.store.enqueue(services, boundary, now, self.interval)
        job = await self.store.claim(now)
        if job is None:
            return
        try:
            async with asyncio.timeout(60):
                result = await self.reliability.evaluate(
                    job.service,
                    end=job.scheduled_at,
                    dry_run=False,
                    scheduled=True,
                    **self.reliability.decode_options(job.options),
                )
        except Exception as exc:
            await self.store.finish(job, self.clock.now(), None, type(exc).__name__)
        else:
            await self.store.finish(job, self.clock.now(), result["id"], None)

    async def notify(self) -> None:
        async with self.store.delivery(self.clock.now()) as delivery:
            if delivery is None:
                return
            try:
                async with asyncio.timeout(10):
                    await self.notifier.publish(delivery.event)
            except Exception as exc:
                delivery.complete(type(exc).__name__)
            else:
                delivery.complete(None)
