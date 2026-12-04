import asyncio
import json
from pathlib import Path

import pytest

from prohori.adapters.fixtures.loader import FixtureLoader
from prohori.adapters.telemetry.acl import normalize_attributes
from prohori.adapters.telemetry.client import TelemetryGateway
from prohori.adapters.telemetry.ports import FixtureTelemetryQuery, build_query_adapters
from prohori.adapters.telemetry.resilience import CircuitState, ResilientCall
from prohori.config import Settings


def test_fixture_loader_validates_checksum_and_provenance() -> None:
    root = Path(__file__).parents[3] / "fixtures"
    fixture = FixtureLoader(root).load("scenario-a")
    assert fixture.report.valid
    assert fixture.manifest["provenance"] == "specification-derived"
    assert {record["kind"] for record in fixture.records} == {
        "metric",
        "log",
        "trace",
        "request",
        "change",
    }


def test_fixture_loader_rejects_checksum_mismatch(tmp_path: Path) -> None:
    directory = tmp_path / "probe"
    directory.mkdir()
    (directory / "dataset.json").write_text("[]", encoding="utf-8")
    (directory / "manifest.json").write_text(
        json.dumps(
            {
                "id": "probe",
                "provenance": "synthetic",
                "dataset": "dataset.json",
                "sha256": "wrong",
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="checksum"):
        FixtureLoader(tmp_path).load("probe")


def test_acl_preserves_raw_values_and_reports_conflicts() -> None:
    normalized = normalize_attributes(
        {"http.method": "POST", "http.request.method": "GET", "http.target": "/payments"}
    )
    assert normalized.raw["http.method"] == "POST"
    assert normalized.values["url.path"] == "/payments"
    assert normalized.conflicts == ("http.request.method",)


async def test_circuit_breaker_fails_closed_after_budget() -> None:
    guard = ResilientCall(failure_threshold=2, recovery_seconds=60)

    async def fail() -> None:
        raise RuntimeError("down")

    for _ in range(2):
        with pytest.raises(RuntimeError, match="down"):
            await guard.run(fail, retries=0)
    assert guard.state == CircuitState.OPEN
    with pytest.raises(RuntimeError, match="circuit"):
        await guard.run(lambda: asyncio.sleep(0), retries=0)


async def test_each_signal_can_switch_to_fixture_provider_without_fallback() -> None:
    root = Path(__file__).parents[3] / "fixtures"
    settings = Settings(
        _env_file=None,
        fixture_root=str(root),
        metrics_provider="fixture",
        logs_provider="fixture",
        traces_provider="fixture",
    )
    adapters = build_query_adapters(settings, TelemetryGateway(settings))
    assert all(isinstance(adapter, FixtureTelemetryQuery) for adapter in adapters)
