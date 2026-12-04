"""Bounded, best-effort Operational OpenTelemetry export."""

import asyncio
import logging
from contextlib import asynccontextmanager, suppress

import httpx

from prohori.application.tracing import Attribute, Span, tracing

logger = logging.getLogger(__name__)


class OperationalTelemetry:
    def __init__(self, endpoint: str, service: str, instance: str, *, acceptance: bool = False):
        self.endpoint = endpoint
        self.resource = {
            "attributes": [
                self.attribute("service.name", service),
                self.attribute("service.instance.id", instance),
            ]
        }
        self.acceptance = acceptance
        self.events: asyncio.Queue[tuple[Span, ...]] = asyncio.Queue(maxsize=128)
        self.dropped = 0

    @staticmethod
    def attribute(key: str, value: Attribute) -> dict:
        if isinstance(value, bool):
            encoded = {"boolValue": value}
        elif isinstance(value, int):
            encoded = {"intValue": str(value)}
        else:
            encoded = {"stringValue": value}
        return {"key": key, "value": encoded}

    def submit(self, spans: tuple[Span, ...]) -> None:
        try:
            self.events.put_nowait(spans)
        except asyncio.QueueFull:
            self.dropped += len(spans)

    @asynccontextmanager
    async def running(self):
        task = asyncio.create_task(self.export())
        try:
            with tracing(self.submit):
                yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    def encode(self, entries: list[Span]) -> tuple[list[dict], list[dict]]:
        spans, logs = [], []
        for span in entries:
            ctx = span.context
            if ctx is None:
                continue
            data = span.attributes | {"prohori.outcome": span.outcome}
            if self.acceptance and (
                (span.kind != 2 and not span.name.startswith("worker.poll."))
                or span.attributes.get("http.request.method") in {"POST", "PUT"}
            ):
                data["prohori.trace_profile"] = "isolated_acceptance"
            details = [self.attribute(key, value) for key, value in data.items()]
            spans.append(
                {
                    "traceId": ctx.trace_id,
                    "spanId": ctx.span_id,
                    "flags": ctx.flags,
                    "parentSpanId": span.parent.span_id if span.parent else "",
                    "links": [
                        {"traceId": link.trace_id, "spanId": link.span_id, "flags": link.flags}
                        for link in span.links
                    ],
                    "kind": span.kind,
                    "name": span.name,
                    "startTimeUnixNano": str(span.started_ns),
                    "endTimeUnixNano": str(span.ended_ns),
                    "status": {"code": 2 if span.error else 1},
                    "attributes": details,
                }
            )
            logs.append(
                {
                    "traceId": ctx.trace_id,
                    "spanId": ctx.span_id,
                    "timeUnixNano": str(span.ended_ns),
                    "severityNumber": 17 if span.error else 9,
                    "body": {"stringValue": span.name},
                    "attributes": details,
                }
            )
        return spans, logs

    async def export(self) -> None:
        async with httpx.AsyncClient(timeout=2) as client:
            while True:
                entries = list(await self.events.get())
                await asyncio.sleep(0.2)
                while not self.events.empty() and len(entries) < 64:
                    entries.extend(self.events.get_nowait())
                spans, logs = self.encode(entries)
                for signal, block, scope, records_key, records in (
                    ("traces", "resourceSpans", "scopeSpans", "spans", spans),
                    ("logs", "resourceLogs", "scopeLogs", "logRecords", logs),
                ):
                    try:
                        result = await client.post(
                            f"{self.endpoint}/v1/{signal}",
                            json={
                                block: [
                                    {
                                        "resource": self.resource,
                                        scope: [
                                            {
                                                "scope": {"name": "prohori.operational"},
                                                records_key: records,
                                            }
                                        ],
                                    }
                                ]
                            },
                        )
                        result.raise_for_status()
                        rejected = result.json().get("partialSuccess", {})
                        self.dropped += int(
                            rejected.get(
                                "rejectedSpans" if signal == "traces" else "rejectedLogRecords", 0
                            )
                        )
                    except (httpx.HTTPError, ValueError):
                        self.dropped += len(entries)
                        logger.debug("Operational %s export unavailable", signal)
