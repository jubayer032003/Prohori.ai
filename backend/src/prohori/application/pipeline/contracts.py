from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any, Protocol

from prohori.domain.entities.models import DomainEvent, EvidenceReference


class PipelineStage(StrEnum):
    COLLECT = "collect"
    OBSERVE = "observe"
    CORRELATE = "correlate"
    ATTRIBUTE = "attribute"
    DECIDE = "decide"
    REMEDIATE = "remediate"
    VERIFY = "verify"
    LEARN = "learn"


class StageStatus(StrEnum):
    SUCCEEDED = "succeeded"
    EARLY_TERMINATION = "early_termination"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    HUMAN_REVIEW_REQUIRED = "human_review_required"
    RETRYABLE_FAILURE = "retryable_infrastructure_failure"
    TERMINAL_FAILURE = "terminal_failure"


@dataclass(frozen=True, slots=True)
class StageContext:
    incident_id: str
    run_id: str
    sequence: int
    started_at: datetime
    correlation_id: str
    causation_id: str | None = None
    resume_token: str | None = None


@dataclass(frozen=True, slots=True)
class ProcessingMetadata:
    stage: PipelineStage
    attempt: int
    duration_ms: int
    adapter: str
    completed_at: datetime


@dataclass(frozen=True, slots=True)
class StageResult:
    status: StageStatus
    reason: str
    output: dict[str, Any] | None
    evidence: tuple[EvidenceReference, ...] = ()
    events: tuple[DomainEvent, ...] = ()
    metadata: ProcessingMetadata | None = None
    gaps: tuple[str, ...] = ()


class StageHandler(Protocol):
    async def execute(self, context: StageContext, payload: dict[str, Any]) -> StageResult: ...
