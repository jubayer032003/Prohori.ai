from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from prohori.domain.safety.authorization import Outcome, SafetyInput, evaluate

NOW = datetime(2026, 12, 4, tzinfo=UTC)
TARGET = {
    "kind": "DestinationRule",
    "namespace": "payments",
    "name": "ledger-service",
    "service": "ledger-service",
}
PATH = ["spec", "trafficPolicy", "connectionPool", "tcp", "maxConnections"]
FIELD = {"path": PATH, "before": 200, "after": 20, "operation": "modified"}
SNAPSHOT = {
    "target": TARGET,
    "revision": "rev-2",
    "fields": {".".join(PATH): 20},
    "observed_at": NOW,
    "changed_at": NOW - timedelta(hours=1),
    "actor_type": "automation",
    "emergency": False,
    "owner": "gitops",
    "source": "git",
    "drift": False,
    "reconciling": False,
    "sync_allowed": True,
    "scope": ["ledger-service"],
}
REQUEST = SafetyInput(
    True,
    "restore_prior_fields",
    TARGET,
    [FIELD],
    SNAPSHOT,
    "rev-2",
    True,
    False,
    "L2",
    False,
    True,
    NOW,
    timedelta(minutes=30),
    timedelta(minutes=2),
)


def test_official_order_and_authorized_baseline():
    result = evaluate(REQUEST)
    assert [item.id for item in result[-8:]] == [
        "human_recency",
        "emergency",
        "self_heal_ownership",
        "sync_window",
        "idempotency",
        "blast_radius",
        "autonomy",
        "approval",
    ]
    assert {item.outcome for item in result} == {Outcome.PASS}


@pytest.mark.parametrize(
    ("values", "guard", "expected"),
    [
        ({"change_message": "EMERGENCY-7 restore fallback"}, "emergency", Outcome.BLOCK),
        ({"emergency": None}, "emergency", Outcome.UNKNOWN),
        (
            {"actor_type": "human", "changed_at": NOW - timedelta(minutes=29)},
            "human_recency",
            Outcome.REVIEW,
        ),
        (
            {"actor_type": "human", "changed_at": NOW - timedelta(minutes=30)},
            "human_recency",
            Outcome.PASS,
        ),
        ({"source": "live_patch"}, "self_heal_ownership", Outcome.BLOCK),
        ({"reconciling": True}, "sync_window", Outcome.BLOCK),
        ({"revision": "rev-3"}, "freshness", Outcome.BLOCK),
        ({"scope": ["ledger-service", "fx-rates-cache"]}, "blast_radius", Outcome.UNKNOWN),
        ({"target": TARGET | {"name": "ledger-service-canary"}}, "freshness", Outcome.BLOCK),
    ],
)
def test_independent_guards(values, guard, expected):
    result = {
        item.id: item.outcome for item in evaluate(replace(REQUEST, snapshot=SNAPSHOT | values))
    }
    assert result[guard] == expected


def test_evidence_stop_and_approval_fail_closed_independently():
    result = {
        item.id: item.outcome
        for item in evaluate(replace(REQUEST, evidence=False, stopped=True, approval=False))
    }
    assert result["evidence_integrity"] == result["autonomy"] == Outcome.BLOCK
    assert result["approval"] == Outcome.REVIEW
