"""Deterministic causal analysis over a bounded, already scoped evidence package."""

import re
from dataclasses import dataclass, field
from datetime import datetime
from hashlib import sha256
from typing import Any

MECHANISM_POLICY_VERSION = "kolapata-mechanisms-v1"


@dataclass(frozen=True, slots=True)
class ObjectIdentity:
    kind: str
    namespace: str
    name: str
    service: str


@dataclass(frozen=True, slots=True)
class FieldChange:
    path: tuple[str, ...]
    before: Any
    after: Any
    operation: str


@dataclass(frozen=True, slots=True)
class Change:
    id: str
    source: str
    object: ObjectIdentity
    effective_at: datetime | None
    fields: tuple[FieldChange, ...]
    locator: str
    provenance: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ChangeScope:
    replay: str | None
    services: tuple[str, ...]
    start: datetime
    end: datetime
    history_hours: int
    record_limit: int


@dataclass(frozen=True, slots=True)
class Coverage:
    source: str
    status: str
    start: datetime
    end: datetime
    count: int
    query: str
    provenance: str
    retrieved_at: datetime
    reason: str | None = None


@dataclass(frozen=True, slots=True)
class Signal:
    id: str
    kind: str
    source: str
    locator: str
    provenance: str
    service: str
    at: datetime | None
    attributes: dict[str, Any]


@dataclass(frozen=True, slots=True)
class Link:
    left: str
    right: str
    basis: str


@dataclass(frozen=True, slots=True)
class GraphRelationship:
    source: str
    target: str
    relation: str
    basis: str


@dataclass(frozen=True, slots=True)
class Mechanism:
    name: str
    evidence: tuple[str, ...]
    contradictions: tuple[str, ...]
    target: str | None
    at: datetime | None
    missing: tuple[str, ...]
    object: ObjectIdentity | None


@dataclass(frozen=True, slots=True)
class Candidate:
    id: str
    change_id: str | None
    target: str | None
    mechanism: str
    fields: tuple[FieldChange, ...]
    evidence: tuple[str, ...]
    contradictions: tuple[str, ...]
    missing: tuple[str, ...]
    reasons: tuple[str, ...]
    score: int
    eligible: bool


@dataclass(frozen=True, slots=True)
class Decision:
    candidates: tuple[Candidate, ...]
    proposal: str | None
    reason: str
    review_question: str


def configuration_diff(
    before: Any, after: Any, path: tuple[str, ...] = ()
) -> tuple[FieldChange, ...]:
    if isinstance(before, list) and isinstance(after, list):
        return configuration_diff(
            {str(index): item for index, item in enumerate(before)},
            {str(index): item for index, item in enumerate(after)},
            path,
        )
    if isinstance(before, dict) and isinstance(after, dict):
        changes = []
        for key in sorted(before.keys() | after.keys()):
            location = (*path, key)
            if key not in before:
                changes.append(FieldChange(location, None, after[key], "added"))
            elif key not in after:
                changes.append(FieldChange(location, before[key], None, "removed"))
            else:
                changes.extend(configuration_diff(before[key], after[key], location))
        return tuple(changes)
    if type(before) is not type(after):
        return (FieldChange(path, before, after, "type_changed"),)
    return (FieldChange(path, before, after, "modified"),) if before != after else ()


def correlate(signals: tuple[Signal, ...]) -> tuple[Link, ...]:
    indexes: dict[tuple[str, str], list[Signal]] = {}
    links: set[Link] = set()
    spans = {}
    for signal in signals:
        attrs = signal.attributes
        if signal.kind == "trace" and attrs.get("trace_id") and attrs.get("span_id"):
            spans[(attrs["trace_id"], attrs["span_id"])] = signal.id
        for key in ("trace_id", "request_id"):
            value = attrs.get(key)
            if isinstance(value, str) and value:
                indexes.setdefault((key, value), []).append(signal)
        exemplar = attrs.get("exemplar_trace_id")
        if isinstance(exemplar, str) and exemplar:
            indexes.setdefault(("Trace exemplar", exemplar), []).append(signal)
    for (key, value), group in indexes.items():
        if key == "Trace exemplar":
            for metric in group:
                links.update(
                    Link(metric.id, trace.id, key)
                    for trace in indexes.get(("trace_id", value), ())
                    if trace.kind == "trace"
                )
            continue
        for left in group:
            links.update(
                Link(left.id, right.id, key)
                for right in group
                if left.id < right.id
                and (
                    left.kind != right.kind
                    or (
                        left.kind == "log"
                        and (
                            left.service != right.service
                            or left.attributes.get("reporter") != right.attributes.get("reporter")
                        )
                    )
                )
            )
    for signal in signals:
        attrs = signal.attributes
        parent = spans.get((attrs.get("trace_id"), attrs.get("parent_span_id")))
        if parent and parent != signal.id:
            links.add(Link(parent, signal.id, "parent_span_id"))
    return tuple(sorted(links, key=lambda link: (link.left, link.right, link.basis)))


