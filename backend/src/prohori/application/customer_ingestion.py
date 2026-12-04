"""Normalize standard OTLP payloads into project-scoped persistence records."""

from __future__ import annotations

from copy import deepcopy
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any

from prohori.domain.customer import (
    canonical_service_id,
    sanitize_telemetry_attributes,
    sanitize_text_message,
)


def _value(raw: Any) -> Any:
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
        return [_value(v) for v in raw["arrayValue"].get("values", [])]
    if "kvlistValue" in raw:
        return _attributes(raw["kvlistValue"].get("values", []))
    return str(raw)[:512]


def _attributes(items: Any) -> dict[str, Any]:
    if isinstance(items, dict):
        return sanitize_telemetry_attributes(items)
    attrs: dict[str, Any] = {}
    for item in items or []:
        if isinstance(item, dict) and isinstance(item.get("key"), str):
            attrs[item["key"]] = _value(item.get("value"))
    return sanitize_telemetry_attributes(attrs)


def _resource_attributes(resource: dict[str, Any]) -> dict[str, Any]:
    return _attributes((resource or {}).get("attributes", []))


def _timestamp(nanos: Any, fallback: datetime) -> datetime:
    try:
        return datetime.fromtimestamp(int(nanos) / 1_000_000_000, tz=UTC)
    except (TypeError, ValueError, OSError, OverflowError):
        return fallback


