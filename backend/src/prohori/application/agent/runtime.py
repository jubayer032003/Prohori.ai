import asyncio
import logging
import time
from dataclasses import asdict
from datetime import datetime
from typing import Protocol

from prohori.application.agent.tools import (
    InvestigationTools,
    ToolRefusal,
    canonical,
    catalog,
    eligible_candidate,
    fingerprint,
    sanitize,
    scoped_signals,
    suspicious,
    validate_call,
    validate_claim,
)
from prohori.application.investigation import InvestigateIncident
from prohori.domain.agent import (
    AgentLimits,
    AgentState,
    OperatorDecision,
    ReasoningInput,
    ReasoningReply,
)
from prohori.domain.ports.contracts import Clock, Reasoning
from prohori.domain.value_objects import AutonomyLevel

_DEGRADED = {"unavailable", "not_configured", "timeout", "authentication_failure", "rate_limited"}
logger = logging.getLogger(__name__)


class AgentStore(Protocol):
    async def enqueue(
        self, report: dict, actor: str, limits: AgentLimits, now: datetime
    ) -> dict: ...
    async def get(self, identity: str) -> dict | None: ...
    async def list_sessions(self, limit: int, offset: int) -> list[dict]: ...
    async def trajectory(self, identity: str, limit: int, offset: int) -> list[dict]: ...
    async def claim(self, now: datetime, limits: AgentLimits) -> dict | None: ...
    async def reserve(
        self,
        job: dict,
        now: datetime,
        *,
        model_cost: tuple[int, int] | None = None,
        tool: tuple[str, str] | None = None,
    ) -> str | None: ...
    async def finish(self, job: dict, event: dict, outcome: AgentState, now: datetime) -> None: ...
    async def controls(self, default: AutonomyLevel) -> dict: ...
    async def change_controls(
        self,
        version: int,
        level: AutonomyLevel | None,
        stop: bool | None,
        actor: str,
        key: str,
        dry_run: bool,
        now: datetime,
    ) -> dict: ...
    async def review(
        self, identity: str, decision: OperatorDecision, replacement: dict | None, now: datetime
    ) -> dict: ...
    async def cancel(self, identity: str, decision: OperatorDecision, now: datetime) -> dict: ...
    async def next_incident(self, severity: tuple[str, ...]) -> str | None: ...
    async def provider_observation(self, provider: str, model: str | None) -> dict | None: ...
    async def metrics(self) -> dict[str, int]: ...


def build_context(job: dict, report: dict, limits: AgentLimits, now: datetime) -> ReasoningInput:
    level = AutonomyLevel(job["effective_autonomy"])
    evaluation = report["context"]["evaluation"]
    incident = report["context"]["incident"]
    facts = sanitize(
        {
            "objective": "Find a supported incident mechanism or explain what evidence is missing",
            "incident": {
                key: incident.get(key)
                for key in ("id", "service", "route", "condition", "severity")
            },
            "evaluation_id": evaluation["id"],
            "window": {key: evaluation["window"][key] for key in ("start", "end", "state")},
            "replay": evaluation.get("replay"),
            "services": report["context"]["services"],
            "approval_required_for_proposals": True,
        }
    )
    successful = [item for item in job["results"] if item.get("ok")]
    facts["completed_tools"] = sorted({item["tool"] for item in successful})
    facts["retrieved_evidence_ids"] = job["observed"][: limits.result_limit * 3]
    prior = {item["tool"]: item["data"] for item in successful}
    validated = prior.get("validate_attribution", {}).get("validated")
    if validated:
        facts["validated_attribution"] = {
            key: validated[key] for key in ("candidate_id", "evidence_ids")
        }
    ranked = prior.get("rank_candidate_causes", {}).get("candidates")
    if ranked is not None:
        facts["eligible_candidate_count"] = sum(candidate["eligible"] for candidate in ranked)
        facts["candidate_summary"] = [
            {key: item[key] for key in ("id", "eligible", "evidence", "contradictions", "missing")}
            for item in ranked[:3]
        ]
    gaps = prior.get("inspect_evidence_gaps", {})
    if gaps.get("question"):
        facts["review_question"] = gaps["question"]
    tools = catalog(level, limits.result_limit, limits.tool_seconds)
    remaining = {
        key: max(0, getattr(limits, key) - job["usage"].get(key, 0))
        for key in ("steps", "model_calls", "tool_calls", "input_units", "output_total")
    }
    remaining["seconds"] = max(
        0, int((datetime.fromisoformat(job["deadline"]) - now).total_seconds())
    )
    output = min(limits.output_tokens, remaining["output_total"])
    results = []
    consumed = len(canonical((tools, facts, remaining)).encode()) + 1200
    for result in reversed(job["results"]):
        size = len(canonical(result).encode())
        if consumed + size <= limits.context_bytes:
            results.append(result)
            consumed += size
    return ReasoningInput(
        job["id"],
        job["usage"]["steps"] + 1,
        level,
        tools,
        facts,
        tuple(reversed(results)),
        remaining,
        len(results) != len(job["results"]),
        output,
    )


