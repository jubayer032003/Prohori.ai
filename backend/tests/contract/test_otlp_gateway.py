"""Contract & security tests for the minimal application integration API and OTLP gateway."""

from __future__ import annotations

import gzip
from copy import deepcopy
from datetime import datetime
from typing import Any

from fastapi.testclient import TestClient
from opentelemetry.proto.collector.metrics.v1.metrics_service_pb2 import ExportMetricsServiceRequest
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest
from opentelemetry.proto.common.v1.common_pb2 import AnyValue, KeyValue
from opentelemetry.proto.metrics.v1.metrics_pb2 import (
    Histogram,
    HistogramDataPoint,
    Metric,
    ResourceMetrics,
    ScopeMetrics,
)
from opentelemetry.proto.resource.v1.resource_pb2 import Resource
from opentelemetry.proto.trace.v1.trace_pb2 import ResourceSpans, ScopeSpans, Span

import prohori.api.integrations as integrations_api
from prohori.api.app import create_app
from prohori.config import Settings
from prohori.domain.integrations import (
    canonical_app_service_id,
    compute_integration_status,
    generate_ingestion_key,
    hash_ingestion_key,
)


class _FakeDatabase:
    async def ready(self) -> bool:
        return True

    async def schema_status(self) -> str:
        return "ready"

    async def close(self) -> None:
        return None


class _FakeIntegrationStore:
    def __init__(self) -> None:
        self.apps: dict[str, dict[str, Any]] = {}
        self.keys: dict[str, dict[str, Any]] = {}
        self.ingested_records: list[dict[str, Any]] = []

    async def create_application(
        self,
        *,
        name: str,
        service_name: str,
        environment: str,
        integration_type: str,
        slo_target: float,
        latency_threshold_ms: int,
        error_rate_alert_threshold: float,
        now: datetime,
    ) -> dict[str, Any]:
        app_id = f"app_{len(self.apps) + 1:04d}"
        key_id = f"key_{len(self.keys) + 1:04d}"
        raw_secret, key_prefix, key_hash = generate_ingestion_key()
        app = {
            "id": app_id,
            "name": name,
            "service_name": service_name,
            "canonical_service_id": None,
            "expected_service_id": canonical_app_service_id(app_id, environment, service_name),
            "environment": environment,
            "integration_type": integration_type,
            "slo_target": slo_target,
            "latency_threshold_ms": latency_threshold_ms,
            "error_rate_alert_threshold": error_rate_alert_threshold,
            "signals_seen": {},
            "first_seen_at": None,
            "last_seen_at": None,
            "disabled_at": None,
            "created_at": now.isoformat(),
        }
        key = {
            "id": key_id,
            "application_id": app_id,
            "name": "Default ingestion key",
            "key_prefix": key_prefix,
            "key_hash": key_hash,
            "scope": "telemetry:ingest",
            "created_at": now.isoformat(),
            "last_used_at": None,
            "revoked_at": None,
            "active": True,
        }
        self.apps[app_id] = app
        self.keys[key_id] = key
        return {
            "application": self._render_app(app_id, now),
            "api_key": self._public_key(key),
            "secret": raw_secret,
        }

    def _public_key(self, key: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in key.items() if k != "key_hash"}

    def _render_app(self, app_id: str, now: datetime) -> dict[str, Any]:
        app = deepcopy(self.apps[app_id])
        health = compute_integration_status(
            app.pop("signals_seen"), disabled=app["disabled_at"] is not None, now=now
        )
        keys = [self._public_key(k) for k in self.keys.values() if k["application_id"] == app_id]
        return app | health | {"keys": keys}

    async def list_applications(self, now: datetime) -> list[dict[str, Any]]:
        return [self._render_app(app_id, now) for app_id in self.apps]

    async def get_application(self, app_id: str, now: datetime) -> dict[str, Any] | None:
        return self._render_app(app_id, now) if app_id in self.apps else None

    async def revoke_key(self, app_id: str, key_id: str, now: datetime) -> dict[str, Any]:
        key = self.keys.get(key_id)
        if key is None or key["application_id"] != app_id:
            raise LookupError("Unknown key")
        key["revoked_at"] = now.isoformat()
        key["active"] = False
        return self._public_key(key)

    async def set_disabled(self, app_id: str, *, disabled: bool, now: datetime) -> dict[str, Any]:
        app = self.apps.get(app_id)
        if app is None:
            raise LookupError("Unknown app")
        app["disabled_at"] = now.isoformat() if disabled else None
        return self._render_app(app_id, now)

    async def authenticate_ingestion_key(
        self, raw_key: str | None, now: datetime
    ) -> dict[str, Any] | None:
        if not raw_key or not raw_key.startswith("ph_live_"):
            return None
        digest = hash_ingestion_key(raw_key)
        for key in self.keys.values():
            if key["key_hash"] == digest and key["revoked_at"] is None:
                app = self.apps[key["application_id"]]
                if app["disabled_at"] is not None:
                    return None
                key["last_used_at"] = now.isoformat()
                return {
                    "key_id": key["id"],
                    "application_id": app["id"],
                    "application_name": app["name"],
                    "service_name": app["service_name"],
                    "environment": app["environment"],
                }
        return None

    async def record_telemetry_ingestion(self, **kwargs: Any) -> None:
        app = self.apps[kwargs["scope"]["application_id"]]
        signal = kwargs["signal"]
        now = kwargs["now"]
        app["canonical_service_id"] = kwargs["canonical_service_id"]
        app["first_seen_at"] = app["first_seen_at"] or now.isoformat()
        app["last_seen_at"] = now.isoformat()
        seen = app["signals_seen"]
        if kwargs.get("metric_extractor") is not None:
            obs, cursors, _ = kwargs["metric_extractor"](seen.get("metric_cursors") or {})
            seen["metric_cursors"] = cursors
            self.ingested_records.extend(obs)
        seen[signal] = {"last_seen_at": now.isoformat(), "count": kwargs.get("record_count", 1)}


