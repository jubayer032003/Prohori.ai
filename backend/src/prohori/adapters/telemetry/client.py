from __future__ import annotations

import asyncio
import base64
import re
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit

import httpx

from prohori.adapters.fixtures.loader import FixtureLoader
from prohori.adapters.telemetry.resilience import ResilientCall
from prohori.config import Settings


class TelemetryGateway:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.guards: dict[str, ResilientCall] = {}

    async def _get(
        self, url: str, params: dict[str, Any] | None = None, *, missing_allowed: bool = False
    ) -> dict[str, Any]:
        async def operation() -> dict[str, Any]:
            async with httpx.AsyncClient(timeout=self.settings.telemetry_timeout_seconds) as client:
                response = await client.get(url, params=params)
                if missing_allowed and response.status_code == 404:
                    return {}
                response.raise_for_status()
                return response.json()

        origin = urlsplit(url).netloc
        guard = self.guards.get(origin)
        if guard is None:
            guard = self.guards[origin] = ResilientCall()
        return await guard.run(operation, retries=1)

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

    async def investigation_metrics(self, service_id: str, start: datetime, end: datetime) -> dict:
        names = (
            "prohori_request_total|upstream_rq_pending_overflow|upstream_cx_overflow|"
            "outlier_ejections_active|upstream_rq_timeout|ratelimit_over_limit|"
            "application_errors|db_pool_saturation"
        )
        query = f'{{__name__=~"{names}",service_name="{service_id}",prohori_replay_session_id=""}}'
        data = await self._get(
            f"{self.settings.prometheus_url}/api/v1/query_range",
            {
                "query": query,
                "start": start.timestamp(),
                "end": end.timestamp(),
                "step": "15s",
                "limit": self.settings.telemetry_query_limit,
            },
        )
        rows = data.get("data", {}).get("result", [])
        return self._result("prometheus", query, rows) | {
            "incomplete": bool(data.get("warnings"))
            or len(rows) >= self.settings.telemetry_query_limit,
        }

    async def investigation_traces(self, service_id: str, start: datetime, end: datetime) -> dict:
        query = (
            f'{{ resource.service.name = "{service_id}" && span.prohori.replay_session_id = nil }}'
        )
        data = await self._get(
            f"{self.settings.tempo_url}/api/search",
            {
                "q": query,
                "start": int(start.timestamp()),
                "end": int(end.timestamp()) + 1,
                "limit": 6,
            },
        )
        summaries = data.get("traces", [])
        spans = []
        incomplete = len(summaries) >= 6
        for summary in summaries[:5]:
            trace_id = summary["traceID"]
            if len(trace_id) != 32 or any(char not in "0123456789abcdef" for char in trace_id):
                incomplete = True
                continue
            try:
                trace = await self._get(f"{self.settings.tempo_url}/api/traces/{trace_id}")
            except httpx.HTTPError:
                incomplete = True
                continue
            for batch in trace.get("batches", trace.get("resourceSpans", [])):
                resource = _otlp_attributes(batch.get("resource", {}).get("attributes", []))
                if resource.get("prohori.provenance") in {
                    "synthetic",
                    "specification-derived",
                    "official",
                    "operator-captured",
                }:
                    continue
                for scope in batch.get("scopeSpans", batch.get("instrumentationLibrarySpans", [])):
                    for span in scope.get("spans", []):
                        attrs = _otlp_attributes(span.get("attributes", []))
                        if "prohori.replay_session_id" in attrs:
                            continue
                        spans.append(
                            attrs
                            | {
                                "trace_id": trace_id,
                                "span_id": _otel_identifier(span["spanId"]),
                                "parent_span_id": _otel_identifier(span.get("parentSpanId")),
                                "service": resource.get("service.name"),
                                "span_kind": {
                                    2: "SERVER",
                                    3: "CLIENT",
                                    "SPAN_KIND_SERVER": "SERVER",
                                    "SPAN_KIND_CLIENT": "CLIENT",
                                }.get(span.get("kind")),
                                "startTimeUnixNano": span["startTimeUnixNano"],
                            }
                        )
                        if len(spans) >= self.settings.telemetry_query_limit:
                            return self._result("tempo", query, spans) | {"incomplete": True}
        return self._result("tempo", query, spans) | {"incomplete": incomplete}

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

    async def trace_document(self, trace_id: str) -> dict:
        if not re.fullmatch(r"[0-9a-f]{32}", trace_id) or int(trace_id, 16) == 0:
            raise ValueError("Invalid trace identity")
        return await self._get(
            f"{self.settings.tempo_url}/api/traces/{trace_id}", missing_allowed=True
        )

    async def exact_replay_traces(self, identities: tuple[str, ...]) -> list[dict]:
        async def fetch(trace_id):
            if len(trace_id) != 32 or any(char not in "0123456789abcdef" for char in trace_id):
                return None
            locator = f"/api/traces/{trace_id}"
            try:
                data = await self.trace_document(trace_id)
            except (httpx.HTTPError, ValueError):
                return None
            batches = data.get("batches", data.get("resourceSpans", []))
            return {"traceID": trace_id, "locator": locator} if batches else None

        return [
            item for item in await asyncio.gather(*(fetch(value) for value in identities)) if item
        ]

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


def _otlp_attributes(values: list[dict]) -> dict:
    return {entry["key"]: next(iter(entry["value"].values()), None) for entry in values}


def _otel_identifier(value: str | None, width: int = 16) -> str | None:
    if not value or (len(value) == width and all(char in "0123456789abcdef" for char in value)):
        return value
    try:
        decoded = base64.b64decode(value, validate=True)
    except ValueError:
        return None
    return decoded.hex() if len(decoded) == width // 2 else None
