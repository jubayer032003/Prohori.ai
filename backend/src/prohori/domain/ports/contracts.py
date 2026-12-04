from datetime import datetime
from typing import Protocol

from prohori.domain.attribution.investigation import Change, ChangeScope, Coverage
from prohori.domain.entities.models import (
    Attribution,
    AuditEvent,
    DomainEvent,
    EvidenceGap,
    Incident,
    LogEvidence,
    MetricEvidence,
    RecoveryPlan,
    RemediationAction,
    SafetyDecision,
    TraceEvidence,
)
from prohori.domain.value_objects import IdempotencyKey, ServiceId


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
    async def dry_run(self, action: RemediationAction) -> SafetyDecision: ...

    async def execute(
        self, action: RemediationAction, idempotency_key: IdempotencyKey
    ) -> DomainEvent: ...

    async def undo(self, action: RemediationAction) -> DomainEvent: ...


class Reasoning(Protocol):
    async def propose_attribution(
        self, incident: Incident, evidence_ids: tuple[str, ...]
    ) -> Attribution | EvidenceGap: ...

    async def propose_plan(self, incident: Incident) -> RecoveryPlan | EvidenceGap: ...


class Notification(Protocol):
    async def publish(self, event: DomainEvent) -> None: ...


class AuditStore(Protocol):
    async def append(self, event: AuditEvent) -> None: ...

    async def history(self, entity_id: str) -> tuple[AuditEvent, ...]: ...


class Clock(Protocol):
    def now(self) -> datetime: ...
