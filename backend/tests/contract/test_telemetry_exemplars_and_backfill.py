"""Contract tests for external Prometheus counter history query and live exemplar navigation."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from prohori.adapters.telemetry.client import TelemetryGateway
from prohori.api.app import create_app
from prohori.config import Settings


class _StubDb:
    async def ready(self) -> bool:
        return True

    async def close(self) -> None:
        return None


@pytest.mark.asyncio
async def test_query_counter_history_and_exemplars_with_tempo_availability(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    valid_tid = "1234567890abcdef1234567890abcdef"
    missing_tid = "fedcba0987654321fedcba0987654321"
    start = datetime(2026, 12, 1, 0, 0, tzinfo=UTC)
    end = start + timedelta(hours=1)

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        query = request.url.params.get("query", "")
        if path == "/api/v1/query_range":
            if "prohori_eligible_requests_total" in query:
                return httpx.Response(
                    200,
                    json={
                        "status": "success",
                        "data": {
                            "result": [
                                {
                                    "values": [
                                        [start.timestamp(), "100"],
                                        [(start + timedelta(minutes=1)).timestamp(), "250"],
                                    ]
                                }
                            ]
                        },
                    },
                )
            return httpx.Response(
                200,
                json={
                    "status": "success",
                    "data": {
                        "result": [
                            {
                                "values": [
                                    [start.timestamp(), "1"],
                                    [(start + timedelta(minutes=1)).timestamp(), "3"],
                                ]
                            }
                        ]
                    },
                },
            )
        if path == "/api/v1/query_exemplars":
            return httpx.Response(
                200,
                json={
                    "status": "success",
                    "data": [
                        {
                            "seriesLabels": {"service_name": "payments-api"},
                            "exemplars": [
                                {
                                    "labels": {
                                        "trace_id": valid_tid,
                                        "span_id": "1111222233334444",
                                    },
                                    "value": "42",
                                    "timestamp": start.timestamp(),
                                },
                                {
                                    "labels": {
                                        "trace_id": missing_tid,
                                        "span_id": "aaaa222233334444",
                                    },
                                    "value": "43",
                                    "timestamp": end.timestamp(),
                                },
                            ],
                        }
                    ],
                },
            )
        if path == f"/api/traces/{valid_tid}":
            return httpx.Response(200, json={"batches": [{"scopeSpans": []}]})
        if path == f"/api/traces/{missing_tid}":
            return httpx.Response(404, json={"message": "not found"})
        return httpx.Response(404, json={})

    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient

    def patched_client(*args, **kwargs):
        kwargs["transport"] = transport
        return real_async_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", patched_client)
    gw = TelemetryGateway(Settings(_env_file=None))

    hist = await gw.query_counter_history("payments-api", "/v1/pay", start, end)
    assert hist["sample_count"] == 2
    assert hist["samples"][1]["total"] == 250
    assert hist["samples"][1]["failed"] == 3

    ex = await gw.query_exemplars("payments-api", start, end)
    assert len(ex["items"]) == 2
    assert ex["items"][0]["trace_available"] is True
    assert ex["items"][0]["tempo_locator"] == f"/api/traces/{valid_tid}"
    assert ex["items"][1]["trace_available"] is False
    assert any("exemplar_trace_sampled_out_or_missing" in g["reason"] for g in ex["gaps"])


def test_telemetry_exemplars_endpoint_validates_metric_and_returns_result() -> None:
    app = create_app(Settings(_env_file=None), _StubDb())

    async def fake_exemplars(service_id: str, start: datetime, end: datetime, *, metric: str):
        return {
            "source": "prometheus-exemplars",
            "query": f'{metric}{{service_name="{service_id}"}}',
            "provenance": "live",
            "retrieved_at": end.isoformat(),
            "items": [{"trace_id": "a" * 32, "trace_available": True}],
            "gaps": [],
        }

    app.state.telemetry.query_exemplars = fake_exemplars
    with TestClient(app) as client:
        ok = client.get("/api/v1/telemetry/exemplars?service_id=payments-api")
        assert ok.status_code == 200
        body = json.loads(ok.text)
        assert body["items"][0]["trace_id"] == "a" * 32
        bad = client.get("/api/v1/telemetry/exemplars?service_id=payments-api&metric=bad-name!")
        assert bad.status_code == 422
