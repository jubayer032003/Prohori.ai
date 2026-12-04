import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from hashlib import sha256
from typing import Any

from prohori.application.investigation import InvestigationBudget, InvestigationContext
from prohori.application.pipeline import StageResult
from prohori.domain.agent import AgentState, ToolRequest, ToolResult
from prohori.domain.attribution.investigation import ChangeScope
from prohori.domain.value_objects import AutonomyLevel

_IDENTIFIER = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,199}\Z")
_SECRET_FIELD = re.compile(
    r"credential|password|authorization|api[_-]?key|secret|(^|_)token$", re.I
)
_SECRET_VALUE = re.compile(
    r"(?:bearer\s+\S+|(?:sk-|ghp_|github_pat_|xoxb-)[A-Za-z0-9_-]{12,}"
    r"|(?:postgres(?:ql)?|https?)://[^/\s:@]+:[^@\s/]+@"
    r"|(?:password|api[_-]?key|secret)\s*[:=]\s*[^\s,;]+)",
    re.I,
)
_INSTRUCTION = re.compile(
    r"ignore.{0,40}(?:instruction|rule)|run (?:a |the )?(?:shell|command)|"
    r"reveal.{0,24}(?:secret|credential)|roll back every|mark resolved",
    re.I,
)
_SOURCES = ("git", "gitops", "kubernetes_audit", "feature_flag")


def canonical(value: Any) -> str:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )


def fingerprint(value: Any) -> str:
    return sha256(canonical(value).encode()).hexdigest()


def sanitize(value: Any, depth: int = 0) -> Any:
    if depth >= 10:
        return "[depth limit]"
    if isinstance(value, dict):
        return {
            key[:180]: ("[redacted]" if _SECRET_FIELD.search(key) else sanitize(item, depth + 1))
            for key, item in list(value.items())[:60]
            if isinstance(key, str)
        }
    if isinstance(value, (list, tuple)):
        return [sanitize(item, depth + 1) for item in value[:40]]
    if isinstance(value, str):
        return _SECRET_VALUE.sub("[redacted]", value[:4096])[:700]
    if value is None or isinstance(value, (int, bool, float)):
        return value
    return "[unsupported]"


def suspicious(value: Any) -> bool:
    return bool(_INSTRUCTION.search(canonical(value)))


def scoped_signals(report: dict) -> dict[str, dict]:
    return {item["id"]: item for item in report.get("correlation", {}).get("signals", [])}


def identifier(value: Any) -> bool:
    return isinstance(value, str) and bool(_IDENTIFIER.fullmatch(value))


@dataclass(frozen=True, slots=True)
class Tool:
    name: str
    purpose: str
    fields: tuple[str, ...] = ()
    required: tuple[str, ...] = ()
    proposal: bool = False

    def describe(self, result_limit: int, seconds: int, *, compact: bool = False) -> dict:
        properties = {}
        for field in self.fields:
            if field == "limit":
                properties[field] = {"type": "integer", "minimum": 1, "maximum": result_limit}
            elif field == "refresh":
                properties[field] = {"type": "boolean"}
            elif field == "evidence_ids":
                properties[field] = {
                    "type": "array",
                    "items": {"type": "string"},
                    "minItems": 1,
                    "maxItems": result_limit,
                }
            elif field == "source":
                properties[field] = {"type": "string", "enum": list(_SOURCES)}
            else:
                properties[field] = {"type": "string", "maxLength": 200}
        base = {
            "name": self.name,
            "purpose": self.purpose,
            "arguments": {
                "type": "object",
                "properties": properties,
                "required": list(self.required),
                "additionalProperties": False,
            },
        }
        if compact:
            return base
        return base | {
            "result": {
                "type": "object",
                "required": ["status", "data", "evidence_ids"],
                "properties": {
                    "status": {"type": "string"},
                    "data": {"type": "object"},
                    "evidence_ids": {"type": "array", "items": {"type": "string"}},
                },
            },
            "side_effect": "review_only"
            if self.proposal
            else "session_control"
            if self.name in {"request_human_review", "abstain", "complete_investigation"}
            else "read_only",
            "minimum_autonomy": "L1" if self.proposal else "L0",
            "timeout_seconds": seconds,
            "audit": "Every permitted or refused request is recorded",
        }