_RULES = {
    (503, "UO"): ("pending_request_overflow", "upstream_rq_pending_overflow"),
    (503, "UH"): ("host_ejection", "outlier_ejections_active"),
    (504, "UT"): ("deadline_exceeded", "upstream_rq_timeout"),
    (429, "RL"): ("rate_limit_shedding", "ratelimit_over_limit"),
}

_POOL = ("spec", "trafficPolicy", "connectionPool")
_FIELDS = {
    "pending_request_overflow": {
        ("DestinationRule", (*_POOL, "http", "http1MaxPendingRequests")),
        ("DestinationRule", (*_POOL, "tcp", "maxConnections")),
    },
    "host_ejection": {
        ("DestinationRule", ("spec", "trafficPolicy", "outlierDetection", "consecutive5xxErrors"))
    },
    "rate_limit_shedding": {("FeatureFlag", ("enabled",)), ("ConfigMap", ("data", "rateLimit"))},
}

_DURATION = re.compile(r"([0-9]+(?:\.[0-9]+)?)(ms|s)")


def _milliseconds(value: Any) -> float | None:
    match = _DURATION.fullmatch(value) if isinstance(value, str) else None
    return float(match[1]) * (1000 if match[2] == "s" else 1) if match else None


_APP_MECHANISMS = frozenset(
    {
        "application_exception",
        "http_5xx_error",
        "slow_endpoint",
        "database_error",
        "database_latency",
        "downstream_timeout",
        "dependency_failure",
        "retry_amplification",
    }
)


def _classify_application_signals(
    signals: tuple[Signal, ...], links: tuple[Link, ...]
) -> list[Mechanism]:
    """Classify ordinary non-Istio application telemetry into bounded mechanisms."""
    refs = {signal.id: signal for signal in signals}
    neighbors: dict[str, set[str]] = {}
    for link in links:
        neighbors.setdefault(link.left, set()).add(link.right)
        neighbors.setdefault(link.right, set()).add(link.left)

    grouped: dict[tuple[str, str], dict[str, Any]] = {}
    for sig in sorted(signals, key=lambda item: item.id):
        attrs = sig.attributes
        if attrs.get("reporter") in {"source", "destination"}:
            continue
        if not (
            sig.service.startswith("app-")
            or any(
                k in attrs
                for k in (
                    "exception.type",
                    "exception_type",
                    "db.system.name",
                    "db_system_name",
                    "dependency.name",
                    "dependency_name",
                    "otel_status",
                )
            )
        ):
            continue

        mech: str | None = None
        target = str(
            attrs.get("dependency.name")
            or attrs.get("dependency_name")
            or attrs.get("server.address")
            or attrs.get("server_address")
            or sig.service
        )
        exc_type = str(attrs.get("exception.type") or attrs.get("exception_type") or "")
        err_type = str(attrs.get("error.type") or attrs.get("error_type") or "")
        db_sys = str(attrs.get("db.system.name") or attrs.get("db_system_name") or "")
        dep_name = str(attrs.get("dependency.name") or attrs.get("dependency_name") or "")
        msg = str(attrs.get("message") or attrs.get("exception.message") or "").lower()
        status_code = attrs.get("status_code")
        duration_ms = attrs.get("duration_ms")
        severity = str(attrs.get("severity_text") or "").upper()
        otel_err = attrs.get("otel_status") == "ERROR" or sig.attributes.get("status_code") == 500
        retry_count = attrs.get("retry_count")

        if isinstance(retry_count, (int, float)) and retry_count >= 2:
            mech = "retry_amplification"
        elif (
            status_code == 504
            or "timeout" in err_type.lower()
            or "timed out" in msg
            or "timeout" in exc_type.lower()
        ):
            mech = "downstream_timeout"
        elif db_sys and (otel_err or exc_type or severity in {"ERROR", "FATAL"}):
            mech = "database_error"
        elif db_sys and isinstance(duration_ms, (int, float)) and duration_ms >= 250:
            mech = "database_latency"
        elif (dep_name or attrs.get("server.address")) and (
            otel_err
            or exc_type
            or severity in {"ERROR", "FATAL"}
            or (isinstance(status_code, int) and status_code >= 500)
        ):
            mech = "dependency_failure"
        elif exc_type or (sig.kind == "log" and severity in {"ERROR", "FATAL"}):
            mech = "application_exception"
        elif isinstance(status_code, int) and 500 <= status_code <= 599:
            mech = "http_5xx_error"
        elif isinstance(duration_ms, (int, float)) and duration_ms >= 500:
            mech = "slow_endpoint"

        if mech is None:
            continue

        bucket = grouped.setdefault(
            (mech, target),
            {"evidence": set(), "at": sig.at, "kinds": set()},
        )
        bucket["evidence"].add(sig.id)
        bucket["kinds"].add(sig.kind)
        if sig.at and (bucket["at"] is None or sig.at < bucket["at"]):
            bucket["at"] = sig.at
        for nid in neighbors.get(sig.id, ()):
            neighbor = refs.get(nid)
            if neighbor is not None:
                bucket["evidence"].add(neighbor.id)
                bucket["kinds"].add(neighbor.kind)

    results: list[Mechanism] = []
    for (mech, target), info in sorted(grouped.items()):
        missing: list[str] = []
        if "metric" not in info["kinds"]:
            missing.append("Linked error/latency metric observation")
        if "log" not in info["kinds"] and "trace" not in info["kinds"]:
            missing.append("Linked error log or trace span")
        missing.append("Source-code or deployment change history for exact change attribution")
        results.append(
            Mechanism(
                name=mech,
                evidence=tuple(sorted(info["evidence"])),
                contradictions=(),
                target=target,
                at=info["at"],
                missing=tuple(missing),
                object=None,
            )
        )
    return results


