"""Authenticated OTLP/HTTP payload sanitization, scope stamping, and metric normalization."""

from __future__ import annotations

import json
import math
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Any

from prohori.domain.integrations import (
    canonical_app_service_id,
    sanitize_attributes,
    sanitize_text,
)

PRIMARY_HTTP_DURATION_METRICS = frozenset(
    {
        "http.server.request.duration",
        "http.server.duration",
        "http_server_request_duration",
        "http_server_duration",
    }
)
FALLBACK_HTTP_COUNT_METRICS = frozenset(
    {
        "http.server.requests",
        "http.server.request.count",
        "http_server_requests",
        "demoshop.checkout.requests",
    }
)
MAX_REQUESTS_PER_DATAPOINT = 200


def _otlp_value(raw: Any) -> Any:
    if not isinstance(raw, dict):
        return raw
    for key in ("stringValue", "boolValue", "intValue", "doubleValue", "bytesValue"):
        if key in raw:
            value = raw[key]
            if key == "intValue":
                try:
                    return int(value)
                except (TypeError, ValueError):
                    return value
            return value
    if "arrayValue" in raw:
        return [_otlp_value(item) for item in raw["arrayValue"].get("values", [])]
    if "kvlistValue" in raw:
        return _otlp_attributes(raw["kvlistValue"].get("values", []))
    return str(raw)[:256]


def _otlp_attributes(items: Any) -> dict[str, Any]:
    if isinstance(items, dict):
        return sanitize_attributes(items)
    attrs: dict[str, Any] = {}
    for item in items or []:
        if isinstance(item, dict) and isinstance(item.get("key"), str):
            attrs[item["key"]] = _otlp_value(item.get("value"))
    return sanitize_attributes(attrs)


def _raw_attributes(items: Any) -> dict[str, Any]:
    """Decode OTLP attribute list before stripping ``prohori.*`` (used to read ``service.name``)."""
    attrs: dict[str, Any] = {}
    for item in items or []:
        if isinstance(item, dict) and isinstance(item.get("key"), str):
            attrs[item["key"]] = _otlp_value(item.get("value"))
    return attrs


def _timestamp(nanos: Any, fallback: datetime) -> datetime:
    try:
        return datetime.fromtimestamp(int(nanos) / 1_000_000_000, tz=UTC)
    except (TypeError, ValueError, OSError, OverflowError):
        return fallback


def _count_records(signal: str, payload: dict[str, Any]) -> int:
    root_key = {"metrics": "resourceMetrics", "logs": "resourceLogs", "traces": "resourceSpans"}[
        signal
    ]
    scope_key = {"metrics": "scopeMetrics", "logs": "scopeLogs", "traces": "scopeSpans"}[signal]
    item_key = {"metrics": "metrics", "logs": "logRecords", "traces": "spans"}[signal]
    total = 0
    for resource_group in payload.get(root_key, []) or []:
        for scope_group in resource_group.get(scope_key, []) or []:
            total += len(scope_group.get(item_key, []) or [])
    return total


def _strip_reserved(value: Any) -> None:
    if isinstance(value, dict):
        attrs = value.get("attributes")
        if isinstance(attrs, list):
            value["attributes"] = [
                item
                for item in attrs
                if not (
                    isinstance(item, dict)
                    and str(item.get("key") or "").lower().startswith("prohori.")
                )
            ]
        for child in value.values():
            _strip_reserved(child)
    elif isinstance(value, list):
        for child in value:
            _strip_reserved(child)


def prepare_scoped_otlp(
    signal: str, payload: dict[str, Any], scope: dict[str, Any]
) -> tuple[dict[str, Any], str, str, int]:
    """Strip forged ``prohori.*`` attributes and stamp authoritative service/app scope.

    Returns ``(scoped_payload, raw_service_name, canonical_service_id, record_count)``.
    Setting ``service.name`` to ``canonical_service_id`` guarantees strict isolation in
    Prometheus, Loki, and Tempo even if two applications register identical ``service.name``.
    """
    record_count = _count_records(signal, payload)
    if record_count <= 0:
        raise ValueError(f"OTLP {signal} payload contains no records")

    scoped = deepcopy(payload)
    _strip_reserved(scoped)

    root_key = {"metrics": "resourceMetrics", "logs": "resourceLogs", "traces": "resourceSpans"}[
        signal
    ]
    groups = scoped.get(root_key, []) or []
    if not groups:
        raise ValueError(f"OTLP {signal} payload contains no resource groups")

    primary_raw_service = str(scope["service_name"])[:120]
    primary_canonical_id = canonical_app_service_id(
        scope["application_id"], scope["environment"], primary_raw_service
    )

    for index, resource_group in enumerate(groups):
        resource = resource_group.setdefault("resource", {})
        attrs = list(resource.get("attributes") or [])
        raw_map = _raw_attributes(attrs)
        raw_service = str(raw_map.get("service.name") or scope["service_name"])[:120]
        canonical_id = canonical_app_service_id(
            scope["application_id"], scope["environment"], raw_service
        )
        if index == 0:
            primary_raw_service = raw_service
            primary_canonical_id = canonical_id

        filtered = [
            item
            for item in attrs
            if not (
                isinstance(item, dict)
                and item.get("key") in {"service.name", "deployment.environment.name"}
            )
        ]
        trusted = {
            "service.name": canonical_id,
            "deployment.environment.name": scope["environment"],
            "prohori.application.id": scope["application_id"],
            "prohori.canonical_service_id": canonical_id,
            "prohori.logical_service_name": raw_service,
            "prohori.environment": scope["environment"],
            "prohori.provenance": "connected-app-otlp",
        }
        filtered.extend(
            {"key": key, "value": {"stringValue": str(val)}} for key, val in trusted.items()
        )
        resource["attributes"] = filtered

    return scoped, primary_raw_service, primary_canonical_id, record_count


