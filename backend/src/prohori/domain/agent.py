from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from prohori.domain.value_objects import AutonomyLevel


class AgentState(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    WAITING_FOR_REVIEW = "waiting_for_review"
    PAUSED = "paused"
    COMPLETED = "completed"
    ABSTAINED = "abstained"
    EXHAUSTED = "budget_exhausted"
    DEGRADED = "degraded"
    CANCELLED = "cancelled"
    ESCALATED = "escalated"


LEVELS = tuple(AutonomyLevel)


def effective_level(
    requested: AutonomyLevel, current: AutonomyLevel, stopped: bool
) -> AutonomyLevel:
    if stopped:
        return AutonomyLevel.L0_OBSERVE
    return LEVELS[min(LEVELS.index(requested), LEVELS.index(current))]


@dataclass(frozen=True, slots=True)
class AgentLimits:
    steps: int = 16
    model_calls: int = 16
    tool_calls: int = 16
    per_tool: int = 3
    duplicates: int = 1
    errors: int = 4
    seconds: int = 180
    model_seconds: int = 15
    tool_seconds: int = 4
    context_bytes: int = 14_000
    input_units: int = 160_000
    output_tokens: int = 600
    output_total: int = 9_600
    result_limit: int = 12
    concurrent: int = 2
    review_seconds: int = 900
    context_tokens: int = 5_000
    total_tokens: int = 12_000


@dataclass(frozen=True, slots=True)
class ReasoningInput:
    session_id: str
    step: int
    autonomy: AutonomyLevel
    tools: tuple[dict[str, Any], ...]
    facts: dict[str, Any]
    results: tuple[dict[str, Any], ...]
    remaining: dict[str, int]
    truncated: bool
    output_tokens: int
    estimated_input_tokens: int = 0
    compaction: dict[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class ToolRequest:
    name: str
    arguments: dict[str, Any]
    call_id: str | None = None


@dataclass(frozen=True, slots=True)
class ReasoningReply:
    provider: str
    model: str | None
    status: str
    call: ToolRequest | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    reasoning_tokens: int | None = None
    rate_limit: dict[str, Any] | None = None
    retry_after_seconds: float | None = None
    error_detail: str | None = None


@dataclass(frozen=True, slots=True)
class ToolResult:
    state: str
    data: dict[str, Any]
    evidence_ids: tuple[str, ...] = ()
    outcome: AgentState = AgentState.RUNNING


@dataclass(frozen=True, slots=True)
class OperatorDecision:
    version: int
    action: str
    rationale: str
    actor: str
    key: str
    candidate_id: str | None = None
    dry_run: bool = False
