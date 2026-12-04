import hashlib
import json
import os
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
import pytest

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("MONITORING_HISTORY") != "1" or not os.getenv("TEST_DATABASE_URL"),
        reason="Requires Compose, mounted fixture directory and TEST_DATABASE_URL",
    ),
]
ORIGIN = datetime(2026, 1, 1, tzinfo=UTC)


def record(kind, at, **attrs):
    return {
        "kind": kind,
        "service_id": "gateway-edge",
        "original_timestamp": at.isoformat(),
        "attributes": {"route": "edge-payment", **attrs},
    }


def queue(client, records):
    fixture_root = Path(__file__).resolve().parents[3] / "fixtures"
    with TemporaryDirectory(dir=fixture_root, prefix="phase31-") as directory:
        path = Path(directory)
        raw = json.dumps(records).encode()
        (path / "dataset.json").write_bytes(raw)
        (path / "manifest.json").write_text(
            json.dumps(
                {
                    "id": path.name,
                    "title": path.name,
                    "provenance": "synthetic",
                    "dataset": "dataset.json",
                    "sha256": hashlib.sha256(raw).hexdigest(),
                    "limits": ["Historical development data, not a live observation stream"],
                }
            ),
            encoding="utf-8",
        )
        response = client.post(
            "/api/v1/replay",
            json={"scenario_id": path.name},
            headers={"Idempotency-Key": path.name},
        )
        response.raise_for_status()
        identity = response.json()["id"]
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            for run in client.get("/api/v1/replay").json():
                if run["id"] == identity and run["status"] in {"completed", "degraded"}:
                    assert run["status"] == "completed", run
                    assert run["checkpoint"] == len(records)
                    return run
            time.sleep(1)
        pytest.fail("Historical replay did not finish")


def test_72h_persisted_counter_history_and_30d_budgets():
    address = os.getenv("PROHORI_TEST_API_URL", "http://localhost:8000")
    with httpx.Client(base_url=address, timeout=15) as client:
        started = time.monotonic()
        run = queue(
            client,
            [
                record(
                    "request_counter",
                    ORIGIN + timedelta(minutes=i),
                    total=i * 100,
                    failed=i * 2,
                    counter_contract="eligible-v1",
                )
                for i in range(4321)
            ],
        )
        found = client.get(
            "/api/v1/slo/counters/gateway-edge",
            params={"route": "edge-payment", "replay": run["id"]},
        )
        found.raise_for_status()
        data = found.json()
        assert len(data["evidence_ids"]) == 4321
        assert all(t["triggered"] for t in data["tiers"])
        assert data["tiers"][-1]["long"]["eligible"] == 432000
        assert data["tiers"][-1]["long"]["burn"] == "20"
        print(
            "72h replay",
            run["id"],
            "samples",
            len(data["evidence_ids"]),
            "elapsed_seconds",
            round(time.monotonic() - started, 2),
        )
        hour = timedelta(hours=1)
        budget_rows = [
            record(
                "request",
                ORIGIN + i * hour,
                request_id=f"hour-{i}",
                attempt_number=1,
                final=True,
                outcome="error" if i < 2 else "success",
            )
            for i in range(720)
        ]
        budget_rows.append(record("coverage", ORIGIN + 720 * hour, complete_seconds=30 * 86400))
        budget_run = queue(client, budget_rows)
        for method in ("occurrences", "timeslices"):
            response = client.post(
                "/api/v1/slo/evaluate",
                json={
                    "service": "gateway-edge",
                    "replay": budget_run["id"],
                    "minimum": 1,
                    "method": method,
                    "slice_minutes": 60,
                    "dry_run": False,
                },
            )
            response.raise_for_status()
            result = response.json()
            budget = result["budget"]
            assert budget["window"]["complete"]
            assert budget["population"] == 720 and budget["observed_failures"] == 2
            assert budget["allowed"] == "0.72" and budget["remaining"] == "-1.28"
            assert budget["exhausted"]
            print("30d replay", budget_run["id"], method, result["id"], budget["remaining"])
        changed = client.post(
            "/api/v1/slo/evaluate",
            json={
                "service": "gateway-edge",
                "replay": budget_run["id"],
                "minimum": 1,
                "method": "timeslices",
                "slice_minutes": 60,
                "target": 0.99,
                "dry_run": False,
            },
        )
        changed.raise_for_status()
        assert changed.json()["budget"]["allowed"] == "7.2"
        assert changed.json()["budget"]["remaining"] == "5.2"
        assert client.get(f"/api/v1/slo/evaluations/{result['id']}").json() == result


def test_six_replica_replay_preserves_localized_impact():
    address = os.getenv("PROHORI_TEST_API_URL", "http://localhost:8000")
    end = ORIGIN + timedelta(minutes=5)
    records = [record("coverage", end, complete_seconds=300)]
    for index in range(6):
        pod = f"replica-{index}"
        records.extend(
            [
                record("coverage", end, complete_seconds=300, pod=pod),
                record(
                    "request",
                    ORIGIN,
                    request_id=f"pod-request-{index}",
                    attempt_number=1,
                    final=True,
                    pod=pod,
                    outcome="error" if index == 0 else "success",
                ),
            ]
        )
    with httpx.Client(base_url=address, timeout=15) as client:
        run = queue(client, records)
        response = client.post(
            "/api/v1/slo/evaluate",
            json={
                "service": "gateway-edge",
                "replay": run["id"],
                "dry_run": False,
            },
        )
        response.raise_for_status()
        result = response.json()
        assert result["window"]["failed"] == 1
        assert result["window"]["eligible"] == 6
        assert result["detection"]["severity"] == "SEV-2"
        assert result["tiers"][0]["triggered"] is None
        replicas = {r["id"]: r["state"] for r in result["impact"]["replicas"]}
        assert replicas == {
            "replica-0": "affected",
            **{f"replica-{i}": "healthy" for i in range(1, 6)},
        }
        print("six replica replay", run["id"], result["id"], result["incident_id"])