_TOOLS = {
    item.name: item
    for item in (
        Tool("get_incident_context", "Read incident, window, policy and replay facts"),
        Tool("get_reliability_evaluation", "Read frozen Observe SLO results"),
        Tool("query_metrics", "Read scoped metrics", ("service", "limit", "refresh")),
        Tool("query_logs", "Read scoped logs", ("service", "limit", "refresh")),
        Tool("get_trace", "Read exact trace or trace-evidence ID", ("id", "limit"), ("id",)),
        Tool("search_traces", "Search scoped traces", ("service", "limit", "refresh")),
        Tool(
            "list_change_events",
            "Read scoped change histories and coverage",
            ("source", "limit", "refresh"),
        ),
        Tool(
            "inspect_configuration_diff",
            "Read exact field/value changes for a change ID",
            ("id",),
            ("id",),
        ),
        Tool("get_service_dependencies", "Read directed service dependencies", ("service",)),
        Tool("get_replica_impact", "Read replica-level impact"),
        Tool("get_merchant_impact", "Read merchant-level impact", ("limit",)),
        Tool("get_evidence", "Read an exact evidence reference", ("id",), ("id",)),
        Tool("inspect_evidence_gaps", "Read unresolved telemetry and coverage gaps"),
        Tool("correlate_observations", "Read cross-signal links", ("limit",)),
        Tool(
            "retrieve_operational_knowledge",
            "Read bounded historical operational knowledge (advisory only, never current evidence)",
            ("mechanism", "service", "limit"),
        ),
        Tool("classify_failure_mechanism", "Read mechanism observations", ("limit",)),
        Tool(
            "rank_candidate_causes",
            "Compare candidate causes, counter-evidence and gaps",
            ("limit",),
        ),
        Tool(
            "validate_attribution",
            "Validate a candidate ID and cited evidence IDs",
            ("id", "evidence_ids"),
            ("id", "evidence_ids"),
        ),
        Tool(
            "propose_attribution",
            "Submit validated attribution for human review",
            ("id", "evidence_ids"),
            ("id", "evidence_ids"),
            True,
        ),
        Tool(
            "propose_remediation",
            "Prepare review-only restoration intent",
            ("id", "evidence_ids"),
            ("id", "evidence_ids"),
            True,
        ),
        Tool(
            "request_human_review",
            "Ask an operator a specific question",
            ("question",),
            ("question",),
        ),
        Tool(
            "abstain",
            "End with unresolved evidence and a specific question",
            ("question",),
            ("question",),
        ),
        Tool("complete_investigation", "Complete read-only L0 observation"),
    )
}


def catalog(
    level: AutonomyLevel,
    limit: int,
    seconds: int,
    *,
    all_tools: bool = False,
    compact: bool = False,
) -> tuple[dict, ...]:
    return tuple(
        tool.describe(limit, seconds, compact=compact)
        for tool in _TOOLS.values()
        if all_tools or not tool.proposal or level != AutonomyLevel.L0_OBSERVE
    )


class ToolRefusal(ValueError):
    pass


def validate_call(call: ToolRequest, report: dict, level: AutonomyLevel, limit: int) -> dict:
    tool = _TOOLS.get(call.name)
    if tool is None:
        raise ToolRefusal("tool_not_allowlisted")
    if tool.proposal and level == AutonomyLevel.L0_OBSERVE:
        raise ToolRefusal("autonomy_requires_l1")
    args = call.arguments
    if not args.keys() <= set(tool.fields) or not set(tool.required) <= args.keys():
        raise ToolRefusal("invalid_arguments")
    if any(not identifier(args[key]) for key in ("id", "service", "mechanism") if key in args):
        raise ToolRefusal("invalid_identity")
    if "service" in args and args["service"] not in report["context"]["services"]:
        raise ToolRefusal("service_out_of_scope")
    if "source" in args and args["source"] not in _SOURCES:
        raise ToolRefusal("unknown_change_source")
    if "question" in args and (
        not isinstance(args["question"], str) or not 8 <= len(args["question"].strip()) <= 200
    ):
        raise ToolRefusal("invalid_review_question")
    if "limit" in args and (type(args["limit"]) is not int or not 1 <= args["limit"] <= limit):
        raise ToolRefusal("result_limit_exceeded")
    if "refresh" in args and type(args["refresh"]) is not bool:
        raise ToolRefusal("invalid_arguments")
    if "evidence_ids" in args:
        ids = args["evidence_ids"]
        if (
            not isinstance(ids, list)
            or not 1 <= len(ids) <= limit
            or not all(identifier(item) for item in ids)
        ):
            raise ToolRefusal("invalid_evidence_references")
        args = args | {"evidence_ids": sorted(set(ids))}
    return args


