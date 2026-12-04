from contextlib import asynccontextmanager
from unittest.mock import AsyncMock

import pytest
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


def test_system_status_keeps_provider_health_unknown_when_database_is_unavailable() -> None:
    with client() as api:
        response = api.get("/api/v1/system/status")
    assert response.status_code == 200
    body = response.json()
    assert body["service_count"] is None
    assert body["components"]["telemetry"] == "implemented"
    assert body["components"]["reasoning"] == "unknown"
    assert body["components"]["remediation"] == "disabled"


@pytest.mark.parametrize(
    ("observation", "simulator_enabled", "reasoning", "remediation"),
    [
        ({"status": "available"}, False, "operational", "disabled"),
        (None, True, "configured", "enabled"),
        ({"status": "timeout"}, False, "unavailable", "disabled"),
    ],
)
def test_system_status_reads_provider_health_and_remediation_availability(
    monkeypatch, observation, simulator_enabled, reasoning, remediation
) -> None:
    class AvailableDatabase(UnavailableDatabase):
        async def ready(self) -> bool:
            return True

        @asynccontextmanager
        async def session(self):
            yield None

    settings = Settings(
        _env_file=None,
        environment="development",
        reasoning_provider="groq",
        groq_api_key="test-key",
        remediation_simulator_enabled=simulator_enabled,
    )
    app = create_app(settings, AvailableDatabase())
    monkeypatch.setattr("prohori.api.app.SqlServiceRepository.count", AsyncMock(return_value=8))
    store = app.state.agent.store
    monkeypatch.setattr(store, "provider_observation", AsyncMock(return_value=observation))
    monkeypatch.setattr(store, "rate_limit_state", AsyncMock(return_value=None))

    with TestClient(app) as api:
        response = api.get("/api/v1/system/status")
    assert response.status_code == 200
    body = response.json()
    assert body["service_count"] == 8
    assert body["components"]["reasoning"] == reasoning
    assert body["components"]["remediation"] == remediation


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


def test_topology_and_audit_events_endpoints(monkeypatch) -> None:
    from prohori.domain.entities import Service
    from prohori.domain.value_objects import ServiceId

    class AvailableDatabase(UnavailableDatabase):
        async def ready(self) -> bool:
            return True

        @asynccontextmanager
        async def session(self):
            yield None

    app = create_app(Settings(_env_file=None), AvailableDatabase())
    monkeypatch.setattr(
        "prohori.api.app.SqlServiceRepository.list",
        AsyncMock(
            return_value=[
                Service(
                    id=ServiceId("gateway-edge"),
                    name="Edge gateway",
                    owning_team="TEAM-EDGE",
                    edge_path=True,
                    critical_path=True,
                )
            ]
        ),
    )
    monkeypatch.setattr(
        "prohori.adapters.persistence.platform.PlatformStore.dependencies",
        AsyncMock(
            return_value=[
                {
                    "upstream_id": "gateway-edge",
                    "downstream_id": "payments-api",
                    "route": "edge-payment",
                    "user_visible": True,
                }
            ]
        ),
    )
    monkeypatch.setattr(
        "prohori.adapters.persistence.platform.PlatformStore.audit_events",
        AsyncMock(
            return_value=[
                {
                    "sequence": 7,
                    "event_id": "evt-7",
                    "aggregate_id": "incident-1",
                    "aggregate_version": 1,
                    "event_type": "incident_detected",
                    "correlation_id": "corr-1",
                    "causation_id": None,
                    "occurred_at": "2026-12-05T00:00:00+00:00",
                    "payload": {"severity": "SEV-1"},
                }
            ]
        ),
    )

    with TestClient(app) as api:
        topo = api.get("/api/v1/services/topology")
        audit = api.get("/api/v1/platform/audit-events?limit=25")
        invalid = api.get("/api/v1/platform/audit-events?limit=500")
    assert topo.status_code == 200
    assert topo.json()["services"][0]["id"] == "gateway-edge"
    assert topo.json()["dependencies"][0]["route"] == "edge-payment"
    assert audit.status_code == 200
    assert audit.json()["items"][0]["event_id"] == "evt-7"
    assert invalid.status_code == 422

    with client() as offline:
        assert offline.get("/api/v1/services/topology").status_code == 503
        assert offline.get("/api/v1/platform/audit-events").status_code == 503
