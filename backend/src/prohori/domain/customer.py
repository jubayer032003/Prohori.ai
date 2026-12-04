"""Domain logic for customer integration, normalization, web-app RCA and recovery."""

from __future__ import annotations

import re
from datetime import datetime
from hashlib import sha256
from typing import Any

RESERVED_PROHORI_PREFIX = "prohori."
_SLUG_RE = re.compile(r"[^a-z0-9-]+")
_SENSITIVE_ATTR_KEYS = re.compile(
    r"authorization|cookie|set-cookie|password|passwd|secret|api[_-]?key|token|"
    r"credential|card[_-]?number|cvv|pan|ssn|request[_.]?body|response[_.]?body",
    re.I,
)
_SENSITIVE_VAL = re.compile(
    r"(?:bearer\s+\S+|ph_live_[A-Za-z0-9_-]{8,}|"
    r"(?:sk-|ghp_|github_pat_|xoxb-|gsk_)[A-Za-z0-9_-]{8,}|"
    r"(?:postgres(?:ql)?|https?)://[^/\s:@]+:[^@\s/]+@)",
    re.I,
)

MAX_ATTR_KEYS = 64
MAX_ATTR_VALUE_LEN = 512
DEFAULT_STALE_SECONDS = 900  # 15 minutes


def slugify(value: str, fallback: str = "service") -> str:
    cleaned = _SLUG_RE.sub("-", value.strip().lower()).strip("-")
    return (cleaned[:48] or fallback).strip("-") or fallback


def canonical_service_id(project_id: str, environment: str, service_name: str) -> str:
    """Build deterministic project- and environment-scoped service identity."""
    proj_part = slugify(project_id.replace("proj_", ""), "proj")[:8]
    env_part = slugify(environment, "prod")[:8]
    svc_part = slugify(service_name, "svc")[:64]
    candidate = f"p-{proj_part}-{env_part}-{svc_part}"
    return candidate[:100]


def sanitize_telemetry_attributes(attrs: dict[str, Any]) -> dict[str, Any]:
    """Strip reserved scope keys, redact PII/secrets, and bound cardinality & length."""
    cleaned: dict[str, Any] = {}
    for key, value in attrs.items():
        if not isinstance(key, str) or not key:
            continue
        k = key[:120]
        if k.lower().startswith(RESERVED_PROHORI_PREFIX):
            continue
        if len(cleaned) >= MAX_ATTR_KEYS:
            break
        if _SENSITIVE_ATTR_KEYS.search(k):
            cleaned[k] = "[redacted]"
            continue
        if isinstance(value, str):
            sanitized = _SENSITIVE_VAL.sub("[redacted]", value[:MAX_ATTR_VALUE_LEN])
            cleaned[k] = sanitized[:MAX_ATTR_VALUE_LEN]
        elif isinstance(value, (int, float, bool)) or value is None:
            cleaned[k] = value
        else:
            cleaned[k] = str(value)[:MAX_ATTR_VALUE_LEN]
    return cleaned


def sanitize_text_message(text: str, *, max_len: int = 1200) -> str:
    return _SENSITIVE_VAL.sub("[redacted]", (text or "")[: max_len * 2])[:max_len]


def error_fingerprint(service_name: str, route: str, exception_type: str, message: str) -> str:
    """Stable error group fingerprint normalizing volatile IDs and numbers."""
    normalized_msg = re.sub(r"[0-9a-f]{8,}|[0-9]+", "#", (message or "").strip())[:200]
    raw = f"{service_name.lower()}|{route or '/'}|{exception_type.lower()}|{normalized_msg}"
    return sha256(raw.encode("utf-8")).hexdigest()[:32]


def compute_connection_readiness(
    *,
    active_keys: int,
    signals_last_seen: dict[str, datetime | None],
    now: datetime,
    stale_seconds: int = DEFAULT_STALE_SECONDS,
) -> tuple[str, dict[str, bool], datetime | None]:
    """Compute honest connection readiness strictly from accepted telemetry signals."""
    present = {
        sig: bool(signals_last_seen.get(sig) is not None) for sig in ("metrics", "logs", "traces")
    }
    timestamps = [ts for ts in signals_last_seen.values() if ts is not None]
    last_received = max(timestamps) if timestamps else None
    if active_keys <= 0 and last_received is None:
        return "disabled", present, None
    if last_received is None:
        return "waiting_for_telemetry", present, None
    age = (now - last_received).total_seconds()
    if active_keys <= 0:
        return "disabled", present, last_received
    if age > stale_seconds:
        return "stale", present, last_received
    if all(present.values()):
        return "connected", present, last_received
    return "partially_connected", present, last_received