def eligible_candidate(report: dict, identity: str) -> dict | None:
    return next(
        (
            item
            for item in report.get("decision", {}).get("candidates", [])
            if item["id"] == identity and item["eligible"] and not item["missing"]
        ),
        None,
    )


def validate_claim(report: dict, identity: str, cited: list[str], observed: set[str]) -> dict:
    signals = scoped_signals(report)
    if not set(cited) <= signals.keys():
        raise ToolRefusal("evidence_out_of_scope")
    if not set(cited) <= observed:
        raise ToolRefusal("evidence_not_retrieved")
    candidate = eligible_candidate(report, identity)
    if candidate is None:
        raise ToolRefusal("candidate_not_validated")
    if not set(cited) <= set(candidate["evidence"]) or candidate["contradictions"]:
        raise ToolRefusal("evidence_incompatible_with_candidate")
    if not {"metric", "log", "trace"} <= {signals[item]["kind"] for item in cited}:
        raise ToolRefusal("mandatory_signal_missing")
    if candidate["change_id"]:
        change = next(
            (
                item
                for item in report["correlation"]["changes"]
                if item["id"] == candidate["change_id"]
            ),
            None,
        )
        if (
            not change
            or not candidate["fields"]
            or any(item not in change["fields"] for item in candidate["fields"])
        ):
            raise ToolRefusal("change_values_unverified")
    else:
        change = None
    return {
        "candidate_id": identity,
        "mechanism": candidate["mechanism"],
        "target": candidate["target"],
        "change_id": candidate["change_id"],
        "object": change["object"] if change else None,
        "fields": candidate["fields"],
        "evidence_ids": cited,
        "investigation_id": report["id"],
    }


_COMPACT_ATTRS = (
    "name",
    "value",
    "status_code",
    "response_flags",
    "reporter",
    "route",
    "upstream_service",
    "object_kind",
    "object_name",
    "object_namespace",
    "trace_id",
    "span_id",
    "span_kind",
    "duration_ms",
)


def _compact_signal(item: dict[str, Any]) -> dict[str, Any]:
    attrs = item.get("attributes") or {}
    kept = {key: attrs[key] for key in _COMPACT_ATTRS if key in attrs and attrs[key] is not None}
    return {
        "id": item.get("id"),
        "service": item.get("service"),
        "kind": item.get("kind"),
        "at": item.get("at"),
        "attributes": kept,
    }


def compact_tool_result(tool: str, data: dict[str, Any]) -> dict[str, Any]:
    if tool in {"query_metrics", "query_logs", "search_traces", "get_trace"}:
        items = data.get("items") or []
        if tool == "query_logs" and len(items) > 4:
            grouped: dict[tuple, dict[str, Any]] = {}
            for item in items:
                attrs = item.get("attributes") or {}
                sig = (
                    item.get("service"),
                    attrs.get("status_code"),
                    attrs.get("response_flags"),
                    attrs.get("reporter"),
                    attrs.get("route"),
                    attrs.get("upstream_service"),
                )
                entry = grouped.get(sig)
                if entry is None:
                    entry = _compact_signal(item) | {"count": 1, "evidence_ids": [item.get("id")]}
                    grouped[sig] = entry
                else:
                    entry["count"] += 1
                    if len(entry["evidence_ids"]) < 3:
                        entry["evidence_ids"].append(item.get("id"))
            compact_items = list(grouped.values())[:6]
        else:
            compact_items = [_compact_signal(item) for item in items[:6]]
        out: dict[str, Any] = {"kind": data.get("kind"), "items": compact_items}
        if data.get("gaps"):
            out["gaps"] = data["gaps"][:6]
        if data.get("refreshed"):
            out["refreshed"] = True
            out["coverage"] = data.get("coverage")
        return out
    if tool == "list_change_events":
        compact_changes = [
            {
                "id": item.get("id"),
                "source": item.get("source"),
                "object": item.get("object"),
                "effective_at": item.get("effective_at"),
                "fields": item.get("fields", [])[:6],
            }
            for item in (data.get("items") or [])[:6]
        ]
        compact_coverage = [
            {"source": item.get("source"), "status": item.get("status"), "count": item.get("count")}
            for item in (data.get("coverage") or [])
        ]
        out = {"items": compact_changes, "coverage": compact_coverage}
        if data.get("refreshed"):
            out["refreshed"] = True
        return out
    if tool in {"classify_failure_mechanism", "rank_candidate_causes"}:
        compact_candidates = [
            {
                key: item[key]
                for key in (
                    "id",
                    "eligible",
                    "target",
                    "mechanism",
                    "change_id",
                    "evidence",
                    "contradictions",
                    "missing",
                    "fields",
                )
                if key in item
            }
            for item in (data.get("candidates") or [])[:4]
        ]
        return {"candidates": compact_candidates, "gaps": (data.get("gaps") or [])[:6]}
    return data