def _cursor_key(metric_name: str, attrs: dict[str, Any]) -> str:
    relevant = {
        k: attrs[k]
        for k in sorted(attrs)
        if k
        in {
            "http.method",
            "http.request.method",
            "http.status_code",
            "http.response.status_code",
            "http.route",
            "http.target",
            "url.path",
            "outcome",
        }
    }
    raw = json.dumps({"m": metric_name, "a": relevant}, sort_keys=True, separators=(",", ":"))
    return sha256(raw.encode("utf-8")).hexdigest()[:24]


def _extract_status(attrs: dict[str, Any]) -> int | None:
    raw = attrs.get("http.response.status_code", attrs.get("http.status_code"))
    try:
        return int(raw) if raw is not None else None
    except (TypeError, ValueError):
        return None


def _extract_route(attrs: dict[str, Any]) -> str:
    route = attrs.get("http.route") or attrs.get("url.path") or attrs.get("http.target") or "/"
    text = sanitize_text(str(route), limit=200)
    return text.split("?", 1)[0] or "/"


def _sum_to_ms(metric: dict[str, Any], point: dict[str, Any]) -> float | None:
    unit = str(metric.get("unit") or "").lower()
    raw_sum = point.get("sum")
    if raw_sum is None:
        return None
    try:
        val = float(raw_sum)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(val) or val < 0:
        return None
    return val * 1000.0 if unit == "s" else val


