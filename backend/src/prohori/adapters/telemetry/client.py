from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import httpx

from prohori.adapters.fixtures.loader import FixtureLoader
from prohori.adapters.telemetry.resilience import ResilientCall
from prohori.config import Settings


class TelemetryGateway:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.guard = ResilientCall()

    async def _get(self, url: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        async def operation() -> dict[str, Any]:
            async with httpx.AsyncClient(timeout=self.settings.telemetry_timeout_seconds) as client:
                response = await client.get(url, params=params)
                response.raise_for_status()
                return response.json()

        return await self.guard.run(operation, retries=1)

    async def status(self) -> dict[str, dict[str, Any]]:
        targets = {
            "prometheus": f"{self.settings.prometheus_url}/-/ready",
            "loki": f"{self.settings.loki_url}/ready",
            "tempo": f"{self.settings.tempo_url}/ready",
        }
        result: dict[str, dict[str, Any]] = {}
        async with httpx.AsyncClient(timeout=self.settings.telemetry_timeout_seconds) as client:
            for name, url in targets.items():
                try:
                    response = await client.get(url)
                    result[name] = {
                        "status": "ready" if response.is_success else "degraded",
                        "code": response.status_code,
                    }
                except httpx.HTTPError as exc:
                    result[name] = {"status": "unavailable", "error": type(exc).__name__}
        result["collector"] = await self._collector_status()
        return result

    async def observation_logs(
        self, selector: str, start_ns: int, end_ns: int, limit: int
    ) -> list[tuple[str, str]]:
        data = await self._get(
            f"{self.settings.loki_url}/loki/api/v1/query_range",
            {
                "query": selector,
                "start": start_ns,
                "end": end_ns,
                "limit": limit,
                "direction": "forward",
            },
        )
        if data.get("status") != "success" or data["data"].get("resultType") != "streams":
            raise ValueError("Loki observation query did not return streams")
        return [
            (entry[0], entry[1])
            for stream in data["data"]["result"]
            for entry in stream["values"]
            if stream["stream"].get("prohori_provenance")
            not in {"synthetic", "specification-derived", "official"}
        ]

    async def _collector_status(self) -> dict[str, Any]:
        url = self.settings.otlp_http_endpoint.replace(":4318", ":13133")
        try:
            async with httpx.AsyncClient(timeout=self.settings.telemetry_timeout_seconds) as client:
                response = await client.get(url)
            return {
                "status": "ready" if response.is_success else "degraded",
                "code": response.status_code,
            }
        except httpx.HTTPError as exc:
            return {"status": "unavailable", "error": type(exc).__name__}

    async def collector_ready(self) -> bool:
        return (await self._collector_status())["status"] == "ready"

    async def metrics(self, service_id: str, start: datetime, end: datetime) -> dict[str, Any]:
        if self.settings.metrics_provider == "fixture":
            return self._fixture("metric", service_id)
        query = f'prohori_request_total{{service_name="{service_id}"}}'
        data = await self._get(
            f"{self.settings.prometheus_url}/api/v1/query_range",
            {"query": query, "start": start.timestamp(), "end": end.timestamp(), "step": "15s"},
        )
        return self._result("prometheus", query, data.get("data", {}).get("result", []))

    async def logs(self, service_id: str, start: datetime, end: datetime) -> dict[str, Any]:
        if self.settings.logs_provider == "fixture":
            return self._fixture("log", service_id)
        query = f'{{service_name="{service_id}"}}'
        data = await self._get(
            f"{self.settings.loki_url}/loki/api/v1/query_range",
            {
                "query": query,
                "start": int(start.timestamp() * 1_000_000_000),
                "end": int(end.timestamp() * 1_000_000_000),
                "limit": self.settings.telemetry_query_limit,
                "direction": "backward",
            },
        )
        return self._result("loki", query, data.get("data", {}).get("result", []))

    async def traces(self, service_id: str, start: datetime, end: datetime) -> dict[str, Any]:
        if self.settings.traces_provider == "fixture":
            return self._fixture("trace", service_id)
        query = f'{{ resource.service.name = "{service_id}" }}'
        data = await self._get(
            f"{self.settings.tempo_url}/api/search",
            {
                "q": query,
                "start": int(start.timestamp()),
                "end": int(end.timestamp()),
                "limit": min(self.settings.telemetry_query_limit, 100),
            },
        )
        return self._result("tempo", query, data.get("traces", []))

    def _fixture(self, kind: str, service_id: str) -> dict[str, Any]:
        fixture = FixtureLoader(self.settings.fixture_root).load("scenario-a")
        items = [
            record
            for record in fixture.records
            if record["kind"] == kind and record["service_id"] == service_id
        ]
        return self._result(
            "fixture", f"scenario-a:{kind}:{service_id}", items, fixture.manifest["provenance"]
        )

    @staticmethod
    def _result(
        source: str, query: str, items: list[Any], provenance: str = "live"
    ) -> dict[str, Any]:
        gaps = (
            []
            if items
            else [
                {
                    "source": source,
                    "reason": "no matching evidence",
                    "retryable": source != "fixture",
                }
            ]
        )
        return {
            "source": source,
            "query": query,
            "provenance": provenance,
            "retrieved_at": datetime.now(UTC).isoformat(),
            "items": items,
            "gaps": gaps,
        }
