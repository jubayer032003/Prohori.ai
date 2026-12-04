import os
import time
from uuid import uuid4

import httpx
import pytest

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("TELEMETRY_INTEGRATION") != "1",
        reason="TELEMETRY_INTEGRATION=1 not configured",
    ),
]


def test_replay_reaches_all_three_signal_backends() -> None:
    api = os.getenv("PROHORI_TEST_API_URL", "http://localhost:8000")
    key = f"integration-{uuid4().hex}"
    with httpx.Client(timeout=10) as client:
        response = client.post(
            f"{api}/api/v1/replay",
            headers={"Idempotency-Key": key},
            json={"scenario_id": "scenario-a"},
        )
        response.raise_for_status()
        session_id = response.json()["id"]
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            sessions = client.get(f"{api}/api/v1/replay").json()
            session = next(item for item in sessions if item["id"] == session_id)
            if session["status"] in {"completed", "degraded"}:
                break
            time.sleep(0.5)
        assert session["status"] == "completed", session
        for signal in ("metrics", "logs", "traces"):
            signal_deadline = time.monotonic() + 15
            while time.monotonic() < signal_deadline:
                result = client.get(
                    f"{api}/api/v1/telemetry/{signal}",
                    params={"service_id": "gateway-edge", "minutes": 15},
                ).json()
                if result["items"]:
                    break
                time.sleep(0.5)
            assert result["items"], {signal: result}
        correlation = client.get(f"{api}/api/v1/correlation/req-a-0001").json()
        assert correlation["join"] == "exact"
        assert correlation["gaps"] == []
