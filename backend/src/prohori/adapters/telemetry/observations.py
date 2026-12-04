import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from prohori.adapters.telemetry.client import TelemetryGateway
from prohori.application.monitoring import AcquiredObservation, Scan

Identifier = Annotated[str, Field(min_length=1, max_length=100, pattern=r"^[\w.:-]+$")]
COUNT = 1000
SELECTOR = '{service_name="prohori-observation-source"}'
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


class CollectorUnavailable(Exception):
    pass


class Envelope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: Identifier
    producer: Identifier = "default"
    service: Identifier
    occurred_at: AwareDatetime
    route: str = Field(min_length=1, max_length=200)
    schema_version: Literal[1]


class RequestEvent(Envelope):
    kind: Literal["request"]
    request_id: Identifier
    attempt_number: int = Field(ge=1, le=100, strict=True)
    outcome: Literal["success", "error", "mesh_rejected"]
    final: bool = Field(strict=True)
    http_status: int = Field(ge=100, le=599, strict=True)
    latency_ms: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    merchant_id: Identifier | None = None
    pod: Identifier | None = None
    is_canary: bool = Field(default=False, strict=True)
    local_rate_limited: bool = Field(default=False, strict=True)
    edge_path: bool = Field(default=True, strict=True)


class CoverageEvent(Envelope):
    kind: Literal["coverage"]
    complete_seconds: int = Field(ge=1, le=60, strict=True)
    pod: Identifier | None = None


class CounterEvent(Envelope):
    kind: Literal["request_counter"]
    counter_contract: Literal["eligible-v1"]
    total: int = Field(ge=0, strict=True)
    failed: int = Field(ge=0, strict=True)


ENVELOPE = TypeAdapter(
    Annotated[RequestEvent | CoverageEvent | CounterEvent, Field(discriminator="kind")]
)


def ns(at: datetime) -> int:
    return (at - EPOCH) // timedelta(microseconds=1) * 1000


class LokiObservationSource:
    def __init__(self, gateway: TelemetryGateway) -> None:
        self.gateway = gateway

    async def _read(self, start: int, end: int) -> list[tuple[str, str]]:
        pending = [(start, end)]
        result = []
        for _ in range(12):
            if not pending:
                return result
            left, right = pending.pop()
            rows = await self.gateway.observation_logs(SELECTOR, left, right, COUNT)
            if len(rows) < COUNT:
                result.extend(rows)
                continue
            if left == right:
                raise ValueError("Too many observations share one transport timestamp")
            midpoint = (left + right) // 2
            pending.extend(((midpoint + 1, right), (left, midpoint)))
        if pending:
            raise ValueError("Observation scan exhausted the time partition budget")
        return result

    async def scan(self, start: datetime, end: datetime) -> Scan:
        if not await self.gateway.collector_ready():
            raise CollectorUnavailable
        rows = await self._read(ns(start), ns(end) - 1)
        rejected = 0
        acquired = []
        for timestamp, body in rows:
            try:
                if len(body) > 8192:
                    raise ValueError("Oversized envelope")
                event = ENVELOPE.validate_json(body)
                received = EPOCH + timedelta(microseconds=int(timestamp) // 1000)
                at = event.occurred_at.astimezone(UTC)
                if not received - timedelta(hours=3) <= at <= received:
                    raise ValueError("Event outside the live time allowance")
            except (ValidationError, ValueError, OverflowError):
                rejected += 1
                continue
            key = (
                f"{event.service}:{event.event_id}"
                if event.producer == "default"
                else json.dumps([event.producer, event.service, event.event_id])
            )
            identity = hashlib.sha256(key.encode()).hexdigest()
            attributes = event.model_dump(
                mode="json",
                exclude={"event_id", "kind", "occurred_at", "schema_version", "service"},
            )
            acquired.append(
                AcquiredObservation(
                    identity, event.service, event.kind, at, timestamp, attributes, body
                )
            )
        return Scan(
            tuple(sorted(acquired, key=lambda row: (row.occurred_at, row.identity))), rejected
        )
