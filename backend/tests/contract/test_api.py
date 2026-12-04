from fastapi.testclient import TestClient

from prohori.api.app import create_app
from prohori.config import Settings


class UnavailableDatabase:
    async def ready(self) -> bool:
        return False

    async def close(self) -> None:
        return None


def client() -> TestClient:
    return TestClient(create_app(Settings(_env_file=None), UnavailableDatabase()))


def test_health_is_process_liveness_and_does_not_require_database() -> None:
    with client() as api:
        response = api.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "alive"}


def test_readiness_reports_required_dependency_failure() -> None:
    with client() as api:
        response = api.get("/ready")
    assert response.status_code == 503
    assert response.json()["detail"]["dependencies"] == {"database": "unavailable"}


def test_system_status_reports_implemented_telemetry_without_fabricating_reasoning() -> None:
    with client() as api:
        response = api.get("/api/v1/system/status")
    assert response.status_code == 200
    body = response.json()
    assert body["service_count"] is None
    assert body["components"]["telemetry"] == "implemented"
    assert body["components"]["reasoning"] == "not-yet-configured"


def test_slo_endpoint_exposes_part_two_corrected_policy() -> None:
    with client() as api:
        response = api.get("/api/v1/config/slo")
    assert response.status_code == 200
    body = response.json()
    assert body["corrected_specification"] is True
    assert len(body["burn_rate_tiers"]) == 4


def test_strict_readiness_rejects_pending_schema_and_identifies_replica() -> None:
    class MigratingDatabase(UnavailableDatabase):
        async def schema_status(self) -> str:
            return "migration_required"

    settings = Settings(_env_file=None, strict_readiness=True, instance_id="test-replica")
    with TestClient(create_app(settings, MigratingDatabase())) as api:
        assert api.get("/health").status_code == 200
        response = api.get("/ready")
    assert response.status_code == 503
    assert response.headers["X-Prohori-Instance"] == "test-replica"
    assert response.json()["detail"]["dependencies"] == {"database": "migration_required"}
