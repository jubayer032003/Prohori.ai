from datetime import datetime
from typing import Protocol

from prohori.domain.agent import ReasoningInput, ReasoningReply
from prohori.domain.attribution.investigation import Change, ChangeScope, Coverage
from prohori.domain.entities.models import (
    AuditEvent,
    DomainEvent,
    EvidenceGap,
    Incident,
    LogEvidence,
    MetricEvidence,
    TraceEvidence,
)
from prohori.domain.value_objects import ServiceId


class IncidentCommand(Protocol):
    async def handle(self, incident_id: str, command: str, actor: str) -> Incident: ...


class MetricsQuery(Protocol):
    async def query(
        self, service_id: ServiceId, start: datetime, end: datetime
    ) -> tuple[tuple[MetricEvidence, ...], tuple[EvidenceGap, ...]]: ...


class LogQuery(Protocol):
    async def query(
        self, service_id: ServiceId, start: datetime, end: datetime
    ) -> tuple[tuple[LogEvidence, ...], tuple[EvidenceGap, ...]]: ...


class TraceQuery(Protocol):
    async def query(
        self, service_id: ServiceId, start: datetime, end: datetime
    ) -> tuple[tuple[TraceEvidence, ...], tuple[EvidenceGap, ...]]: ...


class ChangeEvent(Protocol):
    async def list_changes(
        self, scope: ChangeScope, source: str
    ) -> tuple[tuple[Change, ...], Coverage]: ...


class Remediation(Protocol):
    async def enqueue(
        self, proposal_id: str, actor: str, dry_run: bool, key: str | None = None
    ) -> dict:
        """Resolve current durable authorization and queue an idempotent Saga."""
        ...


class Reasoning(Protocol):
    async def decide(self, request: ReasoningInput) -> ReasoningReply: ...

    def readiness(self) -> dict[str, str | None]: ...


class Notification(Protocol):
    async def publish(self, event: DomainEvent) -> None: ...


class AuditStore(Protocol):
    async def append(self, event: AuditEvent) -> None: ...

    async def history(self, entity_id: str) -> tuple[AuditEvent, ...]: ...


class Clock(Protocol):
    def now(self) -> datetime: ...
