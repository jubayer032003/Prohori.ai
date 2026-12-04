import gzip
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from prohori.api.customer import _decompress_gzip_bounded, router
from prohori.application.customer_ingestion import normalize_otlp, scope_otlp_payload
from prohori.domain.customer import (
    canonical_service_id,
    compute_connection_readiness,
    sanitize_telemetry_attributes,
)


def _scope() -> dict:
    return {
        "workspace_id": "ws_a",
        "project_id": "proj_1234567890",
        "environment": "production",
    }


class _FakeCustomerStore:
    async def get_session(self, token: str | None, now: datetime) -> dict | None:
        if token != "valid-session":
            return None
        return {
            "user": {"id": "usr_a"},
            "workspaces": [{"id": "ws_a"}],
            "csrf_token": "csrf-a",
        }

    async def create_project(self, **values: object) -> dict:
        assert values["user_id"] == "usr_a"
        assert values["slo_target"] == 0.999
        return {
            "id": "proj_a",
            "workspace_id": "ws_a",
            "default_environment": "production",
        }

    async def create_api_key(self, **values: object) -> tuple[dict, str]:
        assert values["project_id"] == "proj_a"
        return {"id": "key_a", "key_prefix": "ph_live_abcd"}, "ph_live_secret"

    async def authenticate_ingestion_key(self, *args: object, **kwargs: object) -> None:
        return None


def _customer_client() -> TestClient:
    app = FastAPI()
    app.state.customer = _FakeCustomerStore()
    app.state.settings = SimpleNamespace(
        environment="development",
        public_ingestion_url="http://localhost:8000",
        customer_default_slo_target=0.999,
        customer_default_latency_threshold_ms=500,
        customer_default_error_rate_alert_threshold=0.05,
    )
    app.include_router(router)
    return TestClient(app)


def test_normalize_trace_overwrites_forged_scope_and_creates_request() -> None:
    now = datetime(2026, 12, 5, 12, tzinfo=UTC)
    payload = {
        "resourceSpans": [
            {
                "resource": {
                    "attributes": [
                        {"key": "service.name", "value": {"stringValue": "payment-api"}},
                        {
                            "key": "prohori.project.id",
                            "value": {"stringValue": "proj_forged"},
                        },
                        {
                            "key": "authorization",
                            "value": {"stringValue": "Bearer secret"},
                        },
                    ]
                },
                "scopeSpans": [
                    {
                        "spans": [
                            {
                                "traceId": "01" * 16,
                                "spanId": "02" * 8,
                                "name": "GET /checkout",
                                "startTimeUnixNano": "1796472000000000000",
                                "endTimeUnixNano": "1796472000250000000",
                                "attributes": [
                                    {
                                        "key": "http.response.status_code",
                                        "value": {"intValue": "500"},
                                    },
                                    {
                                        "key": "http.route",
                                        "value": {"stringValue": "/checkout"},
                                    },
                                ],
                            }
                        ]
                    }
                ],
            }
        ]
    }

    result = normalize_otlp("traces", payload, _scope(), now)

    assert result["services"] == [
        {
            "service_name": "payment-api",
            "instance": "",
            "version": "unknown",
        }
    ]
    assert result["observations"][0]["payload"]["outcome"] == "error"
    attrs = result["observations"][0]["payload"]["attributes"]
    assert attrs["prohori.project.id"] == "proj_1234567890"
    assert attrs["authorization"] == "[redacted]"
    assert attrs["duration_ms"] == 250.0


def test_same_service_name_is_canonicalized_per_project() -> None:
    first = canonical_service_id("proj_aaaaaaaa", "production", "payment-api")
    second = canonical_service_id("proj_bbbbbbbb", "production", "payment-api")
    assert first != second


def test_connection_requires_actual_recent_signals() -> None:
    now = datetime(2026, 12, 5, 12, tzinfo=UTC)
    waiting = compute_connection_readiness(
        active_keys=1,
        signals_last_seen={"metrics": None, "logs": None, "traces": None},
        now=now,
    )
    assert waiting[0] == "waiting_for_telemetry"

    connected = compute_connection_readiness(
        active_keys=1,
        signals_last_seen={
            "metrics": now - timedelta(minutes=1),
            "logs": now - timedelta(minutes=2),
            "traces": now - timedelta(minutes=3),
        },
        now=now,
    )
    assert connected[0] == "connected"


