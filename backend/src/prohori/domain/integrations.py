"""Pure domain helpers for connected application identity, keys, and telemetry hygiene."""

from __future__ import annotations

import re
import secrets
from datetime import datetime, timedelta
from hashlib import sha256
from typing import Any

_SLUG_RE = re.compile(r"[^a-z0-9-]+")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SECRET_RE = re.compile(
    r"(?:bearer\s+[A-Za-z0-9._~+/-]+=*|ph_live_[A-Za-z0-9_-]+|"
    r"(?:sk-|ghp_|github_pat_|xoxb-)[A-Za-z0-9_-]{8,}|"
    r"(?:postgres(?:ql)?|https?)://[^/\s:@]+:[^@\s/]+@)",
    re.IGNORECASE,
)
_RESERVED_ATTR_KEYS = frozenset(
    {
        "prohori.application.id",
        "prohori.canonical_service_id",
        "prohori.logical_service_name",
        "prohori.environment",
        "prohori.provenance",
        "prohori.workspace.id",
        "prohori.project.id",
        "prohori.environment.id",
    }
)


def slugify(value: str, fallback: str = "app") -> str:
    """Return a bounded lowercase slug using only [a-z0-9-]."""
    cleaned = _SLUG_RE.sub("-", value.strip().lower()).strip("-")
    return (cleaned or fallback)[:40].strip("-") or fallback


def canonical_app_service_id(application_id: str, environment: str, service_name: str) -> str:
    """Return a collision-free service ID matching ``^[a-z0-9_-]{1,100}$``.

    Two connected applications with identical ``service.name`` receive distinct
    canonical service IDs so telemetry, evaluations, and incidents remain isolated.
    """
    app_short = slugify(application_id.removeprefix("app_"), "app")[:12]
    env_slug = slugify(environment, "dev")[:12]
    svc_slug = slugify(service_name, "service")[:32]
    digest = sha256(f"{application_id}|{environment}|{service_name}".encode()).hexdigest()[:10]
    candidate = f"app-{app_short}-{env_slug}-{svc_slug}-{digest}"
    return candidate[:100]


def generate_ingestion_key() -> tuple[str, str, str]:
    """Generate ``(raw_secret, key_prefix, key_hash)`` for OTLP bearer auth."""
    raw_secret = f"ph_live_{secrets.token_urlsafe(32)}"
    return raw_secret, raw_secret[:16], hash_ingestion_key(raw_secret)


def hash_ingestion_key(raw_key: str) -> str:
    """Return the SHA-256 digest stored at rest instead of the raw API key."""
    return sha256(raw_key.encode("utf-8")).hexdigest()


def sanitize_text(value: str, limit: int = 512) -> str:
    """Strip control characters and redact embedded credentials from untrusted telemetry."""
    cleaned = _CONTROL_RE.sub(" ", str(value))
    redacted = _SECRET_RE.sub("[redacted]", cleaned)
    return redacted[:limit]


def sanitize_attributes(attrs: dict[str, Any], *, max_items: int = 64) -> dict[str, Any]:
    """Sanitize OTLP attribute dictionaries and drop caller-supplied ``prohori.*`` keys."""
    result: dict[str, Any] = {}
    for key, raw_value in list(attrs.items())[:max_items]:
        if not isinstance(key, str) or not key:
            continue
        lower = key.lower()
        if lower.startswith("prohori.") or lower in _RESERVED_ATTR_KEYS:
            continue
        if any(token in lower for token in ("authorization", "password", "secret", "api_key")):
            result[key[:120]] = "[redacted]"
        elif isinstance(raw_value, str):
            result[key[:120]] = sanitize_text(raw_value, limit=256)
        elif isinstance(raw_value, (int, float, bool)) or raw_value is None:
            result[key[:120]] = raw_value
        else:
            result[key[:120]] = sanitize_text(str(raw_value), limit=256)
    return result


def compute_integration_status(
    signals_seen: dict[str, Any] | None,
    *,
    disabled: bool,
    now: datetime,
    stale_after_minutes: int = 15,
) -> dict[str, Any]:
    """Derive honest integration health from actual persisted signal timestamps."""
    if disabled:
        return {
            "status": "disabled",
            "metrics_received": False,
            "logs_received": False,
            "traces_received": False,
            "signals": {"metrics": False, "logs": False, "traces": False},
        }
    seen = signals_seen or {}
    cutoff = now - timedelta(minutes=stale_after_minutes)
    recent: dict[str, bool] = {}
    ever: dict[str, bool] = {}
    for signal in ("metrics", "logs", "traces"):
        entry = seen.get(signal)
        last_raw = entry.get("last_seen_at") if isinstance(entry, dict) else None
        ever[signal] = bool(last_raw)
        if isinstance(last_raw, str):
            try:
                last_at = datetime.fromisoformat(last_raw)
                recent[signal] = last_at >= cutoff
            except ValueError:
                recent[signal] = False
        else:
            recent[signal] = False

    if not any(ever.values()):
        status = "waiting_for_telemetry"
    elif not any(recent.values()):
        status = "stale"
    elif all(recent.values()):
        status = "connected"
    else:
        status = "partially_connected"

    return {
        "status": status,
        "metrics_received": ever["metrics"],
        "logs_received": ever["logs"],
        "traces_received": ever["traces"],
        "signals": {
            "metrics": {
                "received": ever["metrics"],
                "recent": recent["metrics"],
                "last_seen_at": (seen.get("metrics") or {}).get("last_seen_at")
                if isinstance(seen.get("metrics"), dict)
                else None,
                "count": int((seen.get("metrics") or {}).get("count", 0))
                if isinstance(seen.get("metrics"), dict)
                else 0,
            },
            "logs": {
                "received": ever["logs"],
                "recent": recent["logs"],
                "last_seen_at": (seen.get("logs") or {}).get("last_seen_at")
                if isinstance(seen.get("logs"), dict)
                else None,
                "count": int((seen.get("logs") or {}).get("count", 0))
                if isinstance(seen.get("logs"), dict)
                else 0,
            },
            "traces": {
                "received": ever["traces"],
                "recent": recent["traces"],
                "last_seen_at": (seen.get("traces") or {}).get("last_seen_at")
                if isinstance(seen.get("traces"), dict)
                else None,
                "count": int((seen.get("traces") or {}).get("count", 0))
                if isinstance(seen.get("traces"), dict)
                else 0,
            },
        },
    }
