from datetime import UTC, datetime, timedelta

from prohori.adapters.telemetry.client import TelemetryGateway
from prohori.config import Settings


async def test_investigation_fetches_real_span_kind_and_normalizes_tempo_span_ids(monkeypatch):
    gateway = TelemetryGateway(Settings())
    trace_id = "5b74852bad09a7eaf2ee9fabf890e05e"
    now = datetime.now(UTC)

    async def get(url, params=None):
        if url.endswith("/api/search"):
            assert params["q"] == (
                '{ resource.service.name = "payments-api" && span.prohori.replay_session_id = nil }'
            )
            assert params["limit"] == 6
            return {"traces": [{"traceID": trace_id}]}
        assert url.endswith(f"/api/traces/{trace_id}")
        return {
            "batches": [
                {
                    "resource": {
                        "attributes": [
                            {"key": "service.name", "value": {"stringValue": "payments-api"}}
                        ]
                    },
                    "scopeSpans": [
                        {
                            "spans": [
                                {
                                    "spanId": "MfZLDw6/vPU=",
                                    "parentSpanId": "8EjvjNMUuuU=",
                                    "kind": "SPAN_KIND_CLIENT",
                                    "startTimeUnixNano": "0",
                                }
                            ]
                        }
                    ],
                }
            ]
        }

    monkeypatch.setattr(gateway, "_get", get)
    result = await gateway.investigation_traces("payments-api", now - timedelta(minutes=5), now)
    assert result["items"] == [
        {
            "trace_id": trace_id,
            "span_id": "31f64b0f0ebfbcf5",
            "parent_span_id": "f048ef8cd314bae5",
            "service": "payments-api",
            "span_kind": "CLIENT",
            "startTimeUnixNano": "0",
        }
    ]
