from fastapi.testclient import TestClient

from prohori.api.app import create_app
from prohori.config import Settings


class ReadyMemoryDatabase:
    async def ready(self) -> bool:
        return True

    async def schema_status(self) -> str:
        return "ready"

    async def close(self) -> None:
        return None


def test_scenario_lab_launch_requires_valid_operator_token() -> None:
    settings = Settings(
        _env_file=None,
        environment="development",
        investigation_demo_token="unit-test-operator-token-long-enough",
    )
    with TestClient(create_app(settings, ReadyMemoryDatabase())) as client:
        denied = client.post(
            "/api/v1/scenario-lab/runs",
            json={"scenario_id": "A", "reasoning_mode": "deterministic"},
            headers={"Idempotency-Key": "test-idempotency-1234"},
        )
        assert denied.status_code == 403


def test_scenario_lab_rejects_invalid_scenario_id_shape() -> None:
    settings = Settings(
        _env_file=None,
        environment="development",
        investigation_demo_token="unit-test-operator-token-long-enough",
    )
    with TestClient(create_app(settings, ReadyMemoryDatabase())) as client:
        bad = client.post(
            "/api/v1/scenario-lab/runs",
            json={"scenario_id": "Z", "reasoning_mode": "deterministic"},
            headers={
                "Idempotency-Key": "test-idempotency-5678",
                "X-Operator-Token": "unit-test-operator-token-long-enough",
            },
        )
        assert bad.status_code == 422
