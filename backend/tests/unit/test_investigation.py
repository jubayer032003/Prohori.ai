from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from prohori.adapters.change_history import configuration, decode_change
from prohori.domain.attribution.investigation import ObjectIdentity, Signal, correlate, rank

AT = datetime(2026, 12, 4, tzinfo=UTC)
OBJECT = {
    "kind": "DestinationRule",
    "namespace": "payments",
    "name": "fx-rates-service",
    "service": "fx-rates-service",
}


def signal(identity, kind, **attrs):
    return Signal(
        identity,
        kind,
        "test",
        identity,
        "synthetic",
        "caller",
        AT,
        {"request_id": "request-1", "upstream_service": OBJECT["service"], **attrs},
    )


def change(identity, obj, before, after, *, source="git", at=AT - timedelta(hours=3)):
    return decode_change(
        {
            "id": identity,
            "object": obj,
            "before": before,
            "after": after,
            "author": "author",
            "merger": "reviewer",
            "actor": "deployer",
            "effective_at": at.isoformat(),
        },
        source,
        identity,
        "synthetic",
    )


def pool(connections, pending):
    return {
        "spec": {
            "trafficPolicy": {
                "connectionPool": {
                    "tcp": {"maxConnections": connections},
                    "http": {"http1MaxPendingRequests": pending},
                }
            }
        }
    }


def overflow():
    log = signal(
        "log",
        "log",
        status_code=503,
        reporter="source",
        response_flags="UO",
        trace_id="trace1",
        object_kind=OBJECT["kind"],
        object_namespace=OBJECT["namespace"],
        object_name=OBJECT["name"],
    )
    metric = signal("metric", "metric", name="upstream_rq_pending_overflow", value=12)
    trace = signal("trace", "trace", span_kind="CLIENT", trace_id="trace1", span_id="span1")
    return log, metric, trace


def decision(signals, changes, coverage=True):
    return rank(signals, changes, correlate(signals), history_complete=coverage, limit=10)


def test_delayed_exact_pool_change_outranks_recent_innocent_change_independent_of_order():
    cause = change("old", OBJECT, pool(200, 100), pool(20, 10))
    innocent = change(
        "recent",
        OBJECT | {"name": "fx-rates-cache", "service": "fx-rates-cache"},
        pool(200, 100),
        pool(20, 10),
        source="gitops",
        at=AT - timedelta(seconds=1),
    )
    signals = overflow()
    result = decision(signals, (innocent, cause))
    assert result == decision(tuple(reversed(signals)), (cause, innocent))
    top, alternative = result.candidates
    assert result.proposal == top.id and top.change_id == "old"
    assert set(top.evidence) == {"metric", "log", "trace"}
    assert {field.path[-1]: (field.before, field.after) for field in top.fields} == {
        "http1MaxPendingRequests": (100, 10),
        "maxConnections": (200, 20),
    }
    assert not alternative.eligible and innocent.object != cause.object
    assert cause.metadata["author"] != cause.metadata["merger"] != cause.metadata["actor"]


@pytest.mark.parametrize(
    "failure",
    (
        "trace_missing",
        "connection_only",
        "history_missing",
        "too_late",
        "contradiction",
        "wrong_scope",
    ),
)
def test_attribution_fails_closed(failure):
    signals = overflow()
    cause = change("cause", OBJECT, pool(200, 100), pool(20, 10))
    other = change("app", OBJECT | {"kind": "Deployment"}, {"image": "a"}, {"image": "b"})
    if failure == "trace_missing":
        signals = signals[:2]
    if failure == "connection_only":
        signals = (
            signals[0],
            replace(
                signals[1], attributes=signals[1].attributes | {"name": "upstream_cx_overflow"}
            ),
            signals[2],
        )
    if failure == "too_late":
        cause = replace(cause, effective_at=AT + timedelta(seconds=1))
    if failure == "contradiction":
        signals = (
            *signals,
            replace(
                signal("server", "trace", span_kind="SERVER", trace_id="trace1"),
                service=OBJECT["service"],
            ),
        )
    if failure == "wrong_scope":
        cause = replace(cause, object=ObjectIdentity(**(OBJECT | {"namespace": "canary"})))
    result = decision(signals, (cause, other), failure != "history_missing")
    assert result.proposal is None and result.review_question.endswith("?")
    if failure == "contradiction":
        assert any("server" in item.contradictions for item in result.candidates)


