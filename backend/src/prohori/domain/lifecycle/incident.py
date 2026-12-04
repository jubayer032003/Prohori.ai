from enum import StrEnum

from prohori.domain.exceptions import InvalidTransition


class IncidentStatus(StrEnum):
    DETECTED = "DETECTED"
    ATTRIBUTING = "ATTRIBUTING"
    ATTRIBUTED = "ATTRIBUTED"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    PLANNING = "PLANNING"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    EXECUTING = "EXECUTING"
    VERIFYING = "VERIFYING"
    RESOLVED = "RESOLVED"
    ESCALATED = "ESCALATED"


_ALLOWED: dict[IncidentStatus, frozenset[IncidentStatus]] = {
    IncidentStatus.DETECTED: frozenset({IncidentStatus.ATTRIBUTING}),
    IncidentStatus.ATTRIBUTING: frozenset({IncidentStatus.ATTRIBUTED, IncidentStatus.NEEDS_REVIEW}),
    IncidentStatus.ATTRIBUTED: frozenset({IncidentStatus.PLANNING}),
    IncidentStatus.NEEDS_REVIEW: frozenset({IncidentStatus.ATTRIBUTING}),
    IncidentStatus.PLANNING: frozenset(
        {
            IncidentStatus.AWAITING_APPROVAL,
            IncidentStatus.EXECUTING,
            IncidentStatus.ESCALATED,
        }
    ),
    IncidentStatus.AWAITING_APPROVAL: frozenset(
        {IncidentStatus.EXECUTING, IncidentStatus.NEEDS_REVIEW}
    ),
    IncidentStatus.EXECUTING: frozenset({IncidentStatus.VERIFYING, IncidentStatus.ESCALATED}),
    IncidentStatus.VERIFYING: frozenset(
        {IncidentStatus.RESOLVED, IncidentStatus.PLANNING, IncidentStatus.ESCALATED}
    ),
    IncidentStatus.RESOLVED: frozenset({IncidentStatus.ATTRIBUTING}),
    IncidentStatus.ESCALATED: frozenset({IncidentStatus.PLANNING}),
}


def transition(
    current: IncidentStatus,
    target: IncidentStatus,
    *,
    verification_recorded: bool = False,
    closure_recorded: bool = False,
    reopen_reason: str | None = None,
) -> IncidentStatus:
    if target not in _ALLOWED[current]:
        raise InvalidTransition(f"Cannot transition incident from {current} to {target}")
    if target is IncidentStatus.RESOLVED and not (verification_recorded and closure_recorded):
        raise InvalidTransition("Resolution requires recorded verification and human closure")
    if (
        current is IncidentStatus.RESOLVED
        and target is IncidentStatus.ATTRIBUTING
        and not reopen_reason
    ):
        raise InvalidTransition("Reopening a resolved incident requires a reason")
    return target
