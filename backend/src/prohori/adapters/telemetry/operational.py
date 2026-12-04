"""Bounded, best-effort Operational OpenTelemetry export."""

import asyncio
import logging
import secrets
import time
from contextlib import asynccontextmanager, suppress

import httpx

logger = logging.getLogger(__name__)


class OperationalTelemetry:
    def __init__(self, endpoint: str, service: str, instance: str) -> None:
        self.endpoint = endpoint
        self.resource = {
            "attributes": [
                self.attribute("service.name", service),
                self.attribute("service.instance.id", instance),
            ]
        }
        self.events: asyncio.Queue = asyncio.Queue(maxsize=256)
        self.dropped = 0

    @staticmethod
    def attribute(key: str, value: str) -> dict:
        return {"key": key, "value": {"stringValue": value}}

    def record(self, name: str, start: int, outcome: str) -> None:
        if self.events.full():
            self.dropped += 1
            return
        self.events.put_nowait((name, start, time.time_ns(), outcome))

    @asynccontextmanager
    async def running(self):
        task = asyncio.create_task(self.export())
        try:
            yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    async def export(self) -> None:
        async with httpx.AsyncClient(timeout=2) as client:
            while True:
                entries = [await self.events.get()]
                await asyncio.sleep(0.5)
                while not self.events.empty() and len(entries) < 64:
                    entries.append(self.events.get_nowait())
                spans, logs = [], []
                for name, start, end, outcome in entries:
                    trace_id, span_id = secrets.token_hex(16), secrets.token_hex(8)
                    details = [self.attribute("prohori.outcome", outcome)]
                    spans.append(
                        {
                            "traceId": trace_id,
                            "spanId": span_id,
                            "kind": 1,
                            "name": name,
                            "startTimeUnixNano": str(start),
                            "endTimeUnixNano": str(end),
                            "status": {"code": 1 if outcome == "ok" else 2},
                            "attributes": details,
                        }
                    )
                    logs.append(
                        {
                            "traceId": trace_id,
                            "spanId": span_id,
                            "timeUnixNano": str(end),
                            "severityNumber": 9 if outcome == "ok" else 17,
                            "body": {"stringValue": name},
                            "attributes": details,
                        }
                    )
                for signal, block, scope, records_key, records in (
                    ("traces", "resourceSpans", "scopeSpans", "spans", spans),
                    ("logs", "resourceLogs", "scopeLogs", "logRecords", logs),
                ):
                    try:
                        result = await client.post(
                            f"{self.endpoint}/v1/{signal}",
                            json={
                                block: [
                                    {"resource": self.resource, scope: [{records_key: records}]}
                                ]
                            },
                        )
                        result.raise_for_status()
                    except httpx.HTTPError:
                        self.dropped += len(entries)
                        logger.debug("Operational %s export unavailable", signal)
