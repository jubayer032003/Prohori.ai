"""Unit tests for connected application identity, OTLP normalization, and mechanisms."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from fractions import Fraction

from prohori.application.otlp_gateway import (
    extract_http_metric_observations,
    prepare_scoped_otlp,
)
from prohori.domain.attribution.investigation import Signal, classify, correlate, rank
from prohori.domain.integrations import (
    canonical_app_service_id,
    compute_integration_status,
    generate_ingestion_key,
    hash_ingestion_key,
    sanitize_attributes,
    sanitize_text,
)
from prohori.domain.slo.detection import detect
from prohori.domain.slo.evaluator import Attempt, Coverage, Evaluator
from prohori.domain.slo.policy import BurnRateTier, LowTrafficPolicy, SLOConfiguration


def test_identical_service_names_get_distinct_canonical_ids() -> None:
    svc_a = canonical_app_service_id("app_11111111", "development", "demoshop-api")
    svc_b = canonical_app_service_id("app_22222222", "development", "demoshop-api")
    assert svc_a != svc_b
    assert svc_a.startswith("app-")
    assert svc_b.startswith("app-")


def test_ingestion_key_generation_hashing_and_sanitization() -> None:
    raw, prefix, digest = generate_ingestion_key()
    assert raw.startswith("ph_live_")
    assert prefix == raw[:16]
    assert digest == hash_ingestion_key(raw)
    assert digest != raw

    sanitized = sanitize_attributes(
        {
            "prohori.application.id": "app_forged",
            "prohori.provenance": "official",
            "http.route": "/api/checkout",
            "authorization": "Bearer secret",
        }
    )
    assert "prohori.application.id" not in sanitized
    assert "prohori.provenance" not in sanitized
    assert sanitized["authorization"] == "[redacted]"
    assert sanitized["http.route"] == "/api/checkout"
    assert "[redacted]" in sanitize_text(f"leak Bearer {raw}")


def test_connection_status_never_marks_connected_from_key_alone() -> None:
    now = datetime(2026, 12, 5, 6, 0, tzinfo=UTC)
    assert compute_integration_status({}, disabled=False, now=now)["status"] == (
        "waiting_for_telemetry"
    )
    assert (
        compute_integration_status(
            {"metrics": {"last_seen_at": now.isoformat(), "count": 2}},
            disabled=False,
            now=now,
        )["status"]
        == "partially_connected"
    )
    assert (
        compute_integration_status(
            {
                "metrics": {"last_seen_at": now.isoformat(), "count": 2},
                "logs": {"last_seen_at": now.isoformat(), "count": 2},
                "traces": {"last_seen_at": now.isoformat(), "count": 2},
            },
            disabled=False,
            now=now,
        )["status"]
        == "connected"
    )
    assert (
        compute_integration_status(
            {"metrics": {"last_seen_at": (now - timedelta(minutes=30)).isoformat(), "count": 1}},
            disabled=False,
            now=now,
        )["status"]
        == "stale"
    )
    assert (
        compute_integration_status(
            {"metrics": {"last_seen_at": now.isoformat(), "count": 1}},
            disabled=True,
            now=now,
        )["status"]
        == "disabled"
    )


def test_scope_stamping_strips_forged_prohori_attributes_and_rewrites_service_name() -> None:
    payload = {
        "resourceSpans": [
            {
                "resource": {
                    "attributes": [
                        {"key": "service.name", "value": {"stringValue": "demoshop-api"}},
                        {"key": "prohori.application.id", "value": {"stringValue": "app_other"}},
                    ]
                },
                "scopeSpans": [
                    {
                        "spans": [
                            {
                                "traceId": "aaaa",
                                "spanId": "bbbb",
                                "name": "POST /api/checkout",
                                "attributes": [
                                    {"key": "prohori.provenance", "value": {"stringValue": "spoof"}}
                                ],
                            }
                        ]
                    }
                ],
            }
        ]
    }
    scope = {
        "application_id": "app_demo1",
        "service_name": "demoshop-api",
        "environment": "development",
    }
    scoped, raw_service, canonical_id, count = prepare_scoped_otlp("traces", payload, scope)
    assert raw_service == "demoshop-api"
    assert count == 1
    res_attrs = {
        item["key"]: item["value"]["stringValue"]
        for item in scoped["resourceSpans"][0]["resource"]["attributes"]
    }
    assert res_attrs["service.name"] == canonical_id
    assert res_attrs["prohori.application.id"] == "app_demo1"
    assert res_attrs["prohori.logical_service_name"] == "demoshop-api"
    span_attrs = scoped["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["attributes"]
    assert span_attrs == []


def test_http_metric_normalization_avoids_double_counting_and_tracks_deltas() -> None:
    now = datetime(2026, 12, 5, 6, 1, tzinfo=UTC)
    t1 = str(int(now.timestamp() * 1_000_000_000))
    payload = {
        "resourceMetrics": [
            {
                "resource": {"attributes": []},
                "scopeMetrics": [
                    {
                        "metrics": [
                            {
                                "name": "http.server.duration",
                                "unit": "ms",
                                "histogram": {
                                    "dataPoints": [
                                        {
                                            "startTimeUnixNano": "1000",
                                            "timeUnixNano": t1,
                                            "count": "4",
                                            "sum": 120.0,
                                            "attributes": [
                                                {
                                                    "key": "http.status_code",
                                                    "value": {"intValue": "201"},
                                                },
                                                {
                                                    "key": "http.route",
                                                    "value": {"stringValue": "/api/checkout"},
                                                },
                                            ],
                                        }
                                    ]
                                },
                            },
                            {
                                "name": "demoshop.checkout.requests",
                                "unit": "{request}",
                                "sum": {
                                    "dataPoints": [
                                        {
                                            "startTimeUnixNano": "1000",
                                            "timeUnixNano": t1,
                                            "asInt": "4",
                                            "attributes": [],
                                        }
                                    ]
                                },
                            },
                        ]
                    }
                ],
            }
        ]
    }
    obs1, cursors1, count1 = extract_http_metric_observations(
        payload,
        application_id="app_demo",
        canonical_service_id="app-demo-dev-demoshop-1234567890",
        cursors={},
        now=now,
    )
    assert count1 == 4
    assert sum(1 for item in obs1 if item["observation_type"] == "request") == 4
    assert sum(1 for item in obs1 if item["observation_type"] == "coverage") == 1

    # Second cumulative export with +2 requests must emit only 2 new request observations.
    t2 = str(int((now + timedelta(seconds=5)).timestamp() * 1_000_000_000))
    payload["resourceMetrics"][0]["scopeMetrics"][0]["metrics"][0]["histogram"]["dataPoints"][0][
        "count"
    ] = "6"
    payload["resourceMetrics"][0]["scopeMetrics"][0]["metrics"][0]["histogram"]["dataPoints"][0][
        "timeUnixNano"
    ] = t2
    obs2, _, count2 = extract_http_metric_observations(
        payload,
        application_id="app_demo",
        canonical_service_id="app-demo-dev-demoshop-1234567890",
        cursors=cursors1,
        now=now + timedelta(seconds=5),
    )
    assert count2 == 2
    assert sum(1 for item in obs2 if item["observation_type"] == "request") == 2


def test_short_window_detection_does_not_alter_standard_burn_tiers() -> None:
    end = datetime(2026, 12, 5, 6, 1, tzinfo=UTC)
    start = end - timedelta(minutes=1)
    attempts = [
        Attempt(
            context="app_demo",
            service="app-demo-svc",
            route="/api/checkout",
            request=f"req-{idx}",
            number=1,
            at=start + timedelta(seconds=idx * 5),
            failed=idx < 3,
            evidence=f"ev-{idx}",
            final=True,
            duration_ms=Decimal("25"),
        )
        for idx in range(6)
    ]
    cov = [Coverage(start, end, "cov-1")]
    cfg = SLOConfiguration(
        target=0.999,
        error_budget_window_days=30,
        tiers=(
            BurnRateTier(1, 60, 5, 14.4),
            BurnRateTier(2, 360, 30, 6.0),
            BurnRateTier(3, 1_440, 120, 3.0),
            BurnRateTier(4, 4_320, 360, 1.0),
        ),
        exclusions=("active_canary_route", "local_rate_limit", "retry_deduplication"),
        low_traffic=LowTrafficPolicy(minimum_requests=5, no_data_is_alert=False),
    )
    result = Evaluator(
        attempts,
        cov,
        cfg,
        edge=True,
        latency_ms=Decimal("500"),
        latency_target=Fraction(95, 100),
        merchant_minimum=1,
    ).evaluate(end, 1, method="occurrences", slice_minutes=5, slice_target=Fraction(999, 1000))

    assert detect(result, no_data_is_alert=False) is None
    alert = detect(result, no_data_is_alert=False, short_window_error_rate_threshold=0.05)
    assert alert is not None
    assert alert.condition == "short_window_error_rate"


def test_ordinary_application_mechanism_classification() -> None:
    now = datetime(2026, 12, 5, 6, 0, tzinfo=UTC)
    svc = "app-demo-dev-demoshop-1234567890"
    signals = (
        Signal(
            "log-1",
            "log",
            "loki",
            "loki://1",
            "live",
            svc,
            now,
            {
                "trace_id": "t1",
                "exception.type": "Error",
                "message": "DemoShop development checkout exception",
                "severity_text": "ERROR",
            },
        ),
        Signal(
            "trace-1",
            "trace",
            "tempo",
            "/api/traces/t1#s1",
            "live",
            svc,
            now,
            {"trace_id": "t1", "span_id": "s1", "status_code": 500, "otel_status": "ERROR"},
        ),
    )
    links = correlate(signals)
    mechs = classify(signals, links)
    assert any(item.name == "application_exception" for item in mechs)
    decision = rank(signals, (), links, history_complete=False, limit=5)
    assert any(c.mechanism == "application_exception" for c in decision.candidates)
