import asyncio
import hashlib
import json
import re
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path

import httpx
from sqlalchemy import select

from prohori.adapters.change_history import decode_change, read_export
from prohori.adapters.persistence.database import Database
from prohori.adapters.persistence.models import EvidenceRow, ObservationRow
from prohori.adapters.telemetry.client import TelemetryGateway
from prohori.adapters.telemetry.resilience import CircuitOpen
from prohori.application.investigation import InvestigationContext
from prohori.domain.attribution.investigation import Change, ChangeScope, Coverage, Signal
from prohori.domain.exceptions import ValidationError
from prohori.domain.value_objects import ensure_aware

_REPLAY_PROVENANCE = {"specification-derived", "synthetic", "official", "operator-captured"}
_BACKENDS = {"metric": "prometheus", "log": "loki", "trace": "tempo"}
_FILTER = re.compile(r"[a-zA-Z0-9_.-]{1,100}\Z")
_ATTRIBUTES = (
    "request_id",
    "route",
    "http.route",
    "http_route",
    "http.request.method",
    "http_request_method",
    "http.method",
    "url.path",
    "url_path",
    "reporter",
    "response_flags",
    "upstream_service",
    "upstream_cluster",
    "object_kind",
    "object_namespace",
    "object_name",
    "dependency",
    "dependency.name",
    "dependency_name",
    "db.system.name",
    "db_system_name",
    "server.address",
    "server_address",
    "error_type",
    "error.type",
    "exception_type",
    "exception.type",
    "exception_message",
    "exception.message",
    "severity_text",
    "outcome",
    "span_kind",
    "span_name",
    "otel_status",
    "trace_id",
    "span_id",
    "parent_span_id",
    "original_trace_id",
    "exemplar_trace_id",
    "name",
    "message",
    "service_name",
    "prohori.logical_service_name",
    "prohori.application.id",
)


def attributes(values: dict) -> dict:
    result = {key: values[key][:200] for key in _ATTRIBUTES if isinstance(values.get(key), str)}
    if "trace_id" not in result and isinstance(values.get("traceId"), str):
        result["trace_id"] = values["traceId"][:200]
    if "span_id" not in result and isinstance(values.get("spanId"), str):
        result["span_id"] = values["spanId"][:200]
    for key in ("status_code", "value", "duration_ms"):
        try:
            variant = (
                values.get(
                    key,
                    values.get(
                        "http.response.status_code",
                        values.get(
                            "http_response_status_code",
                            values.get("http.status_code", values.get("http_status_code")),
                        ),
                    ),
                )
                if key == "status_code"
                else values.get(key)
            )
            result[key] = int(variant) if key == "status_code" else float(variant)
        except (ValueError, TypeError, OverflowError):
            continue
        if not -1e30 < result[key] < 1e30:
            result.pop(key)
    return result


def signal_id(source: str, *parts: object) -> str:
    return f"{source}-{hashlib.sha256(repr(parts).encode()).hexdigest()[:32]}"


