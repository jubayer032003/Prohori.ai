"""Controlled multi-service live OTLP monitoring pilot (DEFER-002 / DEFER-012 / DEFER-014)."""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx


def main() -> int:
    boundary = datetime.now(UTC).replace(second=0, microsecond=0) + timedelta(minutes=1)
    time.sleep(max(0.0, (boundary - datetime.now(UTC)).total_seconds()) + 0.15)
    uid = uuid4().hex
    records = []
    plan = [
        ("gateway-edge", 0, 120),
        ("payments-api", 0, 120),
        ("kyc-service", 90, 120),
        ("fx-rates-service", 0, 120),
    ]
    for svc, fails, total in plan:
        for minute in range(60):
            records.append(
                {
                    "kind": "coverage",
                    "event_id": f"{uid}:{svc}:cov:{minute}",
                    "service": svc,
                    "route": "*",
                    "schema_version": 1,
                    "occurred_at": (boundary - timedelta(minutes=minute)).isoformat(),
                    "complete_seconds": 60,
                }
            )
        for idx in range(total):
            failed = idx < fails
            records.append(
                {
                    "kind": "request",
                    "event_id": f"{uid}:{svc}:req:{idx}",
                    "service": svc,
                    "route": "/v1/op",
                    "schema_version": 1,
                    "occurred_at": (
                        boundary - timedelta(seconds=10 + (idx % 40))
                    ).isoformat(),
                    "request_id": f"{uid}:{svc}:req:{idx}",
                    "attempt_number": 1,
                    "final": True,
                    "outcome": "error" if failed else "success",
                    "http_status": 503 if failed else 200,
                    "latency_ms": 45,
                }
            )
    now_ns = time.time_ns()
    otlp = {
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
                                "timeUnixNano": str(now_ns + idx),
                                "body": {"stringValue": json.dumps(rec)},
                            }
                            for idx, rec in enumerate(records)
                        ]
                    }
                ],
            }
        ]
    }
    with httpx.Client(timeout=15.0, trust_env=False) as client:
        resp = client.post("http://localhost:4318/v1/logs", json=otlp)
        resp.raise_for_status()
        assert not resp.json().get("partialSuccess", {}).get("rejectedLogRecords")

        target_svcs = {
            "gateway-edge",
            "payments-api",
            "kyc-service",
            "fx-rates-service",
        }
        found: dict[str, dict] = {}
        deadline = time.monotonic() + 65.0
        while time.monotonic() < deadline and set(found) != target_svcs:
            mon = client.get("http://localhost:8000/api/v1/slo/monitoring").json()
            for job in mon["jobs"]:
                if (
                    job["service_id"] in target_svcs
                    and datetime.fromisoformat(job["scheduled_at"]) == boundary
                    and job.get("evaluation_id")
                ):
                    found[job["service_id"]] = job
            if set(found) != target_svcs:
                time.sleep(1.5)

        mon_final = client.get("http://localhost:8000/api/v1/slo/monitoring").json()
        results = {}
        for svc, job in sorted(found.items()):
            ev = client.get(
                f"http://localhost:8000/api/v1/slo/evaluations/{job['evaluation_id']}"
            ).json()
            fin = datetime.fromisoformat(job["finished_at"])
            sch = datetime.fromisoformat(job["scheduled_at"])
            results[svc] = {
                "evaluation_id": job["evaluation_id"],
                "lag_seconds": round((fin - sch).total_seconds(), 2),
                "eligible": ev["window"]["eligible"],
                "failed": ev["window"]["failed"],
                "incident_id": ev.get("incident_id"),
                "detection": ev.get("detection"),
            }
        platform_h = client.get("http://localhost:8000/api/v1/platform/health").json()
        print(
            json.dumps(
                {
                    "observations_injected": len(records),
                    "scheduled_boundary": boundary.isoformat(),
                    "ingestion": mon_final["ingestion"],
                    "service_results": results,
                    "notifications_total": len(mon_final["notifications"]),
                    "worker_heartbeat_age_seconds": platform_h.get("worker", {}).get(
                        "heartbeat_age_seconds"
                    ),
                },
                indent=2,
            )
        )
        assert set(found) == target_svcs
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
