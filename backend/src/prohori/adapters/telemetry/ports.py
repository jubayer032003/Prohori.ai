from __future__ import annotations

import hashlib
from datetime import datetime
from typing import Any

from prohori.adapters.fixtures.loader import FixtureLoader
from prohori.adapters.telemetry.client import TelemetryGateway
from prohori.domain.entities import EvidenceGap, LogEvidence, MetricEvidence, TraceEvidence
from prohori.domain.value_objects import ServiceId


def _id(source: str, value: str) -> str:
    return f"{source}-{hashlib.sha256(value.encode()).hexdigest()[:24]}"


def _gaps(values: list[dict[str, Any]]) -> tuple[EvidenceGap, ...]:
    return tuple(EvidenceGap(item["source"], item["reason"], item["retryable"]) for item in values)


class LiveMetricsQuery:
    def __init__(self, gateway: TelemetryGateway) -> None:
        self.gateway = gateway

    async def query(self, service_id: ServiceId, start: datetime, end: datetime):
        result = await self.gateway.metrics(service_id.value, start, end)
        evidence = []
        for series in result["items"]:
            samples = series.get("values", [])
            if not samples:
                continue
            evidence.append(
                MetricEvidence(
                    id=_id("prom", f"{result['query']}:{samples[-1]}"),
                    name="prohori_request_total",
                    labels={
                        str(key): str(value) for key, value in series.get("metric", {}).items()
                    },
                    window_start=start,
                    window_end=end,
                    value=float(samples[-1][1]),
                )
            )
        return tuple(evidence), _gaps(result["gaps"])


class LiveLogQuery:
    def __init__(self, gateway: TelemetryGateway) -> None:
        self.gateway = gateway

    async def query(self, service_id: ServiceId, start: datetime, end: datetime):
        result = await self.gateway.logs(service_id.value, start, end)
        evidence = []
        for stream in result["items"]:
            labels = stream.get("stream", {})
            for nanos, message in stream.get("values", []):
                evidence.append(
                    LogEvidence(
                        id=_id("loki", f"{nanos}:{labels.get('trace_id')}:{message}"),
                        service_id=service_id,
                        timestamp=datetime.fromtimestamp(
                            int(nanos) / 1_000_000_000, tz=start.tzinfo
                        ),
                        level=labels.get("severity_text", "unknown"),
                        message=message,
                        trace_id=labels.get("trace_id"),
                    )
                )
        return tuple(evidence), _gaps(result["gaps"])


class LiveTraceQuery:
    def __init__(self, gateway: TelemetryGateway) -> None:
        self.gateway = gateway

    async def query(self, service_id: ServiceId, start: datetime, end: datetime):
        result = await self.gateway.traces(service_id.value, start, end)
        evidence = []
        for trace in result["items"]:
            spans = trace.get("spanSet", {}).get("spans", [])
            for span in spans:
                evidence.append(
                    TraceEvidence(
                        id=_id("tempo", f"{trace['traceID']}:{span['spanID']}"),
                        trace_id=trace["traceID"],
                        span_id=span["spanID"],
                        parent_span_id=None,
                        service_id=service_id,
                        span_kind="server",
                        status_code=2
                        if trace.get("serviceStats", {}).get(service_id.value, {}).get("errorCount")
                        else 1,
                        attributes={"query": result["query"], "summary": trace},
                    )
                )
        return tuple(evidence), _gaps(result["gaps"])


class FixtureTelemetryQuery:
    def __init__(self, loader: FixtureLoader, kind: str) -> None:
        self.loader = loader
        self.kind = kind

    async def query(self, service_id: ServiceId, start: datetime, end: datetime):
        fixture = self.loader.load("scenario-a")
        records = [
            item
            for item in fixture.records
            if item["kind"] == self.kind and item["service_id"] == service_id.value
        ]
        if not records:
            return (), (EvidenceGap("fixture", "no matching evidence", False),)
        if self.kind == "metric":
            return (
                tuple(
                    MetricEvidence(
                        id=_id("fixture", f"metric:{index}:{item}"),
                        name=item["name"],
                        labels={key: str(value) for key, value in item["attributes"].items()},
                        window_start=start,
                        window_end=end,
                        value=float(item["value"]),
                    )
                    for index, item in enumerate(records)
                ),
                (),
            )
        if self.kind == "log":
            return (
                tuple(
                    LogEvidence(
                        id=_id("fixture", f"log:{index}:{item}"),
                        service_id=service_id,
                        timestamp=datetime.fromisoformat(
                            item["original_timestamp"].replace("Z", "+00:00")
                        ),
                        level=item["severity"],
                        message=item["message"],
                        trace_id=item["trace_id"],
                    )
                    for index, item in enumerate(records)
                ),
                (),
            )
        return (
            tuple(
                TraceEvidence(
                    id=_id("fixture", f"trace:{index}:{item}"),
                    trace_id=item["trace_id"],
                    span_id=item["span_id"],
                    parent_span_id=None,
                    service_id=service_id,
                    span_kind="server",
                    status_code=2 if item["status"] == "ERROR" else 1,
                    attributes=item["attributes"],
                )
                for index, item in enumerate(records)
            ),
            (),
        )


def build_query_adapters(settings: Any, gateway: TelemetryGateway):
    loader = FixtureLoader(settings.fixture_root)
    metrics = (
        FixtureTelemetryQuery(loader, "metric")
        if settings.metrics_provider == "fixture"
        else LiveMetricsQuery(gateway)
    )
    logs = (
        FixtureTelemetryQuery(loader, "log")
        if settings.logs_provider == "fixture"
        else LiveLogQuery(gateway)
    )
    traces = (
        FixtureTelemetryQuery(loader, "trace")
        if settings.traces_provider == "fixture"
        else LiveTraceQuery(gateway)
    )
    return metrics, logs, traces
