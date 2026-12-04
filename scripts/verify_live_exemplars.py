"""Reproducible live Prometheus exemplar + Tempo trace correlation check (DEFER-006)."""

from __future__ import annotations

import json
import secrets
import time

import httpx


def main() -> int:
    trace_id = secrets.token_hex(16)
    span_id = secrets.token_hex(8)
    now_ns = time.time_ns()

    trace_payload = {
        "resourceSpans": [
            {
                "resource": {
                    "attributes": [
                        {
                            "key": "service.name",
                            "value": {"stringValue": "payments-api"},
                        },
                        {
                            "key": "prohori.provenance",
                            "value": {"stringValue": "operator-captured"},
                        },
                        {
                            "key": "prohori.trace_profile",
                            "value": {"stringValue": "isolated_acceptance"},
                        },
                    ]
                },
                "scopeSpans": [
                    {
                        "scope": {"name": "prohori.exemplar.probe"},
                        "spans": [
                            {
                                "traceId": trace_id,
                                "spanId": span_id,
                                "name": "HTTP GET /v1/pay",
                                "kind": 2,
                                "startTimeUnixNano": str(now_ns - 25_000_000),
                                "endTimeUnixNano": str(now_ns),
                                "attributes": [
                                    {
                                        "key": "http.request.method",
                                        "value": {"stringValue": "GET"},
                                    },
                                    {
                                        "key": "url.path",
                                        "value": {"stringValue": "/v1/pay"},
                                    },
                                ],
                                "status": {"code": 1},
                            }
                        ],
                    }
                ],
            }
        ]
    }
    metric_payload = {
        "resourceMetrics": [
            {
                "resource": {
                    "attributes": [
                        {
                            "key": "service.name",
                            "value": {"stringValue": "payments-api"},
                        },
                    ]
                },
                "scopeMetrics": [
                    {
                        "scope": {"name": "prohori.exemplar.probe"},
                        "metrics": [
                            {
                                "name": "prohori_exemplar_requests",
                                "unit": "1",
                                "sum": {
                                    "aggregationTemporality": 2,
                                    "isMonotonic": True,
                                    "dataPoints": [
                                        {
                                            "attributes": [
                                                {
                                                    "key": "route",
                                                    "value": {"stringValue": "/v1/pay"},
                                                }
                                            ],
                                            "startTimeUnixNano": str(
                                                now_ns - 60_000_000_000
                                            ),
                                            "timeUnixNano": str(now_ns),
                                            "asInt": "1",
                                            "exemplars": [
                                                {
                                                    "timeUnixNano": str(now_ns),
                                                    "asInt": "1",
                                                    "spanId": span_id,
                                                    "traceId": trace_id,
                                                }
                                            ],
                                        }
                                    ],
                                },
                            }
                        ],
                    }
                ],
            }
        ]
    }

    with httpx.Client(timeout=5.0) as client:
        r_tr = client.post("http://localhost:4318/v1/traces", json=trace_payload)
        r_tr.raise_for_status()
        r_mt = client.post("http://localhost:4318/v1/metrics", json=metric_payload)
        r_mt.raise_for_status()

        # Poll API exemplar query until collector exports & Prometheus scrapes the exemplar
        deadline = time.monotonic() + 35.0
        matched = None
        last_body: dict = {}
        while time.monotonic() < deadline:
            resp = client.get(
                "http://localhost:8000/api/v1/telemetry/exemplars",
                params={
                    "service_id": "payments-api",
                    "metric": "prohori_exemplar_requests_total",
                    "minutes": 15,
                },
            )
            resp.raise_for_status()
            last_body = resp.json()
            for item in last_body.get("items", []):
                if item.get("trace_id") == trace_id and item.get("trace_available"):
                    matched = item
                    break
            if matched is not None:
                break
            time.sleep(2.0)

        out = {
            "emitted_trace_id": trace_id,
            "emitted_span_id": span_id,
            "matched_exemplar": matched,
            "response_summary": last_body,
        }
        print(json.dumps(out, indent=2))
        assert matched is not None, f"Exemplar trace not verified: {last_body}"
        assert matched["trace_available"] is True
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
