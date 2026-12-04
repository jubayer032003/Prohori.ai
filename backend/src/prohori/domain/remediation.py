from copy import deepcopy
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from prohori.domain.safety.authorization import AuthorizedRemediation


def restore_fields(configuration: dict, action: AuthorizedRemediation) -> dict:
    """Restore only the exact values and paths verified by the authorization."""
    result = deepcopy(configuration)
    paths = set()
    for edit in action.fields:
        path = tuple(edit["path"])
        if not path or path in paths or edit["operation"] != "modified":
            raise ValueError("invalid_authorized_path")
        paths.add(path)
        current = result
        for segment in path[:-1]:
            current = current.get(segment) if isinstance(current, dict) else None
        if (
            not isinstance(current, dict)
            or path[-1] not in current
            or type(current[path[-1]]) is not type(edit["after"])
            or current[path[-1]] != edit["after"]
        ):
            raise ValueError("expected_current_value_changed")
        current[path[-1]] = deepcopy(edit["before"])
    return result


@dataclass(frozen=True, slots=True)
class RecoveryDecision:
    status: str
    cause_removed: bool
    symptoms_resolved: bool | None
    evidence_ids: tuple[str, ...]
    sustaining_mechanism: str | None = None


def assess_recovery(cause_removed: bool, evaluation: dict, hold_seconds: int) -> RecoveryDecision:
    window = evaluation.get("window", {})
    evidence = tuple(evaluation.get("evidence_ids", ())[:100])
    if not cause_removed:
        return RecoveryDecision("cause_not_removed", False, None, evidence)
    if (
        window.get("state") != "valid"
        or not window.get("complete")
        or not window.get("eligible")
        or window.get("coverage_seconds", 0) < hold_seconds
        or not evidence
    ):
        return RecoveryDecision("insufficient_evidence", True, None, evidence)
    try:
        sli = Decimal(str(window["sli"]))
        objective = Decimal(str(evaluation["objective"]))
        healthy = sli.is_finite() and objective.is_finite() and sli >= objective
    except (KeyError, InvalidOperation):
        return RecoveryDecision("insufficient_evidence", True, None, evidence)
    latency = evaluation.get("latency", {})
    if latency.get("violated") is None or latency.get("missing"):
        return RecoveryDecision("insufficient_evidence", True, None, evidence)
    unhealthy = not healthy or latency["violated"] or evaluation.get("detection") is not None
    if unhealthy:
        impact = evaluation.get("impact", {})
        sustaining = "retry_amplification" if impact.get("retry_attempts", 0) > 0 else None
        return RecoveryDecision("cause_removed_symptoms_persist", True, False, evidence, sustaining)
    return RecoveryDecision("verified_recovery", True, True, evidence)