def extract_http_metric_observations(
    payload: dict[str, Any],
    *,
    application_id: str,
    canonical_service_id: str,
    cursors: dict[str, Any],
    now: datetime,
) -> tuple[list[dict[str, Any]], dict[str, Any], int]:
    """Normalize OTLP HTTP metrics into ``request`` and ``coverage`` observations.

    Uses standard HTTP server duration histograms as the primary source and only falls
    back to request counters if no HTTP duration histogram exists in the batch, avoiding
    double counting. Tracks cumulative datapoint cursors in ``cursors``.
    """
    next_cursors = deepcopy(cursors)
    all_metrics: list[dict[str, Any]] = []
    for rg in payload.get("resourceMetrics", []) or []:
        for sg in rg.get("scopeMetrics", []) or []:
            all_metrics.extend(sg.get("metrics", []) or [])

    has_primary = any(
        str(m.get("name") or "") in PRIMARY_HTTP_DURATION_METRICS for m in all_metrics
    )
    observations: list[dict[str, Any]] = []
    extracted_requests = 0
    earliest_at: datetime | None = None
    latest_at: datetime | None = None

    for metric in all_metrics:
        name = str(metric.get("name") or "")
        if has_primary:
            if name not in PRIMARY_HTTP_DURATION_METRICS:
                continue
        elif name not in FALLBACK_HTTP_COUNT_METRICS:
            continue

        if "histogram" in metric:
            points = metric["histogram"].get("dataPoints", []) or []
            is_histogram = True
        elif "sum" in metric:
            points = metric["sum"].get("dataPoints", []) or []
            is_histogram = False
        else:
            continue

        for point in points:
            attrs = _otlp_attributes(point.get("attributes", []))
            ckey = _cursor_key(name, attrs)
            start_nano = str(point.get("startTimeUnixNano") or "")
            time_nano = str(point.get("timeUnixNano") or "")
            occurred_at = _timestamp(time_nano, now)
            earliest_at = min(earliest_at, occurred_at) if earliest_at else occurred_at
            latest_at = max(latest_at, occurred_at) if latest_at else occurred_at

            if is_histogram:
                try:
                    cum_count = int(point.get("count", 0))
                except (TypeError, ValueError):
                    cum_count = 0
                cum_sum_ms = _sum_to_ms(metric, point) or 0.0
            else:
                raw_val = point.get("asInt", point.get("asDouble", 0))
                try:
                    cum_count = int(float(raw_val))
                except (TypeError, ValueError):
                    cum_count = 0
                cum_sum_ms = 0.0

            prev = next_cursors.get(ckey) if isinstance(next_cursors.get(ckey), dict) else None
            if prev and prev.get("start") == start_nano and cum_count >= int(prev.get("count", 0)):
                delta_count = cum_count - int(prev.get("count", 0))
                delta_sum_ms = max(0.0, cum_sum_ms - float(prev.get("sum_ms", 0.0)))
            else:
                delta_count = max(0, cum_count)
                delta_sum_ms = max(0.0, cum_sum_ms)

            next_cursors[ckey] = {
                "start": start_nano,
                "count": cum_count,
                "sum_ms": cum_sum_ms,
                "at": occurred_at.isoformat(),
            }
            if delta_count <= 0:
                continue

            status_code = _extract_status(attrs)
            outcome_attr = str(attrs.get("outcome") or "").lower()
            failed = (status_code is not None and status_code >= 500) or (
                status_code is None and outcome_attr in {"error", "application_exception", "failed"}
            )
            route = _extract_route(attrs)
            avg_latency_ms = (
                round(delta_sum_ms / delta_count, 3) if is_histogram and delta_count > 0 else None
            )
            emit_count = min(delta_count, MAX_REQUESTS_PER_DATAPOINT)
            req_time = min(occurred_at, now) - timedelta(milliseconds=50)
            for idx in range(emit_count):
                dedup = f"app:{application_id}:metric:{ckey}:{time_nano}:{cum_count}:{idx}"
                obs_hash = sha256(dedup.encode("utf-8")).hexdigest()[:32]
                obs_id = f"obs-{obs_hash}"
                ev_id = f"ev-{obs_hash}"
                req_id = f"req-{obs_hash[:16]}"
                observations.append(
                    {
                        "id": obs_id,
                        "evidence_id": ev_id,
                        "observation_type": "request",
                        "observed_at": req_time,
                        "window_start": req_time,
                        "window_end": req_time,
                        "deduplication_key": dedup,
                        "locator": f"prom://{canonical_service_id}/{name}#{ckey}",
                        "payload": {
                            "application_id": application_id,
                            "signal": "metrics",
                            "attributes": {
                                "producer": "connected-app-otlp",
                                "request_id": req_id,
                                "attempt_number": 1,
                                "outcome": "error" if failed else "success",
                                "final": True,
                                "http_status": status_code,
                                "http.response.status_code": status_code,
                                "latency_ms": avg_latency_ms,
                                "route": route,
                                "edge_path": True,
                                "metric_name": name,
                            },
                        },
                        "evidence_payload": {
                            "application_id": application_id,
                            "service_id": canonical_service_id,
                            "metric_name": name,
                            "http_status": status_code,
                            "latency_ms": avg_latency_ms,
                            "route": route,
                            "provenance": "connected-app-otlp",
                        },
                    }
                )
            extracted_requests += emit_count

    if all_metrics:
        cov_end = latest_at or now
        last_cov_raw = next_cursors.get("__last_coverage_end__")
        complete_seconds = 10
        if isinstance(last_cov_raw, str):
            try:
                last_cov = datetime.fromisoformat(last_cov_raw)
                gap_seconds = (cov_end - last_cov).total_seconds()
                if 0 < gap_seconds <= 60:
                    complete_seconds = max(1, min(60, math.ceil(gap_seconds)))
            except ValueError:
                pass
        next_cursors["__last_coverage_end__"] = cov_end.isoformat()
        cov_dedup = f"app:{application_id}:cov:{cov_end.isoformat()}"
        cov_hash = sha256(cov_dedup.encode("utf-8")).hexdigest()[:32]
        observations.append(
            {
                "id": f"obs-{cov_hash}",
                "evidence_id": f"ev-{cov_hash}",
                "observation_type": "coverage",
                "observed_at": cov_end,
                "window_start": cov_end - timedelta(seconds=complete_seconds),
                "window_end": cov_end,
                "deduplication_key": cov_dedup,
                "locator": f"otlp://{canonical_service_id}/metrics/coverage",
                "payload": {
                    "application_id": application_id,
                    "attributes": {
                        "route": "*",
                        "complete_seconds": complete_seconds,
                        "producer": "connected-app-otlp",
                    },
                },
                "evidence_payload": {
                    "application_id": application_id,
                    "service_id": canonical_service_id,
                    "complete_seconds": complete_seconds,
                    "provenance": "connected-app-otlp",
                },
            }
        )

    return observations, next_cursors, extracted_requests
