import json
import secrets
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx

nonce = secrets.token_hex(8)
trace = secrets.token_hex(16)
span = secrets.token_hex(8)
now = datetime.now(UTC)
end = now + timedelta(seconds=35)
scope = "ledger-write"
at = now - timedelta(seconds=1)
nanos = lambda value: str(int(value.timestamp() * 1e9))
keys = {
    "request_id": f"p4-live-{nonce}",
    "route": scope,
    "upstream_service": "ledger-service",
}


def attrs(values):
    return [
        {
            "key": k,
            "value": {"intValue": str(v)} if isinstance(v, int) else {"stringValue": v},
        }
        for k, v in values.items()
    ]


def rsrc(service):
    return {"attributes": attrs({"service.name": service})}


def transmit(client, signal, payload):
    client.post(f"http://127.0.0.1:14318/v1/{signal}", json=payload).raise_for_status()


with httpx.Client(timeout=10) as c:
    trigger = {
        "reporter": "source",
        "response_flags": "UO",
        "status_code": 503,
        "object_kind": "DestinationRule",
        "object_name": "ledger-service",
        "object_namespace": "payments",
        "trace_id": trace,
    }
    transmit(
        c,
        "logs",
        {
            "resourceLogs": [
                {
                    "resource": rsrc("payments-api"),
                    "scopeLogs": [
                        {
                            "logRecords": [
                                {
                                    "timeUnixNano": nanos(at),
                                    "traceId": trace,
                                    "spanId": span,
                                    "severityNumber": 17,
                                    "body": {"stringValue": json.dumps(keys | trigger)},
                                }
                            ]
                        }
                    ],
                }
            ]
        },
    )
    transmit(
        c,
        "traces",
        {
            "resourceSpans": [
                {
                    "resource": rsrc("payments-api"),
                    "scopeSpans": [
                        {
                            "spans": [
                                {
                                    "traceId": trace,
                                    "spanId": span,
                                    "name": "ledger-call",
                                    "kind": 3,
                                    "startTimeUnixNano": nanos(at),
                                    "endTimeUnixNano": nanos(now),
                                    "status": {"code": 2},
                                    "attributes": attrs(keys | {"status_code": 503}),
                                }
                            ]
                        }
                    ],
                }
            ]
        },
    )
    transmit(
        c,
        "metrics",
        {
            "resourceMetrics": [
                {
                    "resource": rsrc("payments-api"),
                    "scopeMetrics": [
                        {
                            "metrics": [
                                {
                                    "name": "upstream_rq_pending_overflow",
                                    "gauge": {
                                        "dataPoints": [
                                            {
                                                "attributes": attrs(keys),
                                                "timeUnixNano": nanos(now),
                                                "asDouble": 19,
                                            }
                                        ]
                                    },
                                }
                            ]
                        }
                    ],
                }
            ]
        },
    )
    observation = []
    for minute in range(60):
        observation.append(
            {
                "kind": "coverage",
                "event_id": f"{nonce}:coverage:{minute}",
                "service": "payments-api",
                "route": scope,
                "schema_version": 1,
                "occurred_at": (end - timedelta(minutes=minute)).isoformat(),
                "complete_seconds": 60,
            }
        )
    for index in range(120):
        observation.append(
            {
                "kind": "request",
                "event_id": f"{nonce}:request:{index}",
                "service": "payments-api",
                "route": scope,
                "schema_version": 1,
                "occurred_at": (now - timedelta(seconds=10 + index % 10)).isoformat(),
                "request_id": f"{nonce}:request:{index}",
                "attempt_number": 1,
                "final": True,
                "outcome": "error",
                "http_status": 503,
                "latency_ms": 65,
                "merchant_id": "phase4-dev-merchant",
            }
        )
    time.sleep(max(0, (end - datetime.now(UTC)).total_seconds() + 1))
    ingest = time.time_ns()
    transmit(
        c,
        "logs",
        {
            "resourceLogs": [
                {
                    "resource": rsrc("prohori-observation-source"),
                    "scopeLogs": [
                        {
                            "logRecords": [
                                {
                                    "timeUnixNano": str(ingest + i),
                                    "body": {"stringValue": json.dumps(row)},
                                }
                                for i, row in enumerate(observation)
                            ]
                        }
                    ],
                }
            ]
        },
    )
    print("Submitted live development telemetry", nonce, flush=True)
    time.sleep(max(0, (end - datetime.now(UTC)).total_seconds() + 21))
    api = "http://127.0.0.1:18000/api/v1"

    def get(path):
        return c.get(api + path).raise_for_status().json()

    def post(path, body):
        return (
            c.post(
                api + path,
                json=body,
                headers={"Idempotency-Key": secrets.token_hex(16)},
            )
            .raise_for_status()
            .json()
        )

    outcome = post(
        "/slo/evaluate",
        {
            "service": "payments-api",
            "route": scope,
            "end": end.isoformat(),
            "merchant_minimum": 10,
            "dry_run": False,
        },
    )
    print(
        "Evaluation",
        outcome["id"],
        outcome.get("incident_id"),
        outcome.get("detection"),
        outcome["window"]["eligible"],
        flush=True,
    )
    incident = outcome["incident_id"]
    started = post(f"/incidents/{incident}/investigate", {})
    deadline = time.monotonic() + 50
    while time.monotonic() < deadline:
        found = get(f"/investigations/{started['id']}")
        if found["status"] not in ("queued", "running"):
            Path("tmp/phase71/investigation.json").write_text(
                json.dumps(found, indent=2)
            )
            print(
                "Live result",
                found["id"],
                found["status"],
                found.get("decision", {}).get("proposal"),
                flush=True,
            )
            print(
                "Live coverage",
                [
                    (item["source"], item["count"], item["status"], item["reason"])
                    for item in found.get("correlation", {}).get("coverage", [])
                ],
                flush=True,
            )
            print(
                "Live refs",
                [
                    (item["kind"], item["id"])
                    for item in found.get("correlation", {}).get("signals", [])
                ],
                flush=True,
            )
            break
        time.sleep(1)
    else:
        raise TimeoutError("Investigation remained pending")
