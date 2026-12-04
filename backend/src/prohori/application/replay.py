from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import httpx
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from prohori.adapters.fixtures.loader import FixtureLoader, ScenarioFixture
from prohori.adapters.persistence import Database
from prohori.adapters.persistence.models import EvidenceRow, ObservationRow, ReplaySessionRow
from prohori.application.tracing import trace_id, trace_parent, trace_span
from prohori.config import Settings


def _stable(prefix: str, value: str) -> str:
    return f"{prefix}-{hashlib.sha256(value.encode()).hexdigest()[:24]}"


class ReplayKeyConflict(Exception):
    pass


class ReplayService:
    def __init__(self, database: Database, settings: Settings) -> None:
        self.database = database
        self.settings = settings
        self.loader = FixtureLoader(settings.fixture_root)

    async def create(self, scenario_id: str, idempotency_key: str) -> ReplaySessionRow:
        fixture = self.loader.load(scenario_id)
        async with self.database.session() as session, session.begin():
            statement = (
                insert(ReplaySessionRow)
                .values(
                    id=f"replay-{uuid4().hex}",
                    scenario_id=scenario_id,
                    idempotency_key=idempotency_key,
                    status="ready",
                    manifest_checksum=fixture.report.checksum,
                    checkpoint=0,
                    emitted_count=0,
                    created_at=datetime.now(UTC),
                    payload={
                        "provenance": fixture.manifest["provenance"],
                        "manifest": fixture.manifest,
                        **({"trace_parent": trace_parent()} if trace_parent() else {}),
                    },
                )
                .on_conflict_do_nothing(index_elements=[ReplaySessionRow.idempotency_key])
                .returning(ReplaySessionRow)
            )
            row = await session.scalar(statement)
            if row is not None:
                return row
            row = await session.scalar(
                select(ReplaySessionRow).where(ReplaySessionRow.idempotency_key == idempotency_key)
            )
            if row.scenario_id != scenario_id:
                raise ReplayKeyConflict("Idempotency key was used for a different replay scenario")
            return row

    async def list(self) -> list[ReplaySessionRow]:
        async with self.database.session() as session:
            return list(
                (
                    await session.scalars(
                        select(ReplaySessionRow)
                        .order_by(ReplaySessionRow.created_at.desc())
                        .limit(50)
                    )
                ).all()
            )

    async def work_once(self) -> bool:
        async with self.database.session() as session, session.begin():
            row = await session.scalar(
                select(ReplaySessionRow)
                .where(ReplaySessionRow.status.in_(["ready", "running"]))
                .order_by(ReplaySessionRow.created_at)
                .with_for_update(skip_locked=True)
            )
            if row is None:
                return False
            row.status = "running"
            row.started_at = row.started_at or datetime.now(UTC)
            started_at = row.started_at
            session_id = row.id
            scenario_id = row.scenario_id
            checkpoint = row.checkpoint
            origin = row.payload.get("trace_parent")
        with trace_span(
            "pipeline.collect",
            new_trace=True,
            links=(origin,),
            attributes={
                "prohori.stage": "collect",
                "prohori.replay_id": session_id,
            },
        ) as span:
            try:
                fixture = self.loader.load(scenario_id)
                span.set(**{"prohori.provenance": fixture.manifest["provenance"]})
                await self._emit(session_id, fixture, checkpoint, started_at)
                span.set(**{"prohori.evidence_count": len(fixture.records) - checkpoint})
            except Exception as exc:
                span.finish("degraded", error=True, reason=type(exc).__name__)
                async with self.database.session() as session, session.begin():
                    failed = await session.get(ReplaySessionRow, session_id, with_for_update=True)
                    if failed:
                        failed.status = "degraded"
                        failed.last_error = f"{type(exc).__name__}: {exc}"[:1000]
        return True

    async def _emit(
        self, session_id: str, fixture: ScenarioFixture, checkpoint: int, started_at: datetime
    ) -> None:
        original_times = [
            datetime.fromisoformat(item["original_timestamp"].replace("Z", "+00:00"))
            for item in fixture.records
        ]
        base_original = min(original_times)
        reserve_minutes = int(fixture.manifest.get("reserve_recovery_window_minutes", 0))
        # End the replay just behind wall clock (or before a reserved recovery slot)
        # so every rebased signal is immediately queryable while retaining spacing.
        base_replay = (
            started_at
            - (max(original_times) - base_original)
            - timedelta(minutes=reserve_minutes, seconds=5)
        )
        batch: list[tuple[int, dict[str, Any], datetime, datetime]] = []
        for index, record in enumerate(fixture.records):
            if index < checkpoint:
                continue
            original = datetime.fromisoformat(record["original_timestamp"].replace("Z", "+00:00"))
            replayed = base_replay + (original - base_original)
            if record["kind"] in {"metric", "log", "trace"}:
                if batch:
                    await self._persist_batch(session_id, batch, fixture)
                    batch.clear()
                await self._send_otlp(
                    self._replay_signal(record, session_id, fixture.manifest["provenance"]),
                    replayed,
                )
                await self._persist_record(session_id, index, record, original, replayed, fixture)
            else:
                batch.append((index, record, original, replayed))
                if len(batch) >= 200:
                    await self._persist_batch(session_id, batch, fixture)
                    batch.clear()
        if batch:
            await self._persist_batch(session_id, batch, fixture)
            batch.clear()
        async with self.database.session() as session, session.begin():
            row = await session.get(ReplaySessionRow, session_id, with_for_update=True)
            if row:
                row.status = "completed"
                row.completed_at = datetime.now(UTC)
                row.last_error = None
                if trace_parent():
                    row.payload = row.payload | {
                        "collect_trace_parent": trace_parent(),
                        "trace_id": trace_id(),
                    }

    async def _persist_record(
        self,
        session_id: str,
        index: int,
        record: dict[str, Any],
        original: datetime,
        replayed: datetime,
        fixture: ScenarioFixture,
    ) -> None:
        observation_id = _stable("obs", f"{session_id}:{index}")
        evidence_id = _stable("ev", f"{session_id}:{index}")
        payload = {
            **record,
            "provenance": fixture.manifest["provenance"],
            "original_timestamp": original.isoformat(),
            "replay_timestamp": replayed.isoformat(),
            "ingestion_timestamp": datetime.now(UTC).isoformat(),
        }
        if record.get("trace_id"):
            payload["emitted_trace_id"] = self._scoped_signal_id(session_id, record["trace_id"], 32)
        async with self.database.session() as session, session.begin():
            await session.execute(
                insert(ObservationRow)
                .values(
                    id=observation_id,
                    service_id=record["service_id"],
                    observation_type=record["kind"],
                    observed_at=replayed,
                    window_start=replayed,
                    window_end=replayed,
                    deduplication_key=f"{session_id}:{index}",
                    payload=payload,
                )
                .on_conflict_do_nothing(index_elements=[ObservationRow.deduplication_key])
            )
            await session.execute(
                insert(EvidenceRow)
                .values(
                    id=evidence_id,
                    observation_id=observation_id,
                    evidence_type=record["kind"],
                    source="fixture-replay",
                    locator=f"{fixture.manifest['id']}#{index}",
                    payload=payload,
                    occurred_at=replayed,
                )
                .on_conflict_do_nothing(index_elements=[EvidenceRow.id])
            )
            row = await session.get(ReplaySessionRow, session_id, with_for_update=True)
            if row:
                row.checkpoint = index + 1
                row.emitted_count = max(row.emitted_count, index + 1)

    async def _persist_batch(
        self,
        session_id: str,
        batch: list[tuple[int, dict[str, Any], datetime, datetime]],
        fixture: ScenarioFixture,
    ) -> None:
        now = datetime.now(UTC).isoformat()
        obs_rows = []
        ev_rows = []
        max_index = 0
        for index, record, original, replayed in batch:
            max_index = max(max_index, index)
            observation_id = _stable("obs", f"{session_id}:{index}")
            evidence_id = _stable("ev", f"{session_id}:{index}")
            payload = {
                **record,
                "provenance": fixture.manifest["provenance"],
                "original_timestamp": original.isoformat(),
                "replay_timestamp": replayed.isoformat(),
                "ingestion_timestamp": now,
            }
            if record.get("trace_id"):
                payload["emitted_trace_id"] = self._scoped_signal_id(
                    session_id, record["trace_id"], 32
                )
            obs_rows.append(
                {
                    "id": observation_id,
                    "service_id": record["service_id"],
                    "observation_type": record["kind"],
                    "observed_at": replayed,
                    "window_start": replayed,
                    "window_end": replayed,
                    "deduplication_key": f"{session_id}:{index}",
                    "payload": payload,
                }
            )
            ev_rows.append(
                {
                    "id": evidence_id,
                    "observation_id": observation_id,
                    "evidence_type": record["kind"],
                    "source": "fixture-replay",
                    "locator": f"{fixture.manifest['id']}#{index}",
                    "payload": payload,
                    "occurred_at": replayed,
                }
            )
        async with self.database.session() as session, session.begin():
            await session.execute(
                insert(ObservationRow)
                .values(obs_rows)
                .on_conflict_do_nothing(index_elements=[ObservationRow.deduplication_key])
            )
            await session.execute(
                insert(EvidenceRow)
                .values(ev_rows)
                .on_conflict_do_nothing(index_elements=[EvidenceRow.id])
            )
            row = await session.get(ReplaySessionRow, session_id, with_for_update=True)
            if row:
                row.checkpoint = max(row.checkpoint, max_index + 1)
                row.emitted_count = max(row.emitted_count, max_index + 1)

    async def _send_otlp(self, record: dict[str, Any], timestamp: datetime) -> None:
        kind = record["kind"]
        body = self._otlp(record, timestamp)
        async with httpx.AsyncClient(timeout=self.settings.telemetry_timeout_seconds) as client:
            response = await client.post(
                f"{self.settings.otlp_http_endpoint}/v1/{kind}s", json=body
            )
            response.raise_for_status()

    @staticmethod
    def _scoped_signal_id(session: str, original: str, width: int) -> str:
        return hashlib.sha256(f"{session}:{original.lower()}".encode()).hexdigest()[:width]

    def _replay_signal(self, record: dict[str, Any], session: str, provenance: str) -> dict:
        emitted = {
            **record,
            "provenance": provenance,
            "attributes": {
                **record["attributes"],
                "prohori.replay_session_id": session,
            },
        }
        for key, width in (("trace_id", 32), ("span_id", 16), ("parent_span_id", 16)):
            if original := record.get(key):
                emitted[key] = self._scoped_signal_id(session, original, width)
                emitted["attributes"][f"prohori.original_{key}"] = original
        return emitted

    @staticmethod
    def _attrs(values: dict[str, Any]) -> list[dict[str, Any]]:
        result = []
        for key, value in values.items():
            typed = (
                {"boolValue": value}
                if isinstance(value, bool)
                else {"intValue": str(value)}
                if isinstance(value, int)
                else {"stringValue": str(value)}
            )
            result.append({"key": key, "value": typed})
        return result

    @staticmethod
    def _bytes(hex_value: str) -> str:
        # OTLP/JSON deliberately uses hex for trace/span IDs, unlike protobuf's
        # usual base64 JSON mapping.
        return hex_value.lower()

    def _otlp(self, record: dict[str, Any], timestamp: datetime) -> dict[str, Any]:
        nanos = str(int(timestamp.timestamp() * 1_000_000_000))
        resource = {
            "attributes": self._attrs(
                {
                    "service.name": record["service_id"],
                    "prohori.provenance": record.get("provenance", "specification-derived"),
                }
            )
        }
        attrs = self._attrs(
            {**record["attributes"], "prohori.original_timestamp": record["original_timestamp"]}
        )
        if record["kind"] == "metric":
            metric = {
                "name": record["name"],
                "gauge": {
                    "dataPoints": [
                        {
                            "attributes": attrs,
                            "timeUnixNano": nanos,
                            "asDouble": float(record["value"]),
                        }
                    ]
                },
            }
            return {
                "resourceMetrics": [
                    {
                        "resource": resource,
                        "scopeMetrics": [
                            {"scope": {"name": "prohori.replay"}, "metrics": [metric]}
                        ],
                    }
                ]
            }
        if record["kind"] == "log":
            log = {
                "timeUnixNano": nanos,
                "severityText": record["severity"],
                "severityNumber": 17,
                "body": {"stringValue": record["message"]},
                "attributes": attrs,
                "traceId": self._bytes(record["trace_id"]),
                "spanId": self._bytes(record["span_id"]),
            }
            return {
                "resourceLogs": [
                    {
                        "resource": resource,
                        "scopeLogs": [{"scope": {"name": "prohori.replay"}, "logRecords": [log]}],
                    }
                ]
            }
        end = str(
            int(timestamp.timestamp() * 1_000_000_000) + int(record["duration_ms"] * 1_000_000)
        )
        span = {
            "traceId": self._bytes(record["trace_id"]),
            "spanId": self._bytes(record["span_id"]),
            "name": record["attributes"]["route"],
            "kind": {"CLIENT": 3, "SERVER": 2}.get(record["attributes"].get("span_kind"), 2),
            "startTimeUnixNano": nanos,
            "endTimeUnixNano": end,
            "attributes": attrs,
            "status": {"code": 2, "message": "fixture error"},
        }
        if record.get("parent_span_id"):
            span["parentSpanId"] = self._bytes(record["parent_span_id"])
        return {
            "resourceSpans": [
                {
                    "resource": resource,
                    "scopeSpans": [{"scope": {"name": "prohori.replay"}, "spans": [span]}],
                }
            ]
        }
