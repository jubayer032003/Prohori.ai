import os
import time
from uuid import uuid4

import httpx
import pytest

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("TELEMETRY_INTEGRATION") != "1" or not os.getenv("TEST_DATABASE_URL"),
        reason="Live API and TEST_DATABASE_URL are required",
    ),
]


def replay_fixture(client, fixture):
    response = client.post(
        "/api/v1/replay",
        headers={"Idempotency-Key": f"reliability-{uuid4().hex}"},
        json={"scenario_id": fixture},
    )
    response.raise_for_status()
    replay = response.json()["id"]
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        sessions = client.get("/api/v1/replay").json()
        run = next(row for row in sessions if row["id"] == replay)
        if run["status"] in {"completed", "degraded"}:
            assert run["status"] == "completed", run
            return replay
        time.sleep(0.25)
    pytest.fail(f"Replay {replay} did not complete")


def test_stored_counter_reset_and_gap_remain_explicit():
    with httpx.Client(
        base_url=os.getenv("PROHORI_TEST_API_URL", "http://localhost:8000"), timeout=10
    ) as client:
        replay = replay_fixture(client, "reliability-counters")
        response = client.get(
            "/api/v1/slo/counters/gateway-edge", params={"route": "edge-payment", "replay": replay}
        )
        response.raise_for_status()
        result = response.json()
        assert {gap[2] for gap in result["gaps"]} == {"counter_reset", "scrape_gap"}
        assert result["no_data_alert"]
        assert len(result["evidence_ids"]) == 8
        assert result["tiers"][0]["triggered"] is None


def test_replayed_latency_incident_and_immutable_recomputation():
    with httpx.Client(
        base_url=os.getenv("PROHORI_TEST_API_URL", "http://localhost:8000"), timeout=10
    ) as client:
        replay = replay_fixture(client, "reliability-gray")
        original_policy = client.get("/api/v1/slo/policies/gateway-edge").json()
        proposal = client.put("/api/v1/slo/policies/gateway-edge", json={"target": 0.99})
        proposal.raise_for_status()
        assert proposal.json()["dry_run"]
        assert client.get("/api/v1/slo/policies/gateway-edge").json() == original_policy
        payload = {"service": "gateway-edge", "replay": replay, "minimum": 10}
        preview = client.post("/api/v1/slo/evaluate", json=payload)
        preview.raise_for_status()
        measured = preview.json()
        assert measured["window"]["state"] == "valid"
        assert (measured["window"]["eligible"], measured["window"]["failed"]) == (20, 0)
        assert measured["latency"]["sli"] == "0.75"
        assert measured["tiers"][0]["triggered"] is None
        assert measured["budget"]["allowed"] is None
        assert measured["detection"] == {"condition": "latency_objective", "severity": "SEV-2"}
        assert "incident_id" not in measured
        response = client.post("/api/v1/slo/evaluate", json={**payload, "dry_run": False})
        response.raise_for_status()
        recorded = response.json()
        repeated = client.post("/api/v1/slo/evaluate", json={**payload, "dry_run": False}).json()
        assert recorded == repeated
        identity = recorded["incident_id"]
        incident = client.get(f"/api/v1/incidents/{identity}").json()
        assert incident["status"] == "DETECTED"
        assert incident["attribution"] == "pending"
        assert incident["evaluation"]["id"] == recorded["id"]
        evidence_id = recorded["evidence_ids"][0]
        assert client.get(f"/api/v1/evidence/{evidence_id}").json()["id"] == evidence_id
        new = client.post("/api/v1/slo/evaluate", json={**payload, "target": 0.99}).json()
        assert new["policy_version"] != recorded["policy_version"]
        assert new["window"]["sli"] == recorded["window"]["sli"] == "1"
        assert client.get(f"/api/v1/slo/evaluations/{recorded['id']}").json() == recorded