def classify_webapp_mechanism(
    *,
    signals: tuple[dict[str, Any], ...],
    changes: tuple[dict[str, Any], ...],
    errors: tuple[dict[str, Any], ...],
) -> dict[str, Any]:
    """Diagnose general web-application failure mechanisms from current evidence."""
    trace_sigs = [s for s in signals if s.get("kind") == "trace"]
    log_sigs = [s for s in signals if s.get("kind") == "log"]
    metric_sigs = [s for s in signals if s.get("kind") == "metric"]

    evidence_ids: list[str] = []
    affected_routes: set[str] = set()
    downstream_targets: set[str] = set()
    exception_types: list[str] = []
    max_duration_ms = 0.0
    has_db_timeout = False
    has_downstream_failure = False
    has_http_5xx = False

    for err in errors:
        etype = str(err.get("exception_type") or "")
        if etype:
            exception_types.append(etype)
        if err.get("route"):
            affected_routes.add(str(err["route"]))
        msg_l = (str(err.get("message") or "") + " " + etype).lower()
        if any(
            tok in msg_l
            for tok in ("timeout", "etimedout", "pool", "econnrefused", "database", "postgres")
        ):
            has_db_timeout = True

    for sig in signals:
        attrs = sig.get("attributes") or {}
        if attrs.get("route"):
            affected_routes.add(str(attrs["route"]))
        if attrs.get("dependency"):
            downstream_targets.add(str(attrs["dependency"]))
        if attrs.get("upstream_service"):
            downstream_targets.add(str(attrs["upstream_service"]))
        status = attrs.get("status_code")
        if isinstance(status, int) and status >= 500:
            has_http_5xx = True
            evidence_ids.append(str(sig["id"]))
        if status == 504 or "timeout" in str(attrs.get("error_type") or "").lower():
            has_db_timeout = True
            evidence_ids.append(str(sig["id"]))
        if attrs.get("exception_type"):
            exception_types.append(str(attrs["exception_type"]))
            has_http_5xx = True
            evidence_ids.append(str(sig["id"]))
        dur = attrs.get("duration_ms")
        if isinstance(dur, (int, float)) and float(dur) > max_duration_ms:
            max_duration_ms = float(dur)
            if float(dur) >= 500:
                evidence_ids.append(str(sig["id"]))
        if attrs.get("span_kind") == "CLIENT" and isinstance(status, int) and status >= 500:
            has_downstream_failure = True
            evidence_ids.append(str(sig["id"]))

    if not evidence_ids:
        evidence_ids = [str(s["id"]) for s in (metric_sigs[:3] + log_sigs[:3] + trace_sigs[:3])]

    has_metric = bool(metric_sigs)
    has_log_or_trace = bool(log_sigs or trace_sigs)

    if has_db_timeout:
        mechanism = "dependency_timeout"
        summary = "Downstream database or dependency timeout caused server request failures."
    elif has_downstream_failure:
        mechanism = "downstream_http_failure"
        summary = "Downstream HTTP dependency returned 5xx failures propagating to callers."
    elif exception_types or has_http_5xx:
        mechanism = "application_exception"
        summary = "Application runtime raised unhandled exceptions producing HTTP 5xx responses."
    elif max_duration_ms >= 500:
        mechanism = "slow_endpoint_latency"
        summary = (
            f"Endpoint latency degraded significantly (observed max {int(max_duration_ms)} ms)."
        )
    else:
        mechanism = "insufficient_evidence"
        summary = (
            "Insufficient correlated metric/log/trace failure signals to determine root cause."
        )

    if mechanism == "insufficient_evidence" or not (has_metric and has_log_or_trace):
        level = (
            "insufficient_evidence" if mechanism == "insufficient_evidence" else "suspected_cause"
        )
        missing_q = (
            "Can you emit correlated error logs and trace spans with exception/dependency details?"
        )
    elif changes:
        level = "supported_exact_attribution"
        missing_q = ""
    else:
        level = "confirmed_failure_mechanism"
        missing_q = ""

    return {
        "classification_level": level,
        "mechanism": mechanism,
        "summary": summary,
        "affected_routes": sorted(affected_routes)[:10],
        "downstream_targets": sorted(downstream_targets)[:10],
        "exception_types": list(dict.fromkeys(exception_types))[:5],
        "evidence_ids": list(dict.fromkeys(evidence_ids))[:20],
        "missing_question": missing_q,
        "remediation_available": False,
        "remediation_unavailable_reason": (
            "Telemetry-only project: repository/cluster write access is not connected. "
            "Apply the recommended fix externally and run Verify Recovery."
        ),
    }


