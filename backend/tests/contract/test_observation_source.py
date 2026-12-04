import json
from datetime import UTC, datetime, timedelta

import pytest

from prohori.adapters.telemetry.observations import (
    CollectorUnavailable,
    LokiObservationSource,
    ns,
)
from prohori.application.replay import ReplayService
from prohori.config import Settings

NOW = datetime(2026, 12, 4, tzinfo=UTC)


class Gateway:
    ready = True

    async def collector_ready(self):
        return self.ready

    async def observation_logs(self, selector, start, end, limit):
        assert "prohori-observation-source" in selector
        assert start < end and limit == 1000
        payload = {
            "schema_version": 1,
            "kind": "request",
            "service": "gateway-edge",
            "route": "charge",
            "http_status": 503,
            "outcome": "error",
            "attempt_number": 1,
            "request_id": "req-1",
            "final": True,
        }
        return [
            (
                str(ns(NOW)),
                json.dumps(
                    {
                        **payload,
                        "event_id": name,
                        "occurred_at": (NOW - timedelta(seconds=age)).isoformat(),
                    }
                ),
            )
            for name, age in (("second", 1), ("first", 2))
        ] + [(str(ns(NOW)), '{"kind":"coverage","complete_seconds":3600}')]


async def test_loki_envelopes_are_validated_and_sorted_by_event_time():
    gateway = Gateway()
    source = LokiObservationSource(gateway)
    result = await source.scan(NOW - timedelta(minutes=1), NOW + timedelta(seconds=1))
    assert result.rejected == 1
    assert [row.occurred_at for row in result.observations] == [
        NOW - timedelta(seconds=2),
        NOW - timedelta(seconds=1),
    ]
    repeat = await source.scan(NOW - timedelta(minutes=1), NOW + timedelta(seconds=1))
    assert result == repeat
    gateway.ready = False
    with pytest.raises(CollectorUnavailable):
        await source.scan(NOW - timedelta(minutes=1), NOW)


def test_replay_telemetry_ids_are_stable_and_session_scoped():
    service = ReplayService(None, Settings(_env_file=None))
    record = {"trace_id": "a" * 32, "span_id": "b" * 16, "attributes": {}}
    first = service._replay_signal(record, "replay-1", "synthetic")
    assert first == service._replay_signal(record, "replay-1", "synthetic")
    assert first["trace_id"] != service._replay_signal(record, "replay-2", "synthetic")["trace_id"]
    assert first["attributes"]["prohori.original_trace_id"] == record["trace_id"]
