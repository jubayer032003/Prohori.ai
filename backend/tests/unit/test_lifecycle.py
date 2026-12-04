import pytest

from prohori.domain.exceptions import InvalidTransition
from prohori.domain.lifecycle import IncidentStatus, transition


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (IncidentStatus.DETECTED, IncidentStatus.ATTRIBUTING),
        (IncidentStatus.ATTRIBUTING, IncidentStatus.ATTRIBUTED),
        (IncidentStatus.ATTRIBUTING, IncidentStatus.NEEDS_REVIEW),
        (IncidentStatus.ATTRIBUTED, IncidentStatus.PLANNING),
        (IncidentStatus.PLANNING, IncidentStatus.AWAITING_APPROVAL),
        (IncidentStatus.AWAITING_APPROVAL, IncidentStatus.EXECUTING),
        (IncidentStatus.EXECUTING, IncidentStatus.VERIFYING),
        (IncidentStatus.VERIFYING, IncidentStatus.PLANNING),
        (IncidentStatus.ESCALATED, IncidentStatus.PLANNING),
    ],
)
def test_valid_transitions(current: IncidentStatus, target: IncidentStatus) -> None:
    assert transition(current, target) is target


def test_invalid_transition_is_rejected_centrally() -> None:
    with pytest.raises(InvalidTransition, match="Cannot transition"):
        transition(IncidentStatus.DETECTED, IncidentStatus.RESOLVED)


def test_resolution_requires_verification_and_human_closure() -> None:
    with pytest.raises(InvalidTransition, match="verification and human closure"):
        transition(IncidentStatus.VERIFYING, IncidentStatus.RESOLVED)
    assert (
        transition(
            IncidentStatus.VERIFYING,
            IncidentStatus.RESOLVED,
            verification_recorded=True,
            closure_recorded=True,
        )
        is IncidentStatus.RESOLVED
    )


def test_reopen_preserves_explicit_reason() -> None:
    with pytest.raises(InvalidTransition, match="requires a reason"):
        transition(IncidentStatus.RESOLVED, IncidentStatus.ATTRIBUTING)
    assert (
        transition(
            IncidentStatus.RESOLVED,
            IncidentStatus.ATTRIBUTING,
            reopen_reason="Indicator regressed during hold",
        )
        is IncidentStatus.ATTRIBUTING
    )