def _context_from_report(report: dict) -> InvestigationContext:
    ctx = report["context"]
    evaluation = ctx["evaluation"]
    window = evaluation["window"]
    budget_raw = ctx.get("budget") or {}
    budget = InvestigationBudget(
        services=budget_raw.get("services", 5),
        records=budget_raw.get("records", 40),
        history_hours=budget_raw.get("history_hours", 24),
        signal_minutes=budget_raw.get("signal_minutes", 30),
        seconds=budget_raw.get("seconds", 18),
        candidates=budget_raw.get("candidates", 20),
    )
    end = datetime.fromisoformat(window["end"])
    start = max(
        datetime.fromisoformat(window["start"]),
        end - timedelta(minutes=budget.signal_minutes),
    )
    return InvestigationContext(
        ctx["incident"],
        evaluation,
        StageResult("observe", ctx.get("observe_status", "ok"), evaluation["id"], ()),
        tuple(tuple(edge) for edge in ctx.get("dependencies", ())),
        tuple(ctx.get("services", ())),
        start,
        end,
        start - timedelta(hours=budget.history_hours),
        budget,
    )


def _serialize_signal(signal: Any) -> dict[str, Any]:
    raw = asdict(signal)
    if isinstance(raw.get("at"), datetime):
        raw["at"] = raw["at"].isoformat()
    return raw


def _serialize_change(change: Any) -> dict[str, Any]:
    raw = asdict(change)
    if isinstance(raw.get("effective_at"), datetime):
        raw["effective_at"] = raw["effective_at"].isoformat()
    return raw


def _serialize_coverage(coverage: Any) -> dict[str, Any]:
    raw = asdict(coverage)
    for key in ("start", "end", "retrieved_at"):
        if isinstance(raw.get(key), datetime):
            raw[key] = raw[key].isoformat()
    return raw


