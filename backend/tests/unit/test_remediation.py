from dataclasses import replace

import pytest

from prohori.domain.remediation import assess_recovery, restore_fields
from prohori.domain.safety.authorization import AuthorizedRemediation


def test_restore_uses_exact_types_and_preserves_unrelated_configuration():
    action = AuthorizedRemediation(
        "proposal",
        "digest",
        "incident",
        1,
        "policy",
        1,
        "revision",
        {},
        [{"path": ["spec", "limit"], "operation": "modified", "before": 20, "after": 2}],
        "approval",
        "expiry",
        "key",
        "verify",
        "compensate",
        "postgres-simulated",
    )
    initial = {"spec": {"limit": 2, "other": {"keep": True}}}
    restored = restore_fields(initial, action)
    assert restored == {"spec": {"limit": 20, "other": {"keep": True}}}
    assert initial["spec"]["limit"] == 2
    for value in (20, "2", True):
        with pytest.raises(ValueError, match="expected_current_value_changed"):
            restore_fields({"spec": {"limit": value}}, action)
    with pytest.raises(ValueError, match="invalid_authorized_path"):
        restore_fields(initial, replace(action, fields=action.fields * 2))


@pytest.mark.parametrize(
    ("actual", "latency", "available", "expected"),
    [
        ("1", False, True, "verified_recovery"),
        ("1", True, True, "cause_removed_symptoms_persist"),
        ("0.98", False, True, "cause_removed_symptoms_persist"),
        ("1", False, False, "insufficient_evidence"),
    ],
)
def test_recovery_requires_hold_complete_traffic_latency_and_evidence(
    actual, latency, available, expected
):
    result = assess_recovery(
        True,
        {
            "window": {
                "state": "valid",
                "complete": True,
                "eligible": 30,
                "coverage_seconds": 300 if available else 299,
                "sli": actual,
            },
            "objective": "0.999",
            "evidence_ids": ["observed"],
            "latency": {"violated": latency, "missing": 0},
            "impact": {"retry_attempts": 15},
        },
        300,
    )
    assert result.status == expected
    if expected == "cause_removed_symptoms_persist":
        assert result.sustaining_mechanism == "retry_amplification" and not result.symptoms_resolved