def test_runtime_feature_flag_with_429_shedding_has_no_commit():
    obj = {
        "kind": "FeatureFlag",
        "namespace": "payments",
        "name": "shed",
        "service": OBJECT["service"],
    }
    candidate = change("flag-17", obj, {"enabled": False}, {"enabled": True}, source="feature_flag")
    unrelated = change(
        "audit",
        obj | {"kind": "ConfigMap"},
        {"data": {"log": 1}},
        {"data": {"log": 2}},
        source="kubernetes_audit",
    )
    _, _, trace = overflow()
    log = signal(
        "log",
        "log",
        status_code=429,
        response_flags="RL",
        reporter="source",
        object_kind=obj["kind"],
        object_name=obj["name"],
        object_namespace=obj["namespace"],
    )
    metric = signal("metric", "metric", name="ratelimit_over_limit", value=8)
    result = decision((log, metric, trace), (unrelated, candidate))
    assert result.candidates[0].change_id == "flag-17"
    assert result.proposal == result.candidates[0].id and "commit" not in candidate.metadata


def test_dependency_failure_preserves_external_identity():
    target = OBJECT["service"]
    app_log = signal(
        "caller-log",
        "log",
        reporter="source",
        status_code=503,
        response_flags="-",
        dependency="ledger-db",
    )
    server_log = replace(
        signal("server-log", "log", reporter="destination", status_code=503), service=target
    )
    client = signal("client", "trace", span_kind="CLIENT")
    server = replace(signal("server", "trace", span_kind="SERVER"), service=target)
    dependency = replace(
        signal(
            "dependency", "trace", dependency="ledger-db", error_type="connection_pool_exhausted"
        ),
        service=target,
    )
    metric = signal("pool", "metric", name="db_pool_saturation", value=4)
    unrelated = change("mesh", OBJECT, pool(200, 100), pool(20, 10))
    result = decision((app_log, server_log, client, server, dependency, metric), (unrelated,))
    best = result.candidates[0]
    assert best.target == "ledger-db" and best.change_id is None and best.fields == ()
    assert result.proposal == best.id


def test_safe_yaml_diffs_reject_duplicate_keys_aliases_and_unsafe_tags():
    assert configuration("spec:\n  enabled: true\n") == {"spec": {"enabled": True}}
    for value in ("key: one\nkey: two\n", "root: &a [*a]", "x: !!python/name:sys.exit"):
        with pytest.raises(ValueError):
            configuration(value)


def test_dependency_failure_without_changes_and_same_service_reporters():
    target = OBJECT["service"]
    caller_log = replace(
        signal(
            "caller-log",
            "log",
            reporter="source",
            status_code=503,
            response_flags="-",
            dependency="settlement-db",
        ),
        service=target,
    )
    dest_log = replace(
        signal("dest-log", "log", reporter="destination", status_code=503),
        service=target,
    )
    client = replace(signal("client", "trace", span_kind="CLIENT"), service=target)
    server = replace(signal("server", "trace", span_kind="SERVER"), service=target)
    dep = replace(
        signal("dep", "trace", dependency="settlement-db", error_type="connection_pool_exhausted"),
        service=target,
    )
    metric = signal("metric", "metric", name="db_pool_saturation", value=12)
    result = decision((caller_log, dest_log, client, server, dep, metric), ())
    assert len(result.candidates) == 1
    assert result.proposal == result.candidates[0].id
    assert result.candidates[0].mechanism == "dependency_saturation"
    assert result.candidates[0].target == "settlement-db"