class AgentRuntime:
    def __init__(
        self,
        store: AgentStore,
        investigations: InvestigateIncident,
        tools: InvestigationTools,
        reasoning: Reasoning,
        fallback: Reasoning | None,
        clock: Clock,
        limits: AgentLimits,
        autonomy: AutonomyLevel,
        automatic: tuple[str, ...],
    ) -> None:
        self.store = store
        self.investigations = investigations
        self.tools = tools
        self.reasoning = reasoning
        self.fallback = fallback
        self.clock = clock
        self.limits = limits
        self.autonomy = autonomy
        self.automatic = automatic

    async def start(self, incident: str, actor: str, dry_run: bool = False) -> dict:
        controls = await self.store.controls(self.autonomy)
        if controls["stopped"]:
            raise ToolRefusal("kill_switch_active")
        report = await self.investigations.start(incident, dry_run)
        if dry_run:
            return {
                "incident_id": incident,
                "status": "dry_run",
                "investigation_id": report.get("id"),
            }
        return await self.store.enqueue(report, actor, self.limits, self.clock.now())

    async def providers(self) -> dict:
        primary = self.reasoning.readiness()
        previous = await self.store.provider_observation(primary["provider"], primary["model"])
        return {
            "primary": primary,
            "last_observed": previous,
            "fallback": self.fallback.readiness() if self.fallback else None,
        }

    async def respond(
        self, session_id: str, checkpoint_id: str, decision: OperatorDecision
    ) -> dict:
        session = await self.store.get(session_id)
        checkpoint = session.get("checkpoint") if session else None
        if checkpoint is None or checkpoint["id"] != checkpoint_id:
            raise LookupError("Checkpoint unavailable")
        replacement = None
        if decision.action == "correct":
            if checkpoint["proposal"]["kind"] != "attribution" or not decision.candidate_id:
                raise ToolRefusal("correction_requires_an_attribution_candidate")
            report = await self.investigations.store.get(session["investigation_id"])
            candidate = eligible_candidate(report, decision.candidate_id) if report else None
            if not candidate:
                raise ToolRefusal("candidate_not_validated")
            replacement = sanitize(
                validate_claim(
                    report, candidate["id"], candidate["evidence"], set(scoped_signals(report))
                )
            )
        return await self.store.review(checkpoint_id, decision, replacement, self.clock.now())

    async def work_once(self) -> None:
        await self.store.controls(self.autonomy)
        if self.automatic and not (await self.store.controls(self.autonomy))["stopped"]:
            incident = await self.store.next_incident(self.automatic)
            if incident:
                await self.start(incident, "agent-worker")
        job = await self.store.claim(self.clock.now(), self.limits)
        if not job:
            return
        started = time.monotonic()
        report = await self.investigations.store.get(job["investigation_id"])
        if not report or report["status"] == "failed":
            await self.store.finish(
                job, {"reason": "investigation_unavailable"}, AgentState.DEGRADED, self.clock.now()
            )
            return
        limits = AgentLimits(**job["limits"])
        context = build_context(job, report, limits, self.clock.now())
        serialized = canonical(asdict(context)).encode()
        input_units = len(serialized) + 1200
        if (
            context.remaining["seconds"] <= 0
            or input_units > limits.context_bytes
            or context.output_tokens < 1
        ):
            await self.store.finish(
                job,
                {"reason": "wall_or_context_or_output_budget"},
                AgentState.EXHAUSTED,
                self.clock.now(),
            )
            return
        reservation = await self.store.reserve(
            job, self.clock.now(), model_cost=(input_units, context.output_tokens)
        )
        if reservation:
            await self.store.finish(
                job, {"reason": reservation}, AgentState.EXHAUSTED, self.clock.now()
            )
            return
        provider = self.fallback if job.get("using_fallback") else self.reasoning
        if provider is None:
            await self.store.finish(
                job, {"reason": "fallback_disabled"}, AgentState.DEGRADED, self.clock.now()
            )
            return
        readiness = provider.readiness()
        model_start = time.monotonic()
        try:
            async with asyncio.timeout(min(context.remaining["seconds"], limits.model_seconds)):
                reply = await provider.decide(context)
        except TimeoutError:
            reply = ReasoningReply(str(readiness["provider"]), readiness["model"], "timeout")
        event = {
            "input_digest": fingerprint(asdict(context)),
            "step": context.step,
            "provider": reply.provider,
            "model": reply.model,
            "provider_status": reply.status,
            "input_tokens": reply.input_tokens,
            "output_tokens": reply.output_tokens,
            "context_truncated": context.truncated,
            "autonomy": context.autonomy.value,
            "model_ms": int((time.monotonic() - model_start) * 1000),
        }
        outcome = AgentState.RUNNING
        if reply.status in _DEGRADED:
            event.update(
                reason=reply.status, fallback=bool(self.fallback and not job.get("using_fallback"))
            )
            outcome = AgentState.RUNNING if event["fallback"] else AgentState.DEGRADED
        elif reply.call is None or reply.status != "available":
            event.update(reason="invalid_model_response", rejected=True)
        elif (reply.input_tokens is not None and reply.input_tokens > input_units) or (
            reply.output_tokens is not None and reply.output_tokens > context.output_tokens
        ):
            event.update(reason="provider_usage_exceeded_reservation", rejected=True)
            outcome = AgentState.EXHAUSTED
        else:
            tool_start = time.monotonic()
            outcome = await self._tool(job, report, limits, context, reply, event)
            event["tool_ms"] = int((time.monotonic() - tool_start) * 1000)
        event["duration_ms"] = int((time.monotonic() - started) * 1000)
        await self.store.finish(job, event, outcome, self.clock.now())
        logger.info(
            "agent session=%s incident=%s step=%s provider=%s outcome=%s",
            job["id"],
            job["incident_id"],
            context.step,
            reply.provider,
            outcome,
        )

    async def _tool(
        self,
        job: dict,
        report: dict,
        limits: AgentLimits,
        context: ReasoningInput,
        reply: ReasoningReply,
        event: dict,
    ) -> AgentState:
        call = reply.call
        assert call is not None
        event["tool"] = (
            call.name
            if call.name
            in {
                item["name"]
                for item in catalog(
                    context.autonomy, limits.result_limit, limits.tool_seconds, all_tools=True
                )
            }
            else "unknown_tool"
        )
        try:
            args = validate_call(call, report, context.autonomy, limits.result_limit)
            event["arguments"] = sanitize(args)
            key = fingerprint(
                (call.name, args, job["investigation_id"], report.get("completed_at"))
            )
            denied = await self.store.reserve(job, self.clock.now(), tool=(call.name, key))
            if denied:
                event.update(reason=denied, rejected=True)
                return (
                    AgentState.EXHAUSTED
                    if denied in {"duplicate_call", "tool_calls", "per_tool"}
                    else AgentState.PAUSED
                )
            remaining = (datetime.fromisoformat(job["deadline"]) - self.clock.now()).total_seconds()
            async with asyncio.timeout(min(limits.tool_seconds, max(0, remaining))):
                result = await self.tools.execute(
                    call.name, args, report, set(job["observed"]), limits.result_limit
                )
            payload = sanitize(result.data)
            if len(canonical(payload).encode()) > min(9000, limits.context_bytes // 2):
                if result.outcome == AgentState.WAITING_FOR_REVIEW:
                    raise ToolRefusal("proposal_payload_budget")
                event.update(
                    result={"truncated": True, "reason": "result_byte_budget"}, evidence_ids=[]
                )
            else:
                event.update(
                    result=payload,
                    evidence_ids=result.evidence_ids,
                    suspicious_evidence=suspicious(payload),
                )
            event["authorized"] = True
            return result.outcome
        except ToolRefusal as exc:
            event.update(reason=str(exc), rejected=True)
        except TimeoutError:
            event.update(reason="tool_timeout", rejected=True)
        return AgentState.RUNNING