def test_sanitizer_strips_reserved_scope_and_redacts_credentials() -> None:
    cleaned = sanitize_telemetry_attributes(
        {
            "prohori.workspace.id": "ws_forged",
            "cookie": "session=secret",
            "message": "request failed with Bearer abcdefghijklmnop",
        }
    )
    assert "prohori.workspace.id" not in cleaned
    assert cleaned["cookie"] == "[redacted]"
    assert cleaned["message"] == "request failed with [redacted]"


def test_log_body_is_sanitized_before_persistence() -> None:
    now = datetime(2026, 12, 5, 12, tzinfo=UTC)
    result = normalize_otlp(
        "logs",
        {
            "resourceLogs": [
                {
                    "resource": {
                        "attributes": [
                            {
                                "key": "service.name",
                                "value": {"stringValue": "payment-api"},
                            }
                        ]
                    },
                    "scopeLogs": [
                        {
                            "logRecords": [
                                {
                                    "timeUnixNano": "1796472000000000000",
                                    "body": {"stringValue": "token is ph_live_abcdefghijklmnop"},
                                }
                            ]
                        }
                    ],
                }
            ]
        },
        _scope(),
        now,
    )
    assert result["evidence"][0]["payload"]["body"] == "token is [redacted]"


def test_forwarded_payload_replaces_reserved_scope_everywhere() -> None:
    payload = {
        "resourceSpans": [
            {
                "resource": {
                    "attributes": [
                        {"key": "service.name", "value": {"stringValue": "payment-api"}},
                        {"key": "prohori.project.id", "value": {"stringValue": "forged"}},
                    ]
                },
                "scopeSpans": [
                    {
                        "spans": [
                            {
                                "traceId": "00" * 16,
                                "spanId": "11" * 8,
                                "attributes": [
                                    {
                                        "key": "prohori.workspace.id",
                                        "value": {"stringValue": "forged"},
                                    }
                                ],
                            }
                        ]
                    }
                ],
            }
        ]
    }
    scope = {
        "workspace_id": "ws_real",
        "project_id": "proj_real1234",
        "environment": "production",
    }

    scoped = scope_otlp_payload("traces", payload, scope)
    resource_attrs = {
        item["key"]: item["value"]["stringValue"]
        for item in scoped["resourceSpans"][0]["resource"]["attributes"]
    }
    span_attrs = scoped["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["attributes"]

    assert resource_attrs["prohori.workspace.id"] == "ws_real"
    assert resource_attrs["prohori.project.id"] == "proj_real1234"
    assert resource_attrs["prohori.environment.id"] == "production"
    assert resource_attrs["prohori.canonical_service_id"].endswith("payment-api")
    assert span_attrs == []


def test_empty_metric_does_not_fabricate_evidence() -> None:
    payload = {
        "resourceMetrics": [
            {
                "resource": {
                    "attributes": [{"key": "service.name", "value": {"stringValue": "payment-api"}}]
                },
                "scopeMetrics": [{"metrics": [{"name": "http.server.requests", "sum": {}}]}],
            }
        ]
    }
    scope = {
        "workspace_id": "ws_real",
        "project_id": "proj_real1234",
        "environment": "production",
    }

    normalized = normalize_otlp("metrics", payload, scope, datetime.now(UTC))

    assert normalized["evidence"] == []


def test_gzip_decompression_is_bounded() -> None:
    compressed = gzip.compress(b"x" * 65)

    with pytest.raises(HTTPException) as exc_info:
        _decompress_gzip_bounded(compressed, limit=64)

    assert exc_info.value.status_code == 413


def test_project_creation_requires_session_and_csrf_then_returns_one_time_key() -> None:
    with _customer_client() as client:
        denied = client.post("/api/v1/projects", json={"name": "Demo"})
        assert denied.status_code == 401

        client.cookies.set("prohori_session", "valid-session")
        forbidden = client.post("/api/v1/projects", json={"name": "Demo"})
        assert forbidden.status_code == 403

        created = client.post(
            "/api/v1/projects",
            json={"name": "Demo"},
            headers={"X-CSRF-Token": "csrf-a"},
        )
        assert created.status_code == 201
        assert created.json()["project"]["id"] == "proj_a"
        assert created.json()["api_key"]["secret"] == "ph_live_secret"


def test_ingestion_rejects_invalid_key_before_parsing_payload() -> None:
    with _customer_client() as client:
        response = client.post(
            "/v1/traces",
            content=b"not protobuf",
            headers={
                "Authorization": "Bearer ph_live_invalid",
                "Content-Type": "application/x-protobuf",
            },
        )
        assert response.status_code == 401