class SqlInvestigationEvidence:
    def __init__(self, database: Database, telemetry: TelemetryGateway, export: Path) -> None:
        self.database = database
        self.telemetry = telemetry
        self.export = export

    async def _replay(
        self, scope: ChangeScope, kind: str, route: str | None = None
    ) -> list[EvidenceRow]:
        if scope.replay is None:
            return []
        route_filter = (
            ()
            if route is None
            else (ObservationRow.payload["attributes"]["route"].astext == route,)
        )
        async with self.database.session() as session:
            return list(
                await session.scalars(
                    select(EvidenceRow)
                    .join(ObservationRow)
                    .where(
                        EvidenceRow.source == "fixture-replay",
                        EvidenceRow.evidence_type == kind,
                        ObservationRow.deduplication_key.startswith(
                            scope.replay + ":", autoescape=True
                        ),
                        ObservationRow.service_id.in_(scope.services),
                        EvidenceRow.occurred_at >= scope.start,
                        EvidenceRow.occurred_at <= scope.end,
                        *route_filter,
                    )
                    .order_by(EvidenceRow.occurred_at, EvidenceRow.id)
                    .limit(scope.record_limit + 1)
                )
            )

    async def signals(
        self, context: InvestigationContext, signal: str
    ) -> tuple[tuple[Signal, ...], Coverage]:
        if context.evaluation["replay"]:
            rows = await self._replay(
                ChangeScope(
                    context.evaluation["replay"],
                    context.services,
                    context.start,
                    context.end,
                    0,
                    context.budget.records,
                ),
                signal,
                context.evaluation["route"],
            )
            items = []
            for row in rows:
                payload = row.payload
                values = attributes(
                    payload["attributes"]
                    | {
                        key: payload[key]
                        for key in (
                            "name",
                            "value",
                            "span_id",
                            "parent_span_id",
                            "duration_ms",
                            "message",
                        )
                        if key in payload
                    }
                )
                if payload.get("emitted_trace_id"):
                    values.update(
                        trace_id=payload["emitted_trace_id"], original_trace_id=payload["trace_id"]
                    )
                items.append(
                    Signal(
                        row.id,
                        signal,
                        row.source,
                        row.locator,
                        payload["provenance"],
                        payload["service_id"],
                        row.occurred_at,
                        values,
                    )
                )
            query = "Persisted evidence scoped to replay session, services and observation window"
            return self._signal_results(context, signal, items, query, "fixture-replay", "replay")
        return await self._live(context, signal)

    @staticmethod
    def _signal_results(context, signal, items, query, source, provenance, failure=False):
        truncated = len(items) > context.budget.records
        status = "partial" if truncated or (failure and items) else "complete"
        reason = "Record budget exhausted" if truncated else None
        if failure:
            status, reason = (
                ("partial" if items else "unavailable"),
                "Backend query failed or provider disabled",
            )
        elif not items:
            reason = "No matching scoped evidence"
        return tuple(items[: context.budget.records]), Coverage(
            source,
            status,
            context.start,
            context.end,
            min(len(items), context.budget.records),
            query,
            provenance,
            datetime.now(UTC),
            reason,
        )

    async def _live(self, context: InvestigationContext, signal: str):
        source = _BACKENDS[signal]
        operations = {
            "metric": self.telemetry.investigation_metrics,
            "log": self.telemetry.logs,
            "trace": self.telemetry.investigation_traces,
        }
        provider = getattr(
            self.telemetry.settings,
            {"metric": "metrics_provider", "log": "logs_provider", "trace": "traces_provider"}[
                signal
            ],
        )
        items, queries = [], []
        failure = provider != "live"
        if provider == "live":
            for service in context.services:
                if not _FILTER.fullmatch(service):
                    failure = True
                    continue
                try:
                    result = await operations[signal](service, context.start, context.end)
                    queries.append(result["query"])
                    failure |= bool(result.get("incomplete"))
                    items.extend(
                        item
                        for item in self._convert_live(service, signal, source, result, context)
                        if not context.evaluation["route"]
                        or item.attributes.get("route") == context.evaluation["route"]
                    )
                    if len(items) > context.budget.records:
                        break
                except (
                    httpx.HTTPError,
                    CircuitOpen,
                    KeyError,
                    ValueError,
                    TypeError,
                    OverflowError,
                ):
                    failure = True
        return self._signal_results(
            context, signal, items, "\n".join(queries), source, "live", failure
        )

    @staticmethod
    def _convert_live(service, signal, source, result, context):
        for item in result["items"]:
            if signal == "metric":
                labels = item.get("metric", {})
                if (
                    "prohori_replay_session_id" in labels
                    or labels.get("prohori_provenance") in _REPLAY_PROVENANCE
                ):
                    continue
                samples = item.get("values", ())
                if samples:
                    at, value = samples[-1]
                    timestamp = datetime.fromtimestamp(float(at), UTC)
                    identity = signal_id(source, sorted(labels.items()), at)
                    yield Signal(
                        identity,
                        signal,
                        source,
                        result["query"],
                        "live",
                        service,
                        timestamp,
                        attributes(labels | {"name": labels.get("__name__"), "value": value}),
                    )
            elif signal == "log":
                labels = item.get("stream", {})
                if (
                    "prohori_replay_session_id" in labels
                    or labels.get("prohori_provenance") in _REPLAY_PROVENANCE
                ):
                    continue
                for nanos, message, *metadata in item.get("values", ()):
                    data = {}
                    if len(message) <= 16_384 and message.startswith("{"):
                        with suppress(ValueError, RecursionError):
                            decoded = json.loads(message)
                            if isinstance(decoded, dict):
                                data = decoded
                    if metadata and isinstance(metadata[0], dict):
                        data.update(metadata[0])
                    if "prohori_replay_session_id" in data or "prohori.replay_session_id" in data:
                        continue
                    if message and "message" not in data:
                        data["message"] = message[:200]
                    values = attributes(data | labels)
                    timestamp = datetime.fromtimestamp(int(nanos) / 1e9, UTC)
                    locator = f"{result['query']} @ {nanos}"
                    yield Signal(
                        signal_id(source, service, nanos, message),
                        signal,
                        source,
                        locator,
                        "live",
                        service,
                        timestamp,
                        values,
                    )
            else:
                if item.get("service") != service:
                    continue
                timestamp = datetime.fromtimestamp(int(item["startTimeUnixNano"]) / 1e9, UTC)
                if context.start <= timestamp <= context.end:
                    yield Signal(
                        signal_id(source, item["trace_id"], item["span_id"]),
                        signal,
                        source,
                        f"/api/traces/{item['trace_id']}#{item['span_id']}",
                        "live",
                        service,
                        timestamp,
                        attributes(item),
                    )

    async def list_changes(
        self, scope: ChangeScope, source: str
    ) -> tuple[tuple[Change, ...], Coverage]:
        records, reason, status = [], None, "complete"
        provenance = "fixture-replay" if scope.replay else "local-simulated-export"
        locator = source
        try:
            if source not in {"git", "gitops", "kubernetes_audit", "feature_flag"}:
                raise ValueError("Unknown change source")
            if scope.replay:
                coverage = await self._replay(scope, f"coverage_{source}")
                if (
                    not coverage
                    or coverage[0].payload["attributes"].get("history_hours", 0)
                    < scope.history_hours
                ):
                    raise ValueError("No complete source history declared for this replay")
                rows = await self._replay(scope, f"change_{source}")
                locator = f"Replay/{scope.replay}/{source}"
                for row in rows:
                    payload = row.payload
                    offset = row.occurred_at - datetime.fromisoformat(payload["original_timestamp"])
                    records.append(
                        decode_change(
                            payload["attributes"],
                            source,
                            row.locator,
                            payload["provenance"],
                            offset,
                        )
                    )
            else:
                export, locator = await asyncio.to_thread(read_export, self.export, source)
                if (
                    ensure_aware(datetime.fromisoformat(export["start"])) > scope.start
                    or ensure_aware(datetime.fromisoformat(export["end"])) < scope.end
                ):
                    status, reason = "partial", "Export covers only part of the query window"
                for index, value in enumerate(export["records"]):
                    if index >= scope.record_limit:
                        break
                    change = decode_change(value, source, f"{locator}#{index}", provenance)
                    if change.object.service in scope.services and (
                        change.effective_at is None
                        or scope.start <= change.effective_at <= scope.end
                    ):
                        records.append(change)
                if len(export["records"]) > scope.record_limit:
                    status, reason = "partial", "Export record budget exhausted"
            if len({item.id for item in records}) != len(records):
                status, reason = "partial", "Ambiguous duplicate change identities"
                records = []
            if len(records) > scope.record_limit:
                status, reason = "partial", "Change record budget exhausted"
        except (OSError, ValueError, KeyError, TypeError, RecursionError, ValidationError):
            status, reason = (
                ("partial" if records else "unavailable"),
                "Source missing or malformed",
            )
        return tuple(records[: scope.record_limit]), Coverage(
            source,
            status,
            scope.start,
            scope.end,
            min(len(records), scope.record_limit),
            locator,
            provenance,
            datetime.now(UTC),
            reason,
        )