def _build_test_client() -> tuple[TestClient, _FakeIntegrationStore, str]:
    operator_token = "op-secret-token-for-contract-tests"
    settings = Settings(
        _env_file=None,
        environment="development",
        investigation_demo_token=operator_token,
        otlp_http_endpoint="http://collector.test:4318",
        public_ingestion_url="http://localhost:8000",
    )
    app = create_app(settings=settings, database=_FakeDatabase())  # type: ignore[arg-type]
    store = _FakeIntegrationStore()
    app.state.integrations = store
    return TestClient(app), store, operator_token


def _sample_trace_protobuf() -> bytes:
    req = ExportTraceServiceRequest(
        resource_spans=[
            ResourceSpans(
                resource=Resource(
                    attributes=[
                        KeyValue(key="service.name", value=AnyValue(string_value="demoshop-api")),
                        KeyValue(
                            key="prohori.application.id", value=AnyValue(string_value="spoofed")
                        ),
                    ]
                ),
                scope_spans=[
                    ScopeSpans(
                        spans=[
                            Span(
                                trace_id=b"\x01" * 16,
                                span_id=b"\x02" * 8,
                                name="POST /api/checkout",
                                start_time_unix_nano=1_700_000_000_000_000_000,
                                end_time_unix_nano=1_700_000_000_050_000_000,
                            )
                        ]
                    )
                ],
            )
        ]
    )
    return req.SerializeToString()


def _sample_metrics_protobuf() -> bytes:
    req = ExportMetricsServiceRequest(
        resource_metrics=[
            ResourceMetrics(
                resource=Resource(
                    attributes=[
                        KeyValue(key="service.name", value=AnyValue(string_value="demoshop-api"))
                    ]
                ),
                scope_metrics=[
                    ScopeMetrics(
                        metrics=[
                            Metric(
                                name="http.server.duration",
                                unit="ms",
                                histogram=Histogram(
                                    data_points=[
                                        HistogramDataPoint(
                                            start_time_unix_nano=1_700_000_000_000_000_000,
                                            time_unix_nano=1_700_000_010_000_000_000,
                                            count=3,
                                            sum=90.0,
                                            attributes=[
                                                KeyValue(
                                                    key="http.status_code",
                                                    value=AnyValue(int_value=201),
                                                ),
                                                KeyValue(
                                                    key="http.route",
                                                    value=AnyValue(string_value="/api/checkout"),
                                                ),
                                            ],
                                        )
                                    ]
                                ),
                            )
                        ]
                    )
                ],
            )
        ]
    )
    return req.SerializeToString()


