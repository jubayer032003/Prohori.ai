"""Independent specification-derived variant tests covering DEFER-003/005/007/008/011/013."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from fractions import Fraction

import pytest

from prohori.adapters.change_history import decode_change
from prohori.domain.alert_grouping import ConfirmedAlert, group_confirmed_alerts
from prohori.domain.attribution.investigation import (
    FieldChange,
    ObjectIdentity,
    Signal,
    configuration_diff,
    correlate,
    rank,
)
from prohori.domain.exceptions import InvalidTransition
from prohori.domain.lifecycle.incident import IncidentStatus, transition
from prohori.domain.remediation import assess_recovery, restore_fields
from prohori.domain.safety.authorization import (
    AuthorizedRemediation,
    Outcome,
    SafetyInput,
    evaluate,
)
from prohori.domain.slo.counters import (
    CounterSample,
    RequestCounterSample,
    evaluate_counters,
    increments,
)
from prohori.domain.slo.detection import detect
from prohori.domain.slo.evaluator import Attempt, Coverage, Evaluator
from prohori.domain.slo.policy import BurnRateTier, LowTrafficPolicy, SLOConfiguration

BASE = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)


def _policy(minimum: int = 100) -> SLOConfiguration:
    return SLOConfiguration(
        target=0.999,
        error_budget_window_days=30,
        tiers=(
            BurnRateTier(1, 60, 5, 14.4),
            BurnRateTier(2, 360, 30, 6.0),
            BurnRateTier(3, 1_440, 120, 3.0),
            BurnRateTier(4, 4_320, 360, 1.0),
        ),
        exclusions=("active_canary_route", "local_rate_limit", "retry_deduplication"),
        low_traffic=LowTrafficPolicy(minimum_requests=minimum, no_data_is_alert=True),
    )


def _eval(
    attempts: list[Attempt],
    coverage: list[Coverage],
    *,
    edge: bool = True,
    minimum: int = 100,
    minutes: int = 60,
    end: datetime = BASE,
    latency_ms: Decimal = Decimal("250"),
    latency_target: Fraction = Fraction(99, 100),
    merchant_min: int = 100,
) -> dict:
    return Evaluator(
        attempts,
        coverage,
        _policy(minimum),
        edge=edge,
        latency_ms=latency_ms,
        latency_target=latency_target,
        merchant_minimum=merchant_min,
    ).evaluate(
        end,
        minutes,
        method="occurrences",
        slice_minutes=60,
        slice_target=Fraction(999, 1000),
    )


def test_scenario_a_5m_vs_1h_burn_window_and_diff_oracle() -> None:
    """Short 5m degradation alone cannot establish 1h Tier-1 burn; complete 1h+5m triggers."""
    short_end = BASE
    # Only 5 minutes of degraded attempts + 5m coverage -> 1h long window is incomplete
    attempts_5m = [
        Attempt(
            "ctx",
            "payments-api",
            "/v1/pay",
            f"r-{i}",
            1,
            short_end - timedelta(seconds=(i % 240) + 1),
            failed=(i < 120),
            evidence=f"ev-{i}",
            final=True,
            duration_ms=Decimal("80"),
        )
        for i in range(400)
    ]
    res_5m = _eval(attempts_5m, [Coverage(short_end - timedelta(minutes=5), short_end, "cov-5m")])
    assert res_5m["tiers"][0]["short_exceeds"] is True
    assert res_5m["tiers"][0]["long_exceeds"] is None
    assert res_5m["tiers"][0]["triggered"] is None
    assert res_5m["tiers"][0]["decision"] == "undetermined"

    # Full 60m coverage with sustained errors -> 1h Tier-1 triggers with exact burn math
    res_1h = _eval(attempts_5m, [Coverage(short_end - timedelta(hours=1), short_end, "cov-1h")])
    expected_error = Fraction(120, 400)
    expected_burn = expected_error / Fraction(1, 1000)
    assert res_1h["window"]["burn"] == expected_burn
    assert res_1h["tiers"][0]["triggered"] is True
    assert detect(res_1h, no_data_is_alert=True).condition == "availability_burn"

    diffs = configuration_diff(
        {
            "spec": {
                "trafficPolicy": {
                    "connectionPool": {
                        "tcp": {"maxConnections": 200},
                        "http": {"http1MaxPendingRequests": 100},
                    }
                }
            }
        },
        {
            "spec": {
                "trafficPolicy": {
                    "connectionPool": {
                        "tcp": {"maxConnections": 20},
                        "http": {"http1MaxPendingRequests": 10},
                    }
                }
            }
        },
    )
    assert {(d.path[-1], d.before, d.after) for d in diffs} == {
        ("maxConnections", 200, 20),
        ("http1MaxPendingRequests", 100, 10),
    }


def test_scenario_b_exact_corrected_canary_arithmetic() -> None:
    """4,242 canary fail + 18 stable fail / 25,758 stable eligible / 30,000 raw."""
    start = BASE - timedelta(minutes=60)
    attempts: list[Attempt] = []
    idx = 0
    # 4,242 failed canary requests (explicitly canary-tagged)
    for c in range(4242):
        at = start + timedelta(seconds=10 + (c % 3500))
        attempts.append(
            Attempt(
                "canary",
                "checkout-api",
                "/v2/canary",
                f"can-{c}",
                1,
                at,
                True,
                f"ev-c-{idx}",
                canary=True,
                final=True,
                duration_ms=Decimal("50"),
            )
        )
        idx += 1
    # 25,758 stable requests: 18 failed, 25,740 healthy
    for s in range(25758):
        at = start + timedelta(seconds=10 + (s % 3500))
        attempts.append(
            Attempt(
                "stable",
                "checkout-api",
                "/v1/checkout",
                f"stb-{s}",
                1,
                at,
                s < 18,
                f"ev-s-{idx}",
                canary=False,
                final=True,
                duration_ms=Decimal("50"),
            )
        )
        idx += 1

    res = _eval(attempts, [Coverage(start, BASE, "cov-full")], end=BASE)
    assert res["attempts"] == 30_000
    assert res["raw_sli"] == 1 - Fraction(4260, 30_000)
    assert res["window"]["eligible"] == 25_758
    assert res["window"]["failed"] == 18
    assert res["window"]["sli"] == Fraction(25_740, 25_758)
    assert res["window"]["burn"] == Fraction(18, 25_758) / Fraction(1, 1000)
    assert round(float(res["window"]["burn"]), 3) == 0.699
    assert res["tiers"][0]["triggered"] is False
    canary_excl = next(e for e in res["exclusions"] if e["rule"] == "active_canary_route")
    assert canary_excl["observations"] == 4242
    det = detect(res, no_data_is_alert=True)
    assert det is not None and det.condition == "canary_degradation"


def test_scenario_c_policy_gated_shedding_vs_unprotected_429() -> None:
    """Shed=True excludes intentional RL shedding; arbitrary failed 429 without shed=True counts."""
    start = BASE - timedelta(minutes=60)
    attempts = [
        Attempt(
            "ctx",
            "gateway-edge",
            "/v1/pay",
            f"ok-{i}",
            1,
            start + timedelta(seconds=i + 1),
            False,
            f"ok-{i}",
            final=True,
            duration_ms=Decimal("20"),
            status=200,
        )
        for i in range(210)
    ] + [
        Attempt(
            "ctx",
            "gateway-edge",
            "/v1/pay",
            f"shed-{i}",
            1,
            start + timedelta(seconds=300 + i),
            True,
            f"shed-{i}",
            shed=True,
            final=True,
            duration_ms=Decimal("5"),
            status=429,
        )
        for i in range(90)
    ]
    res_shed = _eval(attempts, [Coverage(start, BASE, "cov-c")], end=BASE)
    assert res_shed["window"]["eligible"] == 210
    assert res_shed["window"]["failed"] == 0
    assert detect(res_shed, no_data_is_alert=True) is None

    # Arbitrary application 429s (shed=False) spanning recent 5m+1h window must NOT be auto-excluded
    arbitrary_429 = [
        Attempt(
            "ctx",
            "gateway-edge",
            "/v1/pay",
            f"ok-{i}",
            1,
            BASE - timedelta(seconds=(i % 240) + 1),
            False,
            f"ok-{i}",
            final=True,
            duration_ms=Decimal("20"),
            status=200,
        )
        for i in range(210)
    ] + [
        Attempt(
            "ctx",
            "gateway-edge",
            "/v1/pay",
            f"app429-{i}",
            1,
            BASE - timedelta(seconds=(i % 240) + 1),
            True,
            f"app429-{i}",
            shed=False,
            final=True,
            duration_ms=Decimal("5"),
            status=429,
        )
        for i in range(90)
    ]
    res_arb = _eval(arbitrary_429, [Coverage(start, BASE, "cov-c2")], end=BASE)
    assert res_arb["window"]["eligible"] == 300
    assert res_arb["window"]["failed"] == 90
    assert detect(res_arb, no_data_is_alert=True).condition == "availability_burn"


def test_scenario_d_exact_retry_amplification_arithmetic() -> None:
    """30,000 logical requests (1,200 failed x 3 attempts) + 28,800 healthy = 32,400 attempts."""
    start = BASE - timedelta(minutes=60)
    attempts: list[Attempt] = []
    for i in range(28_800):
        attempts.append(
            Attempt(
                "ctx",
                "payments-api",
                "/charge",
                f"ok-{i}",
                1,
                start + timedelta(seconds=10 + (i % 3500)),
                False,
                f"ev-ok-{i}",
                final=True,
                duration_ms=Decimal("25"),
            )
        )
    for i in range(1_200):
        base_t = start + timedelta(seconds=20 + (i % 3400))
        for num in (1, 2, 3):
            attempts.append(
                Attempt(
                    "ctx",
                    "payments-api",
                    "/charge",
                    f"fail-{i}",
                    num,
                    base_t + timedelta(milliseconds=num * 10),
                    True,
                    f"ev-f-{i}-{num}",
                    final=(num == 3),
                    duration_ms=Decimal("40"),
                )
            )
    res = _eval(attempts, [Coverage(start, BASE, "cov-d")], end=BASE)
    assert res["attempts"] == 32_400
    assert res["logical_requests"] == 30_000
    assert res["window"]["eligible"] == 30_000
    assert res["window"]["failed"] == 1_200
    assert res["impact"]["internal_error_rate"] == Fraction(3_600, 32_400)
    assert res["impact"]["user_error_rate"] == Fraction(1_200, 30_000)
    assert res["impact"]["attempts_per_failed_request"] == Fraction(3, 1)
    assert res["impact"]["load_amplification"] == Fraction(32_400, 30_000)


def test_scenario_e_n_localized_replica_unknown_coverage_and_gray_latency() -> None:
    """Localized pod + explicit unknown uncovered pod; 100% availability with p99 violation."""
    start = BASE - timedelta(minutes=60)
    attempts = [
        Attempt(
            "ctx",
            "payments-api",
            "/pay" if i < 150 else "/status",
            f"r-{i}",
            1,
            start + timedelta(seconds=10 + i),
            False,
            f"ev-{i}",
            final=True,
            merchant="m-gold" if i < 120 else "m-silver",
            pod="pod-0" if i % 2 == 0 else "pod-1",
            duration_ms=Decimal("450") if i < 150 else Decimal("25"),
        )
        for i in range(200)
    ]
    # Add uncovered pod-2 attempt and covered pod-0/pod-1
    cov = [
        Coverage(start, BASE, "cov-svc"),
        Coverage(start, BASE, "cov-p0", pod="pod-0"),
        Coverage(start, BASE, "cov-p1", pod="pod-1"),
    ]
    res = _eval(
        attempts, cov, end=BASE, latency_ms=Decimal("200"), latency_target=Fraction(95, 100)
    )
    assert res["window"]["sli"] == Fraction(1, 1)
    assert res["latency"]["violated"] is True
    assert res["latency"]["p99"] == Decimal("450")
    assert detect(res, no_data_is_alert=True).condition == "latency_objective"

    # Uncovered pod remains "unknown" while single failed pod isolates to localized_pod_failure
    attempts_pod = [
        Attempt(
            "c",
            "s",
            "/r",
            "a0",
            1,
            start + timedelta(seconds=5),
            True,
            "e0",
            final=True,
            pod="pod-0",
        ),
        Attempt(
            "c",
            "s",
            "/r",
            "a1",
            1,
            start + timedelta(seconds=6),
            False,
            "e1",
            final=True,
            pod="pod-1",
        ),
        Attempt(
            "c",
            "s",
            "/r",
            "a2",
            1,
            start + timedelta(seconds=7),
            False,
            "e2",
            final=True,
            pod="pod-2",
        ),
    ]
    res_pod = _eval(attempts_pod, cov, end=BASE, minimum=100)
    states = {r["id"]: r["state"] for r in res_pod["impact"]["replicas"]}
    assert states == {"pod-0": "affected", "pod-1": "healthy", "pod-2": "unknown"}


def test_attribution_reporter_mechanism_and_4source_variants() -> None:
    """Verify UH, UT, k8s_audit RL, ambient waypoint exclusion, and delayed non-Git changes."""
    now = BASE
    # 504 UT VirtualService timeout reduction with author != merger != actor
    obj_vs = {
        "kind": "VirtualService",
        "namespace": "pay",
        "name": "vs-ledger",
        "service": "ledger-svc",
    }
    chg_vs = decode_change(
        {
            "id": "chg-vs",
            "object": obj_vs,
            "before": {"spec": {"http": [{"timeout": "2s"}]}},
            "after": {"spec": {"http": [{"timeout": "200ms"}]}},
            "author": "alice",
            "merger": "bob",
            "actor": "argo",
            "effective_at": (now - timedelta(hours=2)).isoformat(),
        },
        "gitops",
        "gitops://vs",
        "specification-derived",
    )
    innocent = decode_change(
        {
            "id": "chg-app",
            "object": {
                "kind": "Deployment",
                "namespace": "pay",
                "name": "app",
                "service": "payments-api",
            },
            "before": {"spec": {"replicas": 2}},
            "after": {"spec": {"replicas": 4}},
            "effective_at": (now - timedelta(minutes=1)).isoformat(),
        },
        "git",
        "git://app",
        "specification-derived",
    )
    sigs_ut = (
        Signal(
            "m1",
            "metric",
            "p",
            "m1",
            "synthetic",
            "payments-api",
            now,
            {
                "name": "upstream_rq_timeout",
                "value": 9,
                "upstream_service": "ledger-svc",
                "request_id": "ru1",
            },
        ),
        Signal(
            "l1",
            "log",
            "l",
            "l1",
            "synthetic",
            "payments-api",
            now,
            {
                "status_code": 504,
                "response_flags": "UT",
                "reporter": "source",
                "upstream_service": "ledger-svc",
                "request_id": "ru1",
                "trace_id": "tu1",
                "object_kind": "VirtualService",
                "object_namespace": "pay",
                "object_name": "vs-ledger",
            },
        ),
        Signal(
            "t1",
            "trace",
            "t",
            "t1",
            "synthetic",
            "payments-api",
            now,
            {
                "trace_id": "tu1",
                "span_id": "su1",
                "span_kind": "CLIENT",
                "upstream_service": "ledger-svc",
            },
        ),
    )
    dec_ut = rank(sigs_ut, (innocent, chg_vs), correlate(sigs_ut), history_complete=True, limit=10)
    assert dec_ut.proposal is not None
    assert dec_ut.candidates[0].change_id == "chg-vs"
    assert chg_vs.metadata["author"] == "alice" and chg_vs.metadata["merger"] == "bob"

    # Ambient waypoint reporter must NOT masquerade as direct caller source classification
    sigs_wp = (
        Signal(
            "mw",
            "metric",
            "p",
            "mw",
            "synthetic",
            "payments-api",
            now,
            {
                "name": "upstream_rq_pending_overflow",
                "value": 4,
                "upstream_service": "ledger-svc",
                "request_id": "rw1",
            },
        ),
        Signal(
            "lw",
            "log",
            "l",
            "lw",
            "synthetic",
            "payments-api",
            now,
            {
                "status_code": 503,
                "response_flags": "UO",
                "reporter": "waypoint",
                "upstream_service": "ledger-svc",
                "request_id": "rw1",
                "trace_id": "tw1",
            },
        ),
        Signal(
            "tw",
            "trace",
            "t",
            "tw",
            "synthetic",
            "payments-api",
            now,
            {"trace_id": "tw1", "span_id": "sw1", "span_kind": "CLIENT"},
        ),
    )
    dec_wp = rank(sigs_wp, (innocent,), correlate(sigs_wp), history_complete=True, limit=10)
    assert dec_wp.proposal is None

    # 429 RL via kubernetes_audit ConfigMap without any Git commits
    obj_cm = ObjectIdentity("ConfigMap", "pay", "edge-rl", "ledger-svc")
    from prohori.domain.attribution.investigation import Change

    chg_cm = Change(
        "chg-cm",
        "kubernetes_audit",
        obj_cm,
        now - timedelta(minutes=30),
        (FieldChange(("data", "rateLimit"), 500, 10, "modified"),),
        "audit://cm",
        "synthetic",
    )
    sigs_rl = (
        Signal(
            "mr",
            "metric",
            "p",
            "mr",
            "synthetic",
            "gateway-edge",
            now,
            {
                "name": "ratelimit_over_limit",
                "value": 20,
                "upstream_service": "ledger-svc",
                "request_id": "rr1",
            },
        ),
        Signal(
            "lr",
            "log",
            "l",
            "lr",
            "synthetic",
            "gateway-edge",
            now,
            {
                "status_code": 429,
                "response_flags": "RL",
                "reporter": "source",
                "upstream_service": "ledger-svc",
                "request_id": "rr1",
                "trace_id": "trr1",
                "object_kind": "ConfigMap",
                "object_namespace": "pay",
                "object_name": "edge-rl",
            },
        ),
        Signal(
            "tr",
            "trace",
            "t",
            "tr",
            "synthetic",
            "gateway-edge",
            now,
            {
                "trace_id": "trr1",
                "span_id": "sr1",
                "span_kind": "CLIENT",
                "upstream_service": "ledger-svc",
            },
        ),
    )
    dec_rl = rank(sigs_rl, (chg_cm, innocent), correlate(sigs_rl), history_complete=True, limit=10)
    assert (
        dec_rl.proposal == dec_rl.candidates[0].id
        and dec_rl.candidates[0].mechanism == "rate_limit_shedding"
    )


def test_shared_cause_alert_grouping_and_control_separation() -> None:
    """Group cascading alerts by shared dependency + keep unrelated controls separate."""
    t0 = BASE
    alerts = [
        ConfirmedAlert(
            "inc-gw",
            "gateway-edge",
            t0 + timedelta(seconds=10),
            "SEV-1",
            "dependency_saturation",
            "ledger-postgres-db",
            ("ev-gw",),
            "/pay",
        ),
        ConfirmedAlert(
            "inc-pay",
            "payments-api",
            t0 + timedelta(seconds=20),
            "SEV-1",
            "dependency_saturation",
            "ledger-postgres-db",
            ("ev-pay",),
            "/charge",
        ),
        ConfirmedAlert(
            "inc-fx",
            "fx-rates-service",
            t0 + timedelta(seconds=15),
            "SEV-2",
            "pending_request_overflow",
            "fx-cache",
            ("ev-fx",),
            "/fx",
        ),
        # Unreachable from dependency graph -> excluded from group
        ConfirmedAlert(
            "inc-audit",
            "audit-worker",
            t0 + timedelta(seconds=25),
            "SEV-1",
            "dependency_saturation",
            "ledger-postgres-db",
            ("ev-aud",),
            "/audit",
        ),
    ]
    deps = [
        ("gateway-edge", "payments-api", "/pay"),
        ("payments-api", "ledger-postgres-db", "/charge"),
        ("fx-rates-service", "fx-cache", "/fx"),
    ]
    groups = group_confirmed_alerts(alerts, deps)
    assert len(groups) == 1
    assert {m["incident"] for m in groups[0]["members"]} == {"inc-gw", "inc-pay"}
    assert {ev for m in groups[0]["members"] for ev in m["evidence"]} == {"ev-gw", "ev-pay"}


@pytest.mark.parametrize(
    "case_name",
    [
        "protected_emergency",
        "expired_human_protection",
        "routine_human_recent_blocked",
        "missing_emergency_unknown",
        "unknown_actor",
        "unsupported_action",
        "stale_revision",
        "missing_approval",
        "stopped_kill_switch",
        "l0_autonomy",
    ],
)
def test_safety_chain_protection_variants(case_name: str) -> None:
    """Test safety guards across emergency, actor recency, revision, approval, autonomy, stop."""
    now = BASE
    target = {
        "kind": "DestinationRule",
        "namespace": "pay",
        "name": "ledger-service",
        "service": "ledger-service",
    }
    fields = [
        {
            "path": ["spec", "trafficPolicy", "connectionPool", "http", "http1MaxPendingRequests"],
            "before": 100,
            "after": 10,
            "operation": "modified",
        }
    ]
    snapshot = {
        "revision": "rev-1",
        "observed_at": now - timedelta(seconds=10),
        "changed_at": now - timedelta(minutes=60),
        "actor_type": "automation",
        "emergency": False,
        "owner": "gitops",
        "source": "git",
        "drift": False,
        "sync_allowed": True,
        "reconciling": False,
        "scope": ["ledger-service"],
        "target": target,
        "fields": {"spec.trafficPolicy.connectionPool.http.http1MaxPendingRequests": 10},
    }
    action = "restore_prior_fields"
    revision = "rev-1"
    autonomy = "L2"
    stopped = False
    approval = True

    if case_name == "protected_emergency":
        snapshot |= {"emergency": True, "change_message": "EMERGENCY-99 hotfix"}
    elif case_name == "expired_human_protection":
        snapshot |= {
            "actor_type": "human",
            "changed_at": now - timedelta(minutes=45),
            "emergency": False,
        }
    elif case_name == "routine_human_recent_blocked":
        snapshot |= {"actor_type": "human", "changed_at": now - timedelta(minutes=10)}
    elif case_name == "missing_emergency_unknown":
        snapshot["emergency"] = None
    elif case_name == "unknown_actor":
        snapshot["actor_type"] = "unknown"
    elif case_name == "unsupported_action":
        action = "delete_namespace"
    elif case_name == "stale_revision":
        revision = "rev-old"
    elif case_name == "missing_approval":
        approval = False
    elif case_name == "stopped_kill_switch":
        stopped = True
    elif case_name == "l0_autonomy":
        autonomy = "L0"

    guards = {
        g.id: g.outcome
        for g in evaluate(
            SafetyInput(
                evidence=True,
                action=action,
                target=target,
                fields=fields,
                snapshot=snapshot,
                revision=revision,
                fresh=True,
                conflict=False,
                autonomy=autonomy,
                stopped=stopped,
                approval=approval,
                now=now,
                human_recency=timedelta(minutes=30),
                snapshot_age=timedelta(seconds=120),
            )
        )
    }
    if case_name == "expired_human_protection":
        assert all(outcome == Outcome.PASS for outcome in guards.values())
    else:
        assert any(outcome != Outcome.PASS for outcome in guards.values())
        if case_name == "protected_emergency":
            assert guards["emergency"] == Outcome.BLOCK
        elif case_name == "routine_human_recent_blocked":
            assert guards["human_recency"] == Outcome.REVIEW
        elif case_name == "missing_emergency_unknown":
            assert guards["emergency"] == Outcome.UNKNOWN
        elif case_name == "unknown_actor":
            assert guards["human_recency"] == Outcome.UNKNOWN
        elif case_name == "unsupported_action":
            assert guards["action_allowlist"] == Outcome.BLOCK
        elif case_name == "stale_revision":
            assert guards["freshness"] == Outcome.BLOCK
        elif case_name == "missing_approval":
            assert guards["approval"] == Outcome.REVIEW


def test_remediation_recovery_and_closure_protection_variants() -> None:
    """Verify restore_fields value checks, metastability hold separation, and 409 closure gate."""
    auth = AuthorizedRemediation(
        proposal_id="p1",
        action_digest="a" * 64,
        incident_id="inc-1",
        incident_version=1,
        policy_version="pol-1",
        control_version=1,
        revision="rev-1",
        target={
            "kind": "DestinationRule",
            "namespace": "pay",
            "name": "ledger-service",
            "service": "ledger-service",
        },
        fields=[
            {
                "path": [
                    "spec",
                    "trafficPolicy",
                    "connectionPool",
                    "http",
                    "http1MaxPendingRequests",
                ],
                "before": 100,
                "after": 10,
                "operation": "modified",
            }
        ],
        approval_id="app-1",
        expires_at="2026-12-05T00:00:00+00:00",
        idempotency_key="idem-1",
        verification="300s",
        compensation="comp",
        provenance="postgres-simulated",
    )
    with pytest.raises(ValueError, match="expected_current_value_changed"):
        restore_fields(
            {
                "spec": {
                    "trafficPolicy": {"connectionPool": {"http": {"http1MaxPendingRequests": 55}}}
                }
            },
            auth,
        )

    # Metastability: cause_removed=True + retry_attempts=20 -> cause_removed_symptoms_persist
    metastable = assess_recovery(
        True,
        {
            "window": {
                "state": "valid",
                "complete": True,
                "eligible": 200,
                "coverage_seconds": 300,
                "sli": "0.95",
            },
            "objective": "0.999",
            "latency": {"violated": False, "missing": 0},
            "detection": None,
            "impact": {"retry_attempts": 20},
            "evidence_ids": ["ev-1"],
        },
        300,
    )
    assert metastable.status == "cause_removed_symptoms_persist"
    assert metastable.cause_removed is True and metastable.symptoms_resolved is False
    assert metastable.sustaining_mechanism == "retry_amplification"

    # Low coverage hold -> insufficient_evidence
    short_hold = assess_recovery(
        True,
        {
            "window": {
                "state": "valid",
                "complete": True,
                "eligible": 200,
                "coverage_seconds": 120,
                "sli": "1",
            },
            "objective": "0.999",
            "latency": {"violated": False, "missing": 0},
            "detection": None,
            "evidence_ids": ["ev-1"],
        },
        300,
    )
    assert short_hold.status == "insufficient_evidence"

    # Lifecycle refuses RESOLVED without both verification_recorded and closure_recorded
    with pytest.raises(InvalidTransition):
        transition(
            IncidentStatus.VERIFYING,
            IncidentStatus.RESOLVED,
            verification_recorded=True,
            closure_recorded=False,
        )


def test_counter_resets_and_gaps_preserve_exact_semantics() -> None:
    """Verify counter_reset, scrape_gap, invalid_sample, and no_data_alert handling."""
    t0 = BASE
    samples = [
        CounterSample(t0, 100, "e0"),
        CounterSample(t0 + timedelta(minutes=1), 150, "e1"),
        CounterSample(t0 + timedelta(minutes=2), 10, "e2"),  # counter reset!
        CounterSample(t0 + timedelta(minutes=4), 60, "e3"),  # scrape gap (minute 3 missing)
    ]
    res = increments(samples)
    assert res["state"] == "partial"
    assert [g[2] for g in res["gaps"]] == ["counter_reset", "scrape_gap"]

    req_samples = [
        RequestCounterSample(t0, 1000, 1, "r0"),
        RequestCounterSample(t0 + timedelta(minutes=1), 1200, 2, "r1"),
        RequestCounterSample(t0 + timedelta(minutes=2), 50, 0, "r2"),  # reset
    ]
    eval_res = evaluate_counters(req_samples, t0 + timedelta(minutes=2), _policy(100))
    assert eval_res["no_data_alert"] is True
    assert any(g[2] == "counter_reset" for g in eval_res["gaps"])