def classify(signals: tuple[Signal, ...], links: tuple[Link, ...]) -> tuple[Mechanism, ...]:
    refs = {signal.id: signal for signal in signals}
    neighbors: dict[str, set[str]] = {}
    for link in links:
        neighbors.setdefault(link.left, set()).add(link.right)
        neighbors.setdefault(link.right, set()).add(link.left)
    observations = []
    for log in sorted(signals, key=lambda item: item.id):
        if log.kind != "log":
            continue
        data = log.attributes
        target = data.get("upstream_service")
        status = data.get("status_code")
        flag = data.get("response_flags")
        reporter = data.get("reporter")
        rule = _RULES.get((status, flag))
        if reporter != "source":
            continue
        if rule is None:
            if isinstance(status, int) and 500 <= status <= 599 and flag in ("-", ""):
                rule = (
                    "dependency_saturation" if data.get("dependency") else "application_failure",
                    "db_pool_saturation" if data.get("dependency") else "application_errors",
                )
            else:
                continue
        name, metric_name = rule
        shares = [refs[identity] for identity in sorted(neighbors.get(log.id, ()))]
        metrics = [
            item.id
            for item in shares
            if item.kind == "metric"
            and item.attributes.get("name") == metric_name
            and item.attributes.get("value", 0) > 0
            and item.attributes.get("upstream_service") == target
            and target
        ]
        clients = [
            item.id
            for item in shares
            if item.kind == "trace"
            and item.service == log.service
            and item.attributes.get("span_kind") == "CLIENT"
            and item.attributes.get("upstream_service") == target
            and target
        ]
        servers = [
            item.id
            for item in shares
            if item.kind == "trace"
            and item.service == target
            and item.attributes.get("span_kind") == "SERVER"
        ]
        destination_logs = [
            item.id
            for item in shares
            if item.kind == "log"
            and item.service == target
            and item.attributes.get("reporter") == "destination"
            and item.attributes.get("status_code") == status
        ]
        app = name in {"application_failure", "dependency_saturation"}
        missing = []
        if not metrics:
            missing.append(f"Linked positive {metric_name} metric for the exact upstream")
        if not clients:
            missing.append("Linked caller CLIENT span for the exact upstream")
        dependency_traces = [
            item.id
            for item in shares
            if name == "dependency_saturation"
            and item.kind == "trace"
            and item.attributes.get("dependency") == data["dependency"]
            and item.attributes.get("error_type") == "connection_pool_exhausted"
        ]
        if app and not (servers and destination_logs):
            missing.append("Matching destination reporter log and upstream SERVER span")
        if name == "dependency_saturation" and not dependency_traces:
            missing.append("Linked dependency span reporting connection pool exhaustion")
        object_keys = ("object_kind", "object_namespace", "object_name")
        obj = (
            ObjectIdentity(*(data[key] for key in object_keys), target)
            if target and all(isinstance(data.get(key), str) and data[key] for key in object_keys)
            else None
        )
        observations.append(
            Mechanism(
                name,
                tuple(
                    sorted(
                        {
                            log.id,
                            *metrics,
                            *clients,
                            *servers,
                            *destination_logs,
                            *dependency_traces,
                        }
                    )
                ),
                tuple(sorted((*servers, *destination_logs)))
                if not app and name != "deadline_exceeded"
                else (),
                data.get("dependency") if name == "dependency_saturation" else target,
                log.at,
                tuple(missing),
                obj,
            )
        )
    observations.extend(_classify_application_signals(signals, links))
    return tuple(observations)