def test_otlp_gateway_security_and_forwarding_contract(monkeypatch) -> None:
    client, store, op_token = _build_test_client()
    forwarded: list[tuple[str, bytes]] = []
    collector_ok = True

    async def fake_forward(_request, signal: str, body: bytes) -> None:
        if not collector_ok:
            from fastapi import HTTPException

            raise HTTPException(503, "Telemetry Collector unavailable")
        forwarded.append((signal, body))

    monkeypatch.setattr(integrations_api, "_forward_to_collector", fake_forward)

    # 1. Connect Application requires operator token.
    unauth = client.post(
        "/api/v1/integrations",
        json={"name": "DemoShop", "service_name": "demoshop-api", "environment": "development"},
        headers={"Idempotency-Key": "idem-unauth-1"},
    )
    assert unauth.status_code == 403

    # 2. Register DemoShop with valid operator token.
    created = client.post(
        "/api/v1/integrations",
        json={
            "name": "DemoShop",
            "service_name": "demoshop-api",
            "environment": "development",
            "integration_type": "nodejs",
        },
        headers={"Idempotency-Key": "idem-create-1", "X-Operator-Token": op_token},
    )
    assert created.status_code == 201
    body = created.json()
    secret = body["secret"]
    app_id = body["application"]["id"]
    key_id = body["api_key"]["id"]
    assert secret.startswith("ph_live_")
    assert body["application"]["status"] == "waiting_for_telemetry"
    assert body["sdk_config"]["env"]["PROHORI_OTLP_ENDPOINT"] == "http://localhost:8000"

    # 3. GET endpoints never expose raw secret or key_hash.
    listed = client.get("/api/v1/integrations")
    assert listed.status_code == 200
    assert secret not in listed.text
    assert "key_hash" not in listed.text

    detail = client.get(f"/api/v1/integrations/{app_id}")
    assert detail.status_code == 200
    assert secret not in detail.text

    # 4. Ingestion API key cannot authorize operator endpoints.
    escalate = client.post(
        "/api/v1/integrations",
        json={"name": "Rogue", "service_name": "rogue", "environment": "development"},
        headers={"Idempotency-Key": "idem-escalate-1", "X-Operator-Token": secret},
    )
    assert escalate.status_code == 403

    # 5. Unauthenticated or invalid key rejected at /v1/traces.
    trace_bytes = _sample_trace_protobuf()
    assert (
        client.post(
            "/v1/traces",
            content=trace_bytes,
            headers={"Content-Type": "application/x-protobuf"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/v1/traces",
            content=trace_bytes,
            headers={
                "Content-Type": "application/x-protobuf",
                "Authorization": "Bearer ph_live_invalid",
            },
        ).status_code
        == 401
    )

    # 6. Collector failure returns 503 and does not record false telemetry receipt.
    collector_ok = False
    failed_fwd = client.post(
        "/v1/traces",
        content=trace_bytes,
        headers={"Content-Type": "application/x-protobuf", "Authorization": f"Bearer {secret}"},
    )
    assert failed_fwd.status_code == 503
    assert (
        client.get(f"/api/v1/integrations/{app_id}").json()["application"]["traces_received"]
        is False
    )

    # 7. Valid protobuf traces and metrics succeed and stamp authoritative scope.
    collector_ok = True
    ok_trace = client.post(
        "/v1/traces",
        content=trace_bytes,
        headers={"Content-Type": "application/x-protobuf", "Authorization": f"Bearer {secret}"},
    )
    assert ok_trace.status_code == 200
    assert forwarded[-1][0] == "traces"
    forwarded_trace = ExportTraceServiceRequest()
    forwarded_trace.ParseFromString(forwarded[-1][1])
    res_attrs = {
        kv.key: kv.value.string_value
        for kv in forwarded_trace.resource_spans[0].resource.attributes
    }
    assert res_attrs["prohori.application.id"] == app_id
    assert res_attrs["service.name"].startswith("app-")
    assert res_attrs["prohori.logical_service_name"] == "demoshop-api"

    ok_metrics = client.post(
        "/v1/metrics",
        content=gzip.compress(_sample_metrics_protobuf()),
        headers={
            "Content-Type": "application/x-protobuf",
            "Content-Encoding": "gzip",
            "Authorization": f"Bearer {secret}",
        },
    )
    assert ok_metrics.status_code == 200
    assert any(o["observation_type"] == "request" for o in store.ingested_records)

    # 8. Oversized payload rejected with 413.
    too_big = client.post(
        "/v1/metrics",
        content=b"x" * (1024 * 1024 + 1),
        headers={"Content-Type": "application/x-protobuf", "Authorization": f"Bearer {secret}"},
    )
    assert too_big.status_code == 413

    # 9. Revoked key is rejected immediately.
    revoked = client.post(
        f"/api/v1/integrations/{app_id}/keys/{key_id}/revoke",
        headers={"Idempotency-Key": "idem-revoke-1", "X-Operator-Token": op_token},
    )
    assert revoked.status_code == 200
    after_revoke = client.post(
        "/v1/traces",
        content=trace_bytes,
        headers={"Content-Type": "application/x-protobuf", "Authorization": f"Bearer {secret}"},
    )
    assert after_revoke.status_code == 401
