from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any

from prohori.domain.value_objects import (
    AutonomyLevel,
    IdempotencyKey,
    ServiceId,
    Severity,
    ensure_aware,
)


@dataclass(frozen=True, slots=True)
class Service:
    id: ServiceId
    name: str
    owning_team: str
    edge_path: bool
    critical_path: bool
    application_id: str | None = None
    logical_name: str | None = None
    environment: str | None = None


@dataclass(frozen=True, slots=True)
class ServiceDependency:
    upstream: ServiceId
    downstream: ServiceId
    route: str
    user_visible: bool


@dataclass(frozen=True, slots=True)
class MeshConfigurationObject:
    id: str
    kind: str
    name: str
    repository: str
    path: str
    service_id: ServiceId


@dataclass(frozen=True, slots=True)
class Observation:
    id: str
    service_id: ServiceId
    observed_at: datetime

    def __post_init__(self) -> None:
        object.__setattr__(self, "observed_at", ensure_aware(self.observed_at))


@dataclass(frozen=True, slots=True)
class RequestObservation(Observation):
    route: str
    outcome: str
    attempt_number: int
    is_canary: bool = False
    mesh_rejected: bool = False
    latency_ms: float | None = None


@dataclass(frozen=True, slots=True)
class MetricEvidence:
    id: str
    name: str
    labels: dict[str, str]
    window_start: datetime
    window_end: datetime
    value: float

    def __post_init__(self) -> None:
        object.__setattr__(self, "window_start", ensure_aware(self.window_start))
        object.__setattr__(self, "window_end", ensure_aware(self.window_end))


@dataclass(frozen=True, slots=True)
class LogEvidence:
    id: str
    service_id: ServiceId
    timestamp: datetime
    level: str
    message: str
    trace_id: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "timestamp", ensure_aware(self.timestamp))


@dataclass(frozen=True, slots=True)
class TraceEvidence:
    id: str
    trace_id: str
    span_id: str
    parent_span_id: str | None
    service_id: ServiceId
    span_kind: str
    status_code: int | None
    attributes: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ChangeEventRecord:
    id: str
    source: str
    object_id: str
    field: str
    previous_value: str | None
    current_value: str
    author: str
    occurred_at: datetime
    message: str
    merger: str | None = None
    synced_at: datetime | None = None
    change_record_id: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "occurred_at", ensure_aware(self.occurred_at))
        if self.synced_at is not None:
            object.__setattr__(self, "synced_at", ensure_aware(self.synced_at))


@dataclass(frozen=True, slots=True)
class SLOPolicy:
    service_id: ServiceId
    target: float
    window_days: int
    exclusions: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SLOEvaluation:
    policy: SLOPolicy
    window_start: datetime
    window_end: datetime
    good_requests: int
    total_requests: int
    excluded_requests: dict[str, int]
    indicator: float | None


@dataclass(frozen=True, slots=True)
class BurnRateEvaluation:
    tier: int
    long_window_minutes: int
    short_window_minutes: int
    threshold: float
    long_rate: float | None
    short_rate: float | None
    firing: bool


@dataclass(frozen=True, slots=True)
class ExclusionResult:
    rule: str
    removed: int
    indicator_without_rule: float | None
    explanation: str


@dataclass(frozen=True, slots=True)
class EvidenceReference:
    evidence_id: str
    evidence_type: str
    locator: str


@dataclass(frozen=True, slots=True)
class EvidenceGap:
    source: str
    reason: str
    retryable: bool


@dataclass(frozen=True, slots=True)
class CandidateCause:
    object_id: str
    field: str | None
    mechanism: str
    evidence: tuple[EvidenceReference, ...]
    ruled_out_reason: str | None = None


@dataclass(frozen=True, slots=True)
class Attribution:
    object_id: str
    field: str
    previous_value: str
    current_value: str
    change_event_id: str
    evidence: tuple[EvidenceReference, ...]
    ruled_out: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class BlastRadius:
    services: tuple[ServiceId, ...]
    routes: tuple[str, ...]
    user_visible_requests: int
    user_visible_error_rate: float
    internal_error_rate: float
    retry_amplification: float


class LadderLevel(StrEnum):
    RETRY = "retry_with_backoff"
    REFRESH = "refresh"
    CIRCUIT_BREAK = "circuit_break"
    FALLBACK = "fall_back"
    ROLLBACK = "roll_back"
    QUARANTINE = "quarantine"
    ESCALATE = "escalate"


class IdempotencyClass(StrEnum):
    IDEMPOTENT = "idempotent"
    NON_IDEMPOTENT = "non_idempotent"
    IRREVERSIBLE = "irreversible"


@dataclass(frozen=True, slots=True)
class RemediationAction:
    id: str
    action_type: str
    target: str
    ladder_level: LadderLevel
    idempotency: IdempotencyClass
    reversible: bool
    idempotency_key: IdempotencyKey
    arguments: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class RecoveryPlan:
    id: str
    incident_id: str
    actions: tuple[RemediationAction, ...]
    requires_approval: bool


@dataclass(frozen=True, slots=True)
class SafetyDecision:
    permitted: bool
    guard: str
    reason: str
    requires_approval: bool


@dataclass(frozen=True, slots=True)
class Approval:
    id: str
    action_id: str
    approved: bool
    actor: str
    role: str
    rationale: str
    decided_at: datetime

    def __post_init__(self) -> None:
        object.__setattr__(self, "decided_at", ensure_aware(self.decided_at))


@dataclass(frozen=True, slots=True)
class VerificationResult:
    cause_removed: bool
    symptom_resolved: bool
    hold_period_seconds: int
    evidence: tuple[EvidenceReference, ...]
    verified_at: datetime


@dataclass(frozen=True, slots=True)
class OperatorCorrection:
    id: str
    incident_id: str
    actor: str
    original: dict[str, Any]
    corrected: dict[str, Any]
    rationale: str
    corrected_at: datetime


@dataclass(frozen=True, slots=True)
class AgentTrajectoryStep:
    id: str
    incident_id: str
    sequence: int
    input_digest: str
    reasoning_summary: str
    tool: str | None
    arguments: dict[str, Any]
    result: dict[str, Any]
    guardrail_decisions: tuple[SafetyDecision, ...]
    duration_ms: int
    tokens: int


@dataclass(frozen=True, slots=True)
class AuditEvent:
    id: str
    event_type: str
    actor: str
    entity_id: str
    timestamp: datetime
    note: str
    before: dict[str, Any] | None = None
    after: dict[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class DomainEvent:
    id: str
    event_type: str
    aggregate_id: str
    aggregate_version: int
    occurred_at: datetime
    correlation_id: str
    causation_id: str | None
    payload: dict[str, Any]


@dataclass(slots=True)
class Incident:
    id: str
    summary: str
    severity: Severity
    status: "IncidentStatus"
    autonomy_level: AutonomyLevel = AutonomyLevel.L0_OBSERVE
    attribution: Attribution | None = None
    blast_radius: BlastRadius | None = None
    version: int = 0


from prohori.domain.lifecycle.incident import IncidentStatus  # noqa: E402
