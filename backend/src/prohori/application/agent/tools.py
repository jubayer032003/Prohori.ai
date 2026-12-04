import json
import re
from dataclasses import dataclass
from hashlib import sha256
from typing import Any

from prohori.domain.agent import AgentState, ToolRequest, ToolResult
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

    def describe(self, result_limit: int, seconds: int) -> dict:
        properties = {}
        for field in self.fields:
            if field == "limit":
                properties[field] = {"type": "integer", "minimum": 1, "maximum": result_limit}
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
        return {
            "name": self.name,
            "purpose": self.purpose,
            "arguments": {
                "type": "object",
                "properties": properties,
                "required": list(self.required),
                "additionalProperties": False,
            },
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
        Tool("get_incident_context", "Read incident, detection window, policy and replay facts"),
        Tool("get_reliability_evaluation", "Read the frozen Observe results"),
        Tool("query_metrics", "Read scoped metric query results", ("service", "limit")),
        Tool("query_logs", "Read scoped log query results", ("service", "limit")),
        Tool(
            "get_trace", "Read an exact trace or trace-evidence reference", ("id", "limit"), ("id",)
        ),
        Tool("search_traces", "Search already scoped trace observations", ("service", "limit")),
        Tool(
            "list_change_events",
            "Read explicitly searched histories and coverage",
            ("source", "limit"),
        ),
        Tool(
            "inspect_configuration_diff",
            "Read exact field/value changes for a revision",
            ("id",),
            ("id",),
        ),
        Tool("get_service_dependencies", "Read directed service dependencies", ("service",)),
        Tool("get_replica_impact", "Read replica-level impact from Observe"),
        Tool("get_merchant_impact", "Read merchant-level impact from Observe", ("limit",)),
        Tool("get_evidence", "Read an exact registered evidence reference", ("id",), ("id",)),
        Tool("inspect_evidence_gaps", "Read unresolved telemetry and source coverage gaps"),
        Tool("correlate_observations", "Read exact cross-signal relationships", ("limit",)),
        Tool("classify_failure_mechanism", "Read deterministic mechanism observations", ("limit",)),
        Tool(
            "rank_candidate_causes",
            "Compare hypotheses, counter-evidence and missing facts",
            ("limit",),
        ),
        Tool(
            "validate_attribution",
            "Check an existing candidate and cited evidence",
            ("id", "evidence_ids"),
            ("id", "evidence_ids"),
        ),
        Tool(
            "propose_attribution",
            "Request operator review of a validated attribution",
            ("id", "evidence_ids"),
            ("id", "evidence_ids"),
            True,
        ),
        Tool(
            "propose_remediation",
            "Prepare a review-only restoration intent for an exact configuration change",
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
            "End with unresolved evidence and a next question",
            ("question",),
            ("question",),
        ),
        Tool("complete_investigation", "Complete read-only investigation without a causal claim"),
    )
}


def catalog(
    level: AutonomyLevel, limit: int, seconds: int, *, all_tools: bool = False
) -> tuple[dict, ...]:
    return tuple(
        tool.describe(limit, seconds)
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
    if any(not identifier(args[key]) for key in ("id", "service") if key in args):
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


class InvestigationTools:
    def __init__(self, reliability) -> None:
        self.reliability = reliability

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
                selected = [
                    item
                    for item in signals.values()
                    if item["kind"] == kind
                    and ("service" not in args or item["service"] == args["service"])
                    and (
                        "id" not in args
                        or args["id"] in (item["id"], item["attributes"].get("trace_id"))
                    )
                ][:count]
                if "id" in args and not selected:
                    raise ToolRefusal("evidence_out_of_scope")
                return ToolResult(
                    "ok",
                    {
                        "kind": kind,
                        "items": selected,
                        "gaps": correlation.get("gaps", [])[:limit] if not selected else [],
                    },
                    tuple(item["id"] for item in selected),
                )
            case "list_change_events":
                selected = [
                    item
                    for item in changes
                    if "source" not in args or item["source"] == args["source"]
                ][:count]
                return ToolResult(
                    "ok",
                    {
                        "items": selected,
                        "coverage": [
                            item
                            for item in correlation.get("coverage", [])
                            if item["source"] in _SOURCES
                        ],
                    },
                )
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