def _relevant(change: Change, mechanism: str) -> tuple[FieldChange, ...]:
    def relevant(field: FieldChange) -> bool:
        if field.operation != "modified":
            return False
        path = field.path
        if mechanism == "deadline_exceeded":
            before, after = _milliseconds(field.before), _milliseconds(field.after)
            return (
                change.object.kind == "VirtualService"
                and path[:2] == ("spec", "http")
                and path[-1] == "timeout"
                and before is not None
                and after is not None
                and 0 < after < before
            )
        if (change.object.kind, path) not in _FIELDS.get(mechanism, set()):
            return False
        if mechanism in {"pending_request_overflow", "host_ejection"} or path == (
            "data",
            "rateLimit",
        ):
            return (
                type(field.before) is int
                and type(field.after) is int
                and 0 <= field.after < field.before
            )
        return field.before is False and field.after is True

    return tuple(field for field in change.fields if relevant(field))


def rank(
    signals: tuple[Signal, ...],
    changes: tuple[Change, ...],
    links: tuple[Link, ...],
    *,
    history_complete: bool,
    limit: int,
    knowledge_matches: tuple[Any, ...] = (),
) -> Decision:
    observations = classify(signals, links)
    candidates = []
    for change in changes:
        for mechanism in sorted({item.name for item in observations} or {"unknown"}):
            fields = _relevant(change, mechanism)
            compatible = [
                item
                for item in observations
                if item.object == change.object and item.name == mechanism
            ]
            onset = min((item.at for item in compatible if item.at is not None), default=None)
            timed = [
                item
                for item in compatible
                if change.effective_at and onset and change.effective_at < onset
            ]
            counter = tuple(sorted({ref for item in compatible for ref in item.contradictions}))
            supporting = [item for item in timed if not item.missing and not item.contradictions]
            missing = []
            reasons = []
            for condition, positive, negative in (
                (
                    compatible,
                    "Exact configuration identity in observed requests",
                    "Exact object identity and matching mechanism observations",
                ),
                (
                    fields,
                    "Changed field is mechanism-relevant",
                    "Verified before/after change to a mechanism-relevant field",
                ),
                (
                    timed,
                    "Effective before observed failure",
                    "Verified effective time before linked failure",
                ),
                (
                    supporting,
                    "Linked metric, log and trace",
                    "Mechanism-consistent linked metric, log and trace",
                ),
                (
                    history_complete,
                    "Four-source history searched",
                    "Complete coverage of the four change sources",
                ),
            ):
                (reasons if condition else missing).append(positive if condition else negative)
            if mechanism == "pending_request_overflow" and not any(
                field.path[-1] == "http1MaxPendingRequests" for field in fields
            ):
                missing.append("Verified reduction of the pending-request limit")
            if counter:
                missing.append("Resolve contradictory upstream application evidence")
            refs = tuple(sorted({ref for item in compatible for ref in item.evidence}))
            missing.extend(text for item in compatible for text in item.missing)
            candidates.append(
                Candidate(
                    sha256(f"{change.id}:{mechanism}".encode()).hexdigest()[:32],
                    change.id,
                    change.object.service,
                    mechanism,
                    fields,
                    refs,
                    counter,
                    tuple(dict.fromkeys(missing)),
                    tuple(reasons),
                    len(reasons) - 2 * bool(counter),
                    not missing,
                )
            )
    for mechanism in sorted(
        {
            (item.name, item.target)
            for item in observations
            if item.target and item.name in {"application_failure", "dependency_saturation"}
        }
    ):
        name, target = mechanism
        observed = [item for item in observations if (item.name, item.target) == mechanism]
        missing = tuple(sorted({gap for item in observed for gap in item.missing}))
        refs = tuple(sorted({ref for item in observed for ref in item.evidence}))
        candidates.append(
            Candidate(
                sha256(f"{name}:{target}".encode()).hexdigest()[:32],
                None,
                target,
                name,
                (),
                refs,
                (),
                missing,
                ("Both reporter perspectives and upstream behavior evaluated",),
                5 if not missing else 1,
                not missing,
            )
        )
    for mechanism in sorted(
        {
            (item.name, item.target)
            for item in observations
            if item.target and item.name in _APP_MECHANISMS
        }
    ):
        name, target = mechanism
        observed = [item for item in observations if (item.name, item.target) == mechanism]
        missing = tuple(sorted({gap for item in observed for gap in item.missing}))
        refs = tuple(sorted({ref for item in observed for ref in item.evidence}))
        signal_only_missing = [
            gap for gap in missing if "Source-code or deployment change history" not in gap
        ]
        reasons = (
            "Supported application failure mechanism observed in telemetry",
            *(
                ("Exact source-code attribution unavailable without change history",)
                if len(refs) >= 2
                else ()
            ),
        )
        score = len(refs) if not signal_only_missing else max(1, len(refs) - 1)
        candidates.append(
            Candidate(
                sha256(f"app:{name}:{target}".encode()).hexdigest()[:32],
                None,
                target,
                name,
                (),
                refs,
                (),
                missing,
                reasons,
                score,
                not missing,
            )
        )
    advisory_tie_break: dict[str, int] = {}
    enriched_candidates: list[Candidate] = []
    applicable_by_mech = {
        getattr(m, "mechanism", None): m
        for m in knowledge_matches
        if getattr(m, "applicability", None) == "applicable_advisory"
    }
    negative_by_mech = {
        getattr(m, "mechanism", None): m
        for m in knowledge_matches
        if getattr(m, "applicability", None) == "negative_caution"
    }
    for item in candidates:
        reasons = item.reasons
        tie = 0
        if item.eligible and not item.contradictions and item.mechanism in applicable_by_mech:
            km = applicable_by_mech[item.mechanism]
            reasons = (
                *reasons,
                f"Corroborated by validated knowledge {km.knowledge_id} v{km.version} "
                "(advisory tie-break; revalidated on current evidence)",
            )
            tie = -1
        elif item.mechanism in negative_by_mech:
            km = negative_by_mech[item.mechanism]
            reasons = (
                *reasons,
                f"Prior negative knowledge {km.knowledge_id} v{km.version} flagged caution",
            )
            tie = 1
        advisory_tie_break[item.id] = tie
        enriched_candidates.append(
            Candidate(
                item.id,
                item.change_id,
                item.target,
                item.mechanism,
                item.fields,
                item.evidence,
                item.contradictions,
                item.missing,
                reasons,
                item.score,
                item.eligible,
            )
        )
    ordered = tuple(
        sorted(
            enriched_candidates,
            key=lambda item: (
                not item.eligible,
                -item.score,
                advisory_tie_break.get(item.id, 0),
                item.id,
            ),
        )
    )
    eligible = [item for item in ordered if item.eligible]
    if (
        len(eligible) == 1
        and history_complete
        and (len(ordered) > 1 or eligible[0].change_id is None)
    ):
        return Decision(
            ordered[:limit],
            eligible[0].id,
            "supported_proposal",
            "Does the leading explanation account for the linked observations and alternatives?",
        )
    if len(eligible) > 1:
        return Decision(
            ordered[:limit],
            None,
            "competing_supported_candidates",
            "Which revision or dependency was effective for the affected requests?",
        )
    gaps = [gap for item in observations for gap in item.missing]
    question = (
        f"Can you supply {gaps[0]}?"
        if gaps
        else "Can you verify the effective configuration and provide a linked caller trace, "
        "proxy log and metric for onset?"
    )
    return Decision(ordered[:limit], None, "insufficient_evidence", question)