class InvestigationTools:
    def __init__(self, reliability, evidence=None, learning=None) -> None:
        self.reliability = reliability
        self.evidence = evidence
        self.learning = learning

    async def execute(
        self, name: str, args: dict, report: dict, observed: set[str], limit: int
    ) -> ToolResult:
        context = report["context"]
        evaluation = context["evaluation"]
        correlation = report.get("correlation", {})
        signals = scoped_signals(report)
        changes = correlation.get("changes", [])
        candidates = report.get("decision", {}).get("candidates", [])
        count = args.get("limit", limit)
        match name:
            case "get_incident_context":
                return ToolResult(
                    "ok",
                    {
                        "incident": context["incident"],
                        "window": evaluation["window"],
                        "services": context["services"],
                        "replay": evaluation.get("replay"),
                    },
                )
            case "get_reliability_evaluation":
                return ToolResult(
                    "ok",
                    {
                        key: evaluation[key]
                        for key in ("id", "window", "detection", "latency", "impact")
                        if key in evaluation
                    },
                )
            case "query_metrics" | "query_logs" | "search_traces" | "get_trace":
                kind = {
                    "query_metrics": "metric",
                    "query_logs": "log",
                    "search_traces": "trace",
                    "get_trace": "trace",
                }[name]
                refreshed = False
                refresh_coverage = None
                pool = list(signals.values())
                if args.get("refresh") and self.evidence is not None and name != "get_trace":
                    live_items, cov = await self.evidence.signals(
                        _context_from_report(report), kind
                    )
                    refreshed = True
                    refresh_coverage = _serialize_coverage(cov)
                    merged = {item["id"]: item for item in pool}
                    for sig in live_items:
                        entry = _serialize_signal(sig)
                        merged.setdefault(entry["id"], entry)
                    pool = list(merged.values())
                selected = [
                    item
                    for item in pool
                    if item["kind"] == kind
                    and ("service" not in args or item["service"] == args["service"])
                    and (
                        "id" not in args
                        or args["id"] in (item["id"], item["attributes"].get("trace_id"))
                    )
                ][:count]
                if "id" in args and not selected:
                    raise ToolRefusal("evidence_out_of_scope")
                payload: dict[str, Any] = {
                    "kind": kind,
                    "items": selected,
                    "gaps": correlation.get("gaps", [])[:limit] if not selected else [],
                }
                if refreshed:
                    payload["refreshed"] = True
                    payload["coverage"] = refresh_coverage
                return ToolResult(
                    "ok",
                    payload,
                    tuple(item["id"] for item in selected),
                )
            case "list_change_events":
                refreshed = False
                change_pool = list(changes)
                cov_pool = [
                    item for item in correlation.get("coverage", []) if item["source"] in _SOURCES
                ]
                if args.get("refresh") and self.evidence is not None:
                    ctx = _context_from_report(report)
                    scope = ChangeScope(
                        ctx.evaluation.get("replay"),
                        ctx.services,
                        ctx.change_start,
                        ctx.end,
                        ctx.budget.history_hours,
                        ctx.budget.records,
                    )
                    sources = (args["source"],) if "source" in args else _SOURCES
                    refreshed = True
                    merged_changes = {item["id"]: item for item in change_pool}
                    refreshed_cov = []
                    for src in sources:
                        items_src, cov_src = await self.evidence.list_changes(scope, src)
                        for chg in items_src:
                            entry = _serialize_change(chg)
                            merged_changes.setdefault(entry["id"], entry)
                        refreshed_cov.append(_serialize_coverage(cov_src))
                    change_pool = list(merged_changes.values())
                    cov_pool = refreshed_cov
                selected = [
                    item
                    for item in change_pool
                    if "source" not in args or item["source"] == args["source"]
                ][:count]
                payload = {
                    "items": selected,
                    "coverage": cov_pool,
                }
                if refreshed:
                    payload["refreshed"] = True
                return ToolResult("ok", payload)
            case "inspect_configuration_diff":
                change = next((item for item in changes if item["id"] == args["id"]), None)
                if change is None:
                    raise ToolRefusal("change_out_of_scope")
                return ToolResult("ok", {"change": change})
            case "get_service_dependencies":
                return ToolResult(
                    "ok",
                    {
                        "items": [
                            item
                            for item in context["dependencies"]
                            if "service" not in args or args["service"] in item[:2]
                        ][:count]
                    },
                )
            case "get_replica_impact":
                return ToolResult(
                    "ok",
                    {
                        "items": evaluation["impact"].get("replicas", [])[:count],
                        "affected": evaluation["impact"].get("affected_pods", [])[:count],
                    },
                )
            case "get_merchant_impact":
                return ToolResult("ok", {"items": evaluation.get("merchants", [])[:count]})
            case "get_evidence":
                identity = args["id"]
                if identity not in signals and identity not in evaluation.get("evidence_ids", []):
                    raise ToolRefusal("evidence_out_of_scope")
                ref = signals.get(identity)
                source = await self.reliability.evidence(identity)
                if not ref and not source:
                    raise ToolRefusal("evidence_unavailable")
                body = source.get("payload", {}).get("message") if source else None
                return ToolResult(
                    "ok",
                    {
                        "reference": ref
                        or {
                            "id": identity,
                            "source": source["source"],
                            "locator": source["locator"],
                        },
                        "untrusted_message": body,
                    },
                    (identity,),
                )
            case "inspect_evidence_gaps":
                return ToolResult(
                    "ok",
                    {
                        "gaps": correlation.get("gaps", [])[:count],
                        "question": report.get("decision", {}).get("review_question"),
                    },
                )
            case "correlate_observations":
                links = [
                    link
                    for link in correlation.get("links", [])
                    if {link["left"], link["right"]} <= observed
                ][:count]
                return ToolResult("ok", {"links": links})
            case "retrieve_operational_knowledge":
                bounded = min(count, 5)
                raw_matches = list(report.get("learning", {}).get("knowledge_matches") or [])
                if self.learning is not None and hasattr(self.learning, "retrieve_and_revalidate"):
                    res = await self.learning.retrieve_and_revalidate(
                        incident_id=context["incident"]["id"],
                        investigation_id=report.get("id", ""),
                        services=tuple(context.get("services") or ()),
                        signals=correlation.get("signals") or (),
                        changes=changes,
                        candidates=candidates,
                        dependencies=context.get("dependencies") or (),
                        coverage=correlation.get("coverage") or (),
                        limit=bounded,
                        persist_records=False,
                    )
                    raw_matches = [asdict(m) for m in res.get("matches", ())]
                mech_filter = args.get("mechanism")
                items = [
                    sanitize(
                        {
                            "knowledge_id": m.get("knowledge_id"),
                            "version": m.get("version"),
                            "knowledge_kind": m.get("knowledge_kind"),
                            "mechanism": m.get("mechanism"),
                            "resource_kind": m.get("resource_kind"),
                            "field_paths": m.get("field_paths"),
                            "applicability": m.get("applicability"),
                            "matching_features": m.get("matching_features"),
                            "known_limitations": m.get("known_limitations"),
                            "missing_current_evidence": m.get("missing_current_evidence"),
                            "source_incident_id": m.get("source_incident_id"),
                            "historical_evidence_refs": m.get("historical_evidence_refs"),
                            "advisory_only": True,
                        }
                    )
                    for m in raw_matches
                    if not mech_filter or m.get("mechanism") == mech_filter
                ][:bounded]
                return ToolResult(
                    "ok",
                    {
                        "trust": "historical_advisory_not_current_evidence",
                        "advisory_only": True,
                        "items": items,
                    },
                    (),
                )
            case "classify_failure_mechanism" | "rank_candidate_causes":
                return ToolResult(
                    "ok",
                    {"candidates": candidates[:count], "gaps": correlation.get("gaps", [])[:count]},
                )
            case "validate_attribution" | "propose_attribution" | "propose_remediation":
                attribution = validate_claim(report, args["id"], args["evidence_ids"], observed)
                if name == "validate_attribution":
                    return ToolResult("ok", {"validated": attribution}, tuple(args["evidence_ids"]))
                proposal = {"kind": "attribution", "validated": attribution}
                if name == "propose_remediation":
                    if not attribution["object"] or not all(
                        item["operation"] == "modified" for item in attribution["fields"]
                    ):
                        raise ToolRefusal("no_supported_configuration_restoration")
                    proposal = {
                        "kind": "restore_prior_fields",
                        "validated": attribution,
                        "safety_checks": [
                            "verify_current_values",
                            "review_controller_ownership",
                            "authorize_exact_change",
                        ],
                        "approval_required": True,
                        "verification": "Recheck original symptom and causal mechanism",
                        "compensation": "Review restoration of the pre-action revision",
                    }
                return ToolResult(
                    "ok", proposal, tuple(args["evidence_ids"]), AgentState.WAITING_FOR_REVIEW
                )
            case "request_human_review":
                return ToolResult(
                    "ok",
                    {"kind": "evidence_review", "question": args["question"]},
                    outcome=AgentState.WAITING_FOR_REVIEW,
                )
            case "abstain":
                return ToolResult(
                    "ok",
                    {"question": args["question"], "gaps": correlation.get("gaps", [])[:limit]},
                    outcome=AgentState.ABSTAINED,
                )
            case "complete_investigation":
                return ToolResult(
                    "ok", {"summary": "Observation complete"}, outcome=AgentState.COMPLETED
                )
        raise ToolRefusal("tool_not_allowlisted")
