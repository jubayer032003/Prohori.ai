import json
import os
import time
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import pytest

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("MONITORING_INTEGRATION") != "1" or not os.getenv("TEST_DATABASE_URL"),
        reason="Requires opt-in Collector, monitoring worker and TEST_DATABASE_URL",
    ),
]
SERVICE = os.getenv("MONITORING_TEST_SERVICE", "gateway-edge")


def inject(client, service, boundary, failed, identity):
    records = []
    for minute in range(60):
        at = boundary - timedelta(minutes=minute)
        records.append(
            {
                "kind": "coverage",
                "event_id": f"{identity}:coverage:{minute}",
                "service": service,
                "route": "*",
                "schema_version": 1,
                "occurred_at": at.isoformat(),
                "complete_seconds": 60,
            }
        )
    for index in range(120):
        at = boundary - timedelta(seconds=10 + index % 40)
        failed_request = index < failed
        records.append(
            {
                "kind": "request",
                "event_id": f"{identity}:request:{index}",
                "service": service,
                "route": "autonomy-probe",
                "schema_version": 1,
                "occurred_at": at.isoformat(),
                "request_id": f"{identity}:request:{index}",
                "attempt_number": 1,
                "final": True,
                "outcome": "error" if failed_request else "success",
                "http_status": 503 if failed_request else 200,
                "latency_ms": 50,
            }
        )
    now = time.time_ns()
    payload = {
        "resourceLogs": [
            {
                "resource": {
                    "attributes": [
                        {
                            "key": "service.name",
                            "value": {"stringValue": "prohori-observation-source"},
                        }
                    ]
                },
                "scopeLogs": [
                    {
                        "logRecords": [
                            {
                                "timeUnixNano": str(now + index),
                                "body": {"stringValue": json.dumps(record)},
                            }
                            for index, record in enumerate(records)
                        ]
                    }
                ],
            }
        ]
    }
    endpoint = os.getenv("MONITORING_OTLP_URL", "http://localhost:4318")
    response = client.post(f"{endpoint}/v1/logs", json=payload)
    response.raise_for_status()
    assert not response.json().get("partialSuccess", {}).get("rejectedLogRecords"), response.text


def wait_until(callback, seconds=45):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        result = callback()
        if result:
            return result
        time.sleep(1)
    pytest.fail("Timed out waiting for the monitoring acceptance condition")


def test_collector_to_loki_to_scheduled_incident_to_notification():
    address = os.getenv("PROHORI_TEST_API_URL", "http://localhost:8000")
    identity = uuid4().hex
    with httpx.Client(base_url=address, timeout=10) as client:
        status = client.get("/api/v1/slo/monitoring").json()
        assert SERVICE in status["scheduled_services"] and status["ingestion_enabled"]
        assert status["interval_seconds"] == 60
        incident_id = None
        for step, failures in enumerate((0, 100, 100)):
            boundary = datetime.now(UTC).replace(second=0, microsecond=0) + timedelta(minutes=1)
            time.sleep(max(0, (boundary - datetime.now(UTC)).total_seconds()) + 0.15)
            inject(client, SERVICE, boundary, failures, f"{identity}:{step}")
            if failures:
                inject(client, SERVICE, boundary, failures, f"{identity}:{step}")

            def evaluation_id(boundary=boundary):
                data = client.get("/api/v1/slo/monitoring").json()
                for row in data["jobs"]:
                    if (
                        row["service_id"] == SERVICE
                        and datetime.fromisoformat(row["scheduled_at"]) == boundary
                    ):
                        assert row["status"] != "failed", row
                        return row["evaluation_id"]
                return None

            result_id = wait_until(evaluation_id)
            result = client.get(f"/api/v1/slo/evaluations/{result_id}").json()
            assert result["trigger_source"] == "scheduled"
            assert result["window"]["failed"] == failures * step
            assert result["window"]["complete"]
            if not failures:
                assert result["detection"] is None
                continue
            assert result["tiers"][0]["triggered"] is True
            assert result["window"]["eligible"] == 120 * (step + 1)
            assert result["detection"]["severity"] == "SEV-1"
            if incident_id:
                assert result["incident_id"] == incident_id
            else:
                incident_id = result["incident_id"]
            assert client.get(f"/api/v1/evidence/{result['evidence_ids'][0]}").status_code == 200
            print(
                "scheduled",
                result_id,
                "incident",
                incident_id,
                "failures",
                result["window"]["failed"],
            )
        receipt = wait_until(
            lambda: next(
                (
                    n
                    for n in client.get("/api/v1/slo/monitoring").json()["notifications"]
                    if n["incident_id"] == incident_id and n["status"] == "delivered"
                ),
                None,
            )
        )
        assert receipt["attempts"] == 1
        print("delivery", receipt["id"], receipt["delivered_at"])