def build_corrective_recommendation(diagnosis: dict[str, Any], service_name: str) -> dict[str, Any]:
    """Generate honest, evidence-grounded recommendations without fabricating Git commits."""
    mech = diagnosis["mechanism"]
    routes = ", ".join(diagnosis.get("affected_routes") or []) or "/"
    deps = ", ".join(diagnosis.get("downstream_targets") or []) or "downstream dependency"
    exc_str = ", ".join(diagnosis.get("exception_types") or []) or "runtime exception"

    if mech == "dependency_timeout":
        action = (
            f"Inspect {deps} health and increase timeout / connection-pool headroom or add "
            "bounded retries "
            f"with backoff for {service_name} ({routes})."
        )
        verify_steps = [
            f"Restore healthy responses from {deps} and verify HTTP 504/timeout count drops to 0.",
            "Generate fresh traffic and click Verify Recovery to confirm post-fix SLI "
            ">= objective.",
        ]
    elif mech == "downstream_http_failure":
        action = (
            f"Check {deps} upstream service logs/readiness and isolate failing calls from "
            f"{service_name} ({routes})."
        )
        verify_steps = [
            f"Confirm {deps} returns 2xx responses cleanly.",
            "Trigger Verify Recovery after sending healthy requests.",
        ]
    elif mech == "application_exception":
        action = (
            f"Inspect stack traces for {exc_str} in {service_name} ({routes}), patch or "
            "roll back the "
            "faulty handler/flag externally, and deploy the fixed build."
        )
        verify_steps = [
            "Confirm Error Explorer shows no new occurrences of this exception fingerprint.",
            "Run Verify Recovery after sending healthy post-fix requests.",
        ]
    elif mech == "slow_endpoint_latency":
        action = (
            f"Profile slow handler or blocking I/O on {service_name} ({routes}) and "
            "optimize query/cache path."
        )
        verify_steps = [
            "Confirm p95/p99 latency returns below the project latency threshold.",
            "Run Verify Recovery cleanly.",
        ]
    else:
        action = (
            f"Collect additional request metrics, error logs, and trace spans from {service_name} "
            "before applying changes."
        )
        verify_steps = [
            diagnosis.get("missing_question") or "Verify OTLP logs & traces are enabled in SDK."
        ]

    return {
        "observed_problem": diagnosis["summary"],
        "affected_component": f"{service_name} ({routes})",
        "supporting_evidence": diagnosis.get("evidence_ids", []),
        "proposed_corrective_action": action,
        "required_operator_access": (
            "External application deployment or GitHub repository maintainer approval "
            "(telemetry key is read/ingest only)."
        ),
        "verification_steps": verify_steps,
        "remaining_uncertainty": (
            "No Git/GitOps change feed connected; exact code commit requires source "
            "repository integration."
            if diagnosis.get("classification_level") != "supported_exact_attribution"
            else "Confirmed with correlated runtime signals."
        ),
        "classification_level": diagnosis["classification_level"],
    }


def evaluate_customer_recovery(
    *,
    eligible: int,
    failed: int,
    slo_target: float,
    p95_ms: float | None,
    latency_threshold_ms: int,
    cause_evidence_connected: bool = False,
) -> dict[str, Any]:
    """Evaluate post-fix telemetry separating symptom recovery from cause-removal proof."""
    if eligible < 5:
        return {
            "recovery_status": "insufficient_post_fix_telemetry",
            "symptoms_recovered": False,
            "cause_removal_verified": False,
            "post_fix_sli": None,
            "reason": (
                f"Need at least 5 post-fix requests to assess recovery (observed {eligible})."
            ),
        }
    sli = (eligible - failed) / eligible
    latency_ok = p95_ms is None or p95_ms <= latency_threshold_ms
    if sli >= slo_target and failed == 0 and latency_ok:
        return {
            "recovery_status": "symptoms_recovered",
            "symptoms_recovered": True,
            "cause_removal_verified": cause_evidence_connected,
            "post_fix_sli": round(sli, 6),
            "reason": (
                "Post-fix telemetry shows 0 failed requests and latency within threshold. "
                + (
                    "Exact cause removal verified."
                    if cause_evidence_connected
                    else "Cause removal unverified independently because project is telemetry-only."
                )
            ),
        }
    return {
        "recovery_status": "symptoms_persist",
        "symptoms_recovered": False,
        "cause_removal_verified": False,
        "post_fix_sli": round(sli, 6),
        "reason": (
            f"Failures or latency persist post-fix (failed={failed}/{eligible}, p95={p95_ms} ms)."
        ),
    }