def _identifier(prefix: str, *parts: Any) -> str:
    digest = sha256("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:40]
    return f"{prefix}_{digest}"


def _scoped_attrs(attrs: dict[str, Any], scope: dict[str, Any], service_id: str) -> dict[str, Any]:
    return attrs | {
        "prohori.workspace.id": scope["workspace_id"],
        "prohori.project.id": scope["project_id"],
        "prohori.environment.id": scope["environment"],
        "prohori.canonical_service_id": service_id,
        "prohori.provenance": "customer-otlp",
    }


def scope_otlp_payload(
    signal: str, payload: dict[str, Any], scope: dict[str, Any]
) -> dict[str, Any]:
    """Return an OTLP payload safe to forward across the trusted Collector boundary.

    Customer-provided ``prohori.*`` attributes are removed at every nesting level. The
    authoritative workspace, project, environment, canonical service, and provenance
    attributes are then stamped on each resource so Collector batching preserves scope.
    """

    scoped = deepcopy(payload)

    def strip_reserved(value: Any) -> None:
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
                strip_reserved(child)
        elif isinstance(value, list):
            for child in value:
                strip_reserved(child)

    strip_reserved(scoped)
    root_key = {"metrics": "resourceMetrics", "logs": "resourceLogs", "traces": "resourceSpans"}[
        signal
    ]
    for resource_group in scoped.get(root_key, []) or []:
        resource = resource_group.setdefault("resource", {})
        attrs = resource.setdefault("attributes", [])
        decoded = _attributes(attrs)
        service_name = str(decoded.get("service.name") or "unknown-service")[:120]
        service_id = canonical_service_id(scope["project_id"], scope["environment"], service_name)
        trusted = {
            "prohori.workspace.id": scope["workspace_id"],
            "prohori.project.id": scope["project_id"],
            "prohori.environment.id": scope["environment"],
            "prohori.canonical_service_id": service_id,
            "prohori.provenance": "customer-otlp",
        }
        attrs.extend(
            {"key": key, "value": {"stringValue": str(value)}} for key, value in trusted.items()
        )
    return scoped


def normalize_otlp(
    signal: str, payload: dict[str, Any], scope: dict[str, Any], now: datetime
) -> dict[str, list[dict[str, Any]]]:
    """Normalize decoded OTLP JSON/protobuf while replacing all trusted scope."""
    services: dict[str, dict[str, Any]] = {}
    observations: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []

    root_key = {"metrics": "resourceMetrics", "logs": "resourceLogs", "traces": "resourceSpans"}[
        signal
    ]
    scope_key = {"metrics": "scopeMetrics", "logs": "scopeLogs", "traces": "scopeSpans"}[signal]
    item_key = {"metrics": "metrics", "logs": "logRecords", "traces": "spans"}[signal]

    for resource_group in payload.get(root_key, []) or []:
        resource_attrs = _resource_attributes(resource_group.get("resource") or {})
        service_name = str(resource_attrs.get("service.name") or "unknown-service")[:120]
        service_id = canonical_service_id(scope["project_id"], scope["environment"], service_name)
        services[service_name] = {
            "service_name": service_name,
            "instance": str(resource_attrs.get("service.instance.id") or "")[:160],
            "version": str(resource_attrs.get("service.version") or "unknown")[:80],
        }
        trusted_resource = _scoped_attrs(resource_attrs, scope, service_id)
        for scope_group in resource_group.get(scope_key, []) or []:
            for item in scope_group.get(item_key, []) or []:
                if signal == "traces":
                    _trace_item(
                        item,
                        trusted_resource,
                        scope,
                        service_name,
                        service_id,
                        now,
                        observations,
                        evidence,
                        errors,
                    )
                elif signal == "logs":
                    _log_item(
                        item,
                        trusted_resource,
                        scope,
                        service_name,
                        service_id,
                        now,
                        evidence,
                        errors,
                    )
                else:
                    _metric_item(
                        item, trusted_resource, scope, service_name, service_id, now, evidence
                    )

    return {
        "services": list(services.values()),
        "observations": observations,
        "evidence": evidence,
        "errors": errors,
    }


def _trace_item(
    span: dict[str, Any],
    resource: dict[str, Any],
    scope: dict[str, Any],
    service_name: str,
    service_id: str,
    now: datetime,
    observations: list[dict[str, Any]],
    evidence: list[dict[str, Any]],
    errors: list[dict[str, Any]],
) -> None:
    attrs = _scoped_attrs(_attributes(span.get("attributes", [])), scope, service_id)
    attrs = resource | attrs
    trace_id = str(span.get("traceId") or "")
    span_id = str(span.get("spanId") or "")
    occurred = _timestamp(span.get("startTimeUnixNano"), now)
    try:
        duration_ms = max(
            0.0,
            (int(span.get("endTimeUnixNano", 0)) - int(span.get("startTimeUnixNano", 0)))
            / 1_000_000,
        )
    except (TypeError, ValueError):
        duration_ms = 0.0
    status_code = attrs.get("http.response.status_code", attrs.get("http.status_code"))
    try:
        status_code = int(status_code) if status_code is not None else None
    except (TypeError, ValueError):
        status_code = None
    route = str(attrs.get("http.route") or attrs.get("url.path") or span.get("name") or "/")[:200]
    status = span.get("status") or {}
    failed = bool(
        (status_code and status_code >= 500) or status.get("code") in (2, "STATUS_CODE_ERROR")
    )
    ev_id = _identifier("ev", scope["project_id"], "trace", trace_id, span_id)
    obs_id = _identifier("obs", scope["project_id"], "trace", trace_id, span_id)
    obs_attrs = attrs | {
        "status_code": status_code,
        "duration_ms": round(duration_ms, 3),
        "route": route,
    }
    observations.append(
        {
            "id": obs_id,
            "service_id": service_id,
            "observation_type": "request",
            "observed_at": occurred,
            "window_start": occurred,
            "window_end": occurred,
            "deduplication_key": f"customer:{scope['project_id']}:trace:{trace_id}:{span_id}",
            "payload": {
                "project_id": scope["project_id"],
                "environment": scope["environment"],
                "signal": "traces",
                "outcome": "error" if failed else "success",
                "attributes": obs_attrs,
            },
        }
    )
    evidence.append(
        {
            "id": ev_id,
            "observation_id": obs_id,
            "evidence_type": "trace",
            "source": "customer-otlp",
            "locator": f"otlp://{scope['project_id']}/traces/{trace_id}/{span_id}",
            "occurred_at": occurred,
            "payload": {
                "project_id": scope["project_id"],
                "environment": scope["environment"],
                "service_id": service_id,
                "service_name": service_name,
                "trace_id": trace_id,
                "span_id": span_id,
                "provenance": "customer-otlp",
                "attributes": obs_attrs,
            },
        }
    )
    for event in span.get("events", []) or []:
        event_attrs = _attributes(event.get("attributes", []))
        if event.get("name") == "exception":
            errors.append(
                {
                    "service_name": service_name,
                    "route": route,
                    "exception_type": event_attrs.get("exception.type", "Error"),
                    "message": event_attrs.get("exception.message", "Application exception"),
                    "stack_trace": event_attrs.get("exception.stacktrace", ""),
                    "version": resource.get("service.version", "unknown"),
                    "trace_id": trace_id,
                }
            )


def _log_item(
    record: dict[str, Any],
    resource: dict[str, Any],
    scope: dict[str, Any],
    service_name: str,
    service_id: str,
    now: datetime,
    evidence: list[dict[str, Any]],
    errors: list[dict[str, Any]],
) -> None:
    attrs = resource | _scoped_attrs(_attributes(record.get("attributes", [])), scope, service_id)
    occurred = _timestamp(record.get("timeUnixNano") or record.get("observedTimeUnixNano"), now)
    body = _value(record.get("body"))
    trace_id, span_id = str(record.get("traceId") or ""), str(record.get("spanId") or "")
    ev_id = _identifier(
        "ev", scope["project_id"], "log", occurred.isoformat(), trace_id, span_id, body
    )
    evidence.append(
        {
            "id": ev_id,
            "observation_id": None,
            "evidence_type": "log",
            "source": "customer-otlp",
            "locator": f"otlp://{scope['project_id']}/logs/{ev_id}",
            "occurred_at": occurred,
            "payload": {
                "project_id": scope["project_id"],
                "environment": scope["environment"],
                "service_id": service_id,
                "service_name": service_name,
                "trace_id": trace_id,
                "span_id": span_id,
                "body": sanitize_text_message(str(body)),
                "provenance": "customer-otlp",
                "attributes": attrs,
            },
        }
    )
    severity = str(record.get("severityText") or "").upper()
    exception_type = attrs.get("exception.type")
    if exception_type or severity in {"ERROR", "FATAL"}:
        errors.append(
            {
                "service_name": service_name,
                "route": attrs.get("http.route", "/"),
                "exception_type": exception_type or "ApplicationError",
                "message": attrs.get("exception.message") or str(body),
                "stack_trace": attrs.get("exception.stacktrace", ""),
                "version": resource.get("service.version", "unknown"),
                "trace_id": trace_id or None,
            }
        )


def _metric_item(
    metric: dict[str, Any],
    resource: dict[str, Any],
    scope: dict[str, Any],
    service_name: str,
    service_id: str,
    now: datetime,
    evidence: list[dict[str, Any]],
) -> None:
    name = str(metric.get("name") or "unnamed")[:200]
    data = next(
        (
            metric[k]
            for k in ("gauge", "sum", "histogram", "exponentialHistogram", "summary")
            if k in metric
        ),
        {},
    )
    points = data.get("dataPoints", []) or []
    for index, point in enumerate(points):
        attrs = resource | _scoped_attrs(
            _attributes(point.get("attributes", [])), scope, service_id
        )
        occurred = _timestamp(point.get("timeUnixNano"), now)
        ev_id = _identifier(
            "ev", scope["project_id"], "metric", name, occurred.isoformat(), index, attrs
        )
        value = point.get("asInt", point.get("asDouble", point.get("count")))
        evidence.append(
            {
                "id": ev_id,
                "observation_id": None,
                "evidence_type": "metric",
                "source": "customer-otlp",
                "locator": f"otlp://{scope['project_id']}/metrics/{name}/{ev_id}",
                "occurred_at": occurred,
                "payload": {
                    "project_id": scope["project_id"],
                    "environment": scope["environment"],
                    "service_id": service_id,
                    "service_name": service_name,
                    "metric_name": name,
                    "value": value,
                    "provenance": "customer-otlp",
                    "attributes": attrs,
                },
            }
        )
