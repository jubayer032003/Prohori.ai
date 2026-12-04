import asyncio
import logging
import time
from dataclasses import asdict
from datetime import datetime, timedelta
from typing import Any, Protocol

from prohori.adapters.reasoning.rate_limit import ProviderRateLimits, summarize_rate_state
from prohori.application.agent.tools import (
    InvestigationTools,
    ToolRefusal,
    canonical,
    catalog,
    compact_tool_result,
    eligible_candidate,
    fingerprint,
    sanitize,
    scoped_signals,
    suspicious,
    validate_call,
    validate_claim,
)
from prohori.application.investigation import InvestigateIncident
from prohori.application.tracing import trace_id, trace_span
from prohori.domain.agent import (
    AgentLimits,
    AgentState,
    OperatorDecision,
    ReasoningInput,
    ReasoningReply,
)
from prohori.domain.ports.contracts import Clock, Reasoning
from prohori.domain.value_objects import AutonomyLevel

_DEGRADED = {
    "unavailable",
    "not_configured",
    "timeout",
    "authentication_failure",
    "rate_limited",
    "model_unavailable",
}
_EXTERNAL_PROVIDERS = {"groq", "openai"}
_INSTRUCTIONS_OVERHEAD_CHARS = 520
logger = logging.getLogger(__name__)


class AgentStore(Protocol):
    async def enqueue(
        self,
        report: dict,
        actor: str,
        limits: AgentLimits,
        now: datetime,
        *,
        reasoning_mode: str | None = None,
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
        model_cost: tuple[int, ...] | None = None,
        tool: tuple[str, str] | None = None,
    ) -> str | None: ...
    async def finish(
        self,
        job: dict,
        event: dict,
        outcome: AgentState,
        now: datetime,
        *,
        next_run_at: datetime | None = None,
    ) -> None: ...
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
    async def rate_limit_state(self, provider: str) -> dict[str, Any] | None: ...
    async def reserve_rate_limit(
        self,
        provider: str,
        limits: ProviderRateLimits,
        estimated_tokens: int,
        now: datetime,
    ) -> tuple[float | None, str | None]: ...
    async def reconcile_rate_limit(
        self,
        provider: str,
        estimated_tokens: int,
        actual_tokens: int | None,
        rate_limit_headers: dict[str, Any] | None,
        retry_after_seconds: float | None,
        was_rate_limited: bool,
        now: datetime,
    ) -> None: ...


def estimate_tokens(chars: int) -> int:
    return max(1, (chars + 3) // 4)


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
    facts["completed_calls"] = [
        f"{item.get('tool')}({canonical(item.get('arguments') or {})})" for item in successful
    ][-12:]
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
    if gaps.get("gaps"):
        facts["evidence_gaps"] = gaps["gaps"][:6]
    k_matches = report.get("learning", {}).get("knowledge_matches") or []
    if k_matches:
        facts["learning_advisories"] = [
            {
                "knowledge_id": item.get("knowledge_id"),
                "version": item.get("version"),
                "mechanism": item.get("mechanism"),
                "applicability": item.get("applicability"),
                "advisory_only": True,
            }
            for item in k_matches[:3]
        ]
    tools = catalog(level, limits.result_limit, limits.tool_seconds, compact=True)
    usage = job["usage"]
    remaining = {
        key: max(0, getattr(limits, key) - usage.get(key, 0))
        for key in ("steps", "model_calls", "tool_calls", "input_units", "output_total")
    }
    remaining["total_tokens"] = max(0, limits.total_tokens - usage.get("actual_total_tokens", 0))
    remaining["seconds"] = max(
        0, int((datetime.fromisoformat(job["deadline"]) - now).total_seconds())
    )
    output = min(limits.output_tokens, remaining["output_total"])
    if remaining["total_tokens"] > 0:
        output = min(output, remaining["total_tokens"])
    base_serialized = canonical((tools, facts, remaining))
    base_bytes = len(base_serialized.encode()) + _INSTRUCTIONS_OVERHEAD_CHARS
    base_chars = len(base_serialized) + _INSTRUCTIONS_OVERHEAD_CHARS
    max_prompt_bytes = min(limits.context_bytes, limits.context_tokens * 4)
    results = []
    consumed_bytes = base_bytes
    consumed_chars = base_chars
    for raw_result in reversed(job["results"][-3:]):
        compact_entry = {
            "tool": raw_result.get("tool"),
            "ok": raw_result.get("ok"),
            "data": compact_tool_result(
                str(raw_result.get("tool", "")), raw_result.get("data", {})
            ),
            "evidence_ids": raw_result.get("evidence_ids", []),
        }
        if raw_result.get("reason"):
            compact_entry["reason"] = raw_result["reason"]
        if raw_result.get("call_id"):
            compact_entry["call_id"] = raw_result["call_id"]
        if raw_result.get("arguments") is not None:
            compact_entry["arguments"] = raw_result["arguments"]
        encoded = canonical(compact_entry)
        entry_bytes = len(encoded.encode())
        if consumed_bytes + entry_bytes <= max_prompt_bytes:
            results.append(compact_entry)
            consumed_bytes += entry_bytes
            consumed_chars += len(encoded)
    truncated = len(results) != len(job["results"])
    est_tokens = estimate_tokens(consumed_chars)
    compaction = {
        "total_results": len(job["results"]),
        "included_results": len(results),
        "omitted_results": len(job["results"]) - len(results),
        "truncated": truncated,
        "request_bytes": consumed_bytes,
        "request_chars": consumed_chars,
        "estimated_input_tokens": est_tokens,
    }
    return ReasoningInput(
        job["id"],
        usage["steps"] + 1,
        level,
        tools,
        facts,
        tuple(reversed(results)),
        remaining,
        truncated,
        output,
        estimated_input_tokens=est_tokens,
        compaction=compaction,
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
        rate_limits: ProviderRateLimits | None = None,
        reasoning_providers: dict[str, Reasoning] | None = None,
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
        self.rate_limits = rate_limits or ProviderRateLimits()
        self.reasoning_providers = reasoning_providers or {}

    async def start(
        self,
        incident: str,
        actor: str,
        dry_run: bool = False,
        *,
        reasoning_mode: str | None = None,
    ) -> dict:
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
        return await self.store.enqueue(
            report, actor, self.limits, self.clock.now(), reasoning_mode=reasoning_mode
        )

    async def providers(self) -> dict:
        primary = dict(self.reasoning.readiness())
        provider_name = str(primary["provider"])
        previous = await self.store.provider_observation(provider_name, primary.get("model"))
        rate_summary = None
        if provider_name in _EXTERNAL_PROVIDERS:
            raw_rl = await self.store.rate_limit_state(provider_name)
            rate_summary = summarize_rate_state(raw_rl, self.rate_limits, self.clock.now())
            if primary["status"] == "configured":
                if rate_summary["throttled"]:
                    primary["status"] = "rate_limited"
                elif previous:
                    obs = previous.get("status")
                    primary["status"] = {
                        "available": "operational",
                        "authentication_failure": "authentication_failure",
                        "rate_limited": "rate_limited",
                        "model_unavailable": "unavailable",
                        "timeout": "unavailable",
                        "unavailable": "unavailable",
                    }.get(obs or "", "configured")
        return {
            "primary": primary,
            "last_observed": previous,
            "fallback": self.fallback.readiness() if self.fallback else None,
            "rate_limit": rate_summary,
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
        report = await self.investigations.store.get(job["investigation_id"])
        with trace_span(
            "agent.step",
            new_trace=True,
            links=(
                job.get("trace_parent"),
                report.get("trace_parent") if report else None,
            ),
            attributes={
                "prohori.session_id": job["id"],
                "prohori.incident_id": job["incident_id"],
                "prohori.investigation_id": job["investigation_id"],
            },
        ) as span:
            outcome = await self._advance(job, report)
            span.finish(outcome)

    async def _advance(self, job, report) -> AgentState:
        started = time.monotonic()
        if not report or report["status"] == "failed":
            await self.store.finish(
                job, {"reason": "investigation_unavailable"}, AgentState.DEGRADED, self.clock.now()
            )
            return AgentState.DEGRADED
        limits = AgentLimits(**job["limits"])
        now = self.clock.now()
        context = build_context(job, report, limits, now)
        serialized = canonical(asdict(context)).encode()
        request_bytes = len(serialized) + _INSTRUCTIONS_OVERHEAD_CHARS
        request_chars = len(serialized.decode("utf-8")) + _INSTRUCTIONS_OVERHEAD_CHARS
        est_input_tokens = context.estimated_input_tokens or estimate_tokens(request_chars)
        requested_mode = job.get("reasoning_mode")
        if job.get("using_fallback"):
            provider = self.fallback
        elif requested_mode and requested_mode in self.reasoning_providers:
            provider = self.reasoning_providers[requested_mode]
        else:
            provider = self.reasoning
        allow_fallback = bool(
            self.fallback
            and not job.get("using_fallback")
            and not (requested_mode and requested_mode.startswith("fault:"))
        )
        if provider is None:
            await self.store.finish(
                job, {"reason": "fallback_disabled"}, AgentState.DEGRADED, self.clock.now()
            )
            return AgentState.DEGRADED
        readiness = provider.readiness()
        provider_name = str(readiness["provider"])
        is_external = provider_name in _EXTERNAL_PROVIDERS
        if (
            context.remaining["seconds"] <= 0
            or request_bytes > limits.context_bytes
            or (is_external and est_input_tokens > limits.context_tokens)
            or (is_external and context.remaining["total_tokens"] < 1)
            or context.output_tokens < 1
        ):
            await self.store.finish(
                job,
                {
                    "reason": "wall_or_context_or_output_budget",
                    "request_bytes": request_bytes,
                    "estimated_input_tokens": est_input_tokens,
                },
                AgentState.EXHAUSTED,
                self.clock.now(),
            )
            return AgentState.EXHAUSTED
        estimated_call_tokens = est_input_tokens + context.output_tokens
        if is_external and estimated_call_tokens > max(
            0,
            limits.total_tokens
            - max(
                job["usage"].get("charged_provider_tokens", 0),
                job["usage"].get("actual_total_tokens", 0),
            ),
        ):
            await self.store.finish(
                job,
                {"reason": "provider_token_reservation_limit"},
                AgentState.EXHAUSTED,
                self.clock.now(),
            )
            return AgentState.EXHAUSTED
        if is_external:
            wait_seconds, rl_reason = await self.store.reserve_rate_limit(
                provider_name, self.rate_limits, estimated_call_tokens, now
            )
            if wait_seconds is not None:
                throttles = job["usage"].get("rate_limited_events", 0)
                if wait_seconds <= min(62.0, max(0.0, context.remaining["seconds"] - 5.0)) and (
                    throttles < 4
                ):
                    await self.store.finish(
                        job,
                        {
                            "step": context.step,
                            "provider": provider_name,
                            "model": readiness.get("model"),
                            "provider_status": "rate_limited",
                            "reason": rl_reason or "rate_limited",
                            "throttled": True,
                            "retry_after_seconds": wait_seconds,
                            "estimated_input_tokens": est_input_tokens,
                            "duration_ms": int((time.monotonic() - started) * 1000),
                        },
                        AgentState.RUNNING,
                        self.clock.now(),
                        next_run_at=self.clock.now() + timedelta(seconds=wait_seconds),
                    )
                    return AgentState.RUNNING
                fallback_flag = allow_fallback
                await self.store.finish(
                    job,
                    {
                        "step": context.step,
                        "provider": provider_name,
                        "model": readiness.get("model"),
                        "provider_status": "rate_limited",
                        "reason": rl_reason or "rate_limited",
                        "throttled": True,
                        "retry_after_seconds": wait_seconds,
                        "fallback": fallback_flag,
                        "duration_ms": int((time.monotonic() - started) * 1000),
                    },
                    AgentState.RUNNING if fallback_flag else AgentState.DEGRADED,
                    self.clock.now(),
                )
                return AgentState.RUNNING if fallback_flag else AgentState.DEGRADED
        model_cost = (
            (request_bytes, context.output_tokens, estimated_call_tokens)
            if is_external
            else (request_bytes, context.output_tokens)
        )
        reservation = await self.store.reserve(job, self.clock.now(), model_cost=model_cost)
        if reservation:
            await self.store.finish(
                job, {"reason": reservation}, AgentState.EXHAUSTED, self.clock.now()
            )
            return AgentState.EXHAUSTED
        model_start = time.monotonic()
        with trace_span(
            "gen_ai.chat",
            kind=3 if is_external else 1,
            attributes={
                "gen_ai.operation.name": "chat",
                "gen_ai.provider.name": provider_name,
                "gen_ai.request.model": readiness.get("model"),
                "prohori.session_id": job["id"],
                "prohori.incident_id": job["incident_id"],
                "prohori.step": context.step,
                "prohori.fallback": bool(job.get("using_fallback")),
                "prohori.estimated_input_tokens": est_input_tokens if is_external else None,
            },
        ) as invocation:
            try:
                async with asyncio.timeout(min(context.remaining["seconds"], limits.model_seconds)):
                    reply = await provider.decide(context)
            except TimeoutError:
                reply = ReasoningReply(provider_name, readiness.get("model"), "timeout")
            invocation.set(
                **{
                    "gen_ai.response.model": reply.model,
                    "gen_ai.usage.input_tokens": reply.input_tokens if is_external else None,
                    "gen_ai.usage.output_tokens": reply.output_tokens if is_external else None,
                }
            )
            if reply.status != "available":
                invocation.finish(reply.status, error=True, reason=reply.status)
        actual_total = (
            (reply.input_tokens + reply.output_tokens)
            if reply.input_tokens is not None and reply.output_tokens is not None
            else None
        )
        if is_external:
            await self.store.reconcile_rate_limit(
                provider_name,
                estimated_call_tokens,
                actual_total,
                reply.rate_limit,
                reply.retry_after_seconds,
                reply.status == "rate_limited",
                self.clock.now(),
            )
        event: dict[str, Any] = {
            "input_digest": fingerprint(asdict(context)),
            **({"trace_id": trace_id()} if trace_id() else {}),
            "step": context.step,
            "provider": reply.provider,
            "model": reply.model,
            "provider_status": reply.status,
            "input_tokens": reply.input_tokens,
            "output_tokens": reply.output_tokens,
            "reasoning_tokens": reply.reasoning_tokens,
            "total_tokens": actual_total,
            "provider_token_reservation": estimated_call_tokens if is_external else 0,
            "estimated_input_tokens": est_input_tokens if is_external else 0,
            "reserved_output_tokens": context.output_tokens if is_external else 0,
            "request_bytes": request_bytes,
            "request_chars": request_chars,
            "context_truncated": context.truncated,
            "compaction": context.compaction,
            "autonomy": context.autonomy.value,
            "model_ms": int((time.monotonic() - model_start) * 1000),
        }
        if reply.rate_limit:
            event["rate_limit"] = reply.rate_limit
        if reply.retry_after_seconds is not None:
            event["retry_after_seconds"] = reply.retry_after_seconds
        if reply.error_detail:
            event["error_detail"] = reply.error_detail
        outcome = AgentState.RUNNING
        next_run_at: datetime | None = None
        if is_external and actual_total is not None and actual_total > estimated_call_tokens:
            event.update(reason="provider_usage_exceeded_reservation", rejected=True)
            outcome = AgentState.EXHAUSTED
        elif reply.status == "rate_limited":
            wait = reply.retry_after_seconds if reply.retry_after_seconds else 5.0
            throttles = job["usage"].get("rate_limited_events", 0)
            event["throttled"] = True
            if wait <= min(62.0, max(0.0, context.remaining["seconds"] - 5.0)) and throttles < 4:
                event["reason"] = "rate_limited"
                next_run_at = self.clock.now() + timedelta(seconds=wait)
                outcome = AgentState.RUNNING
            else:
                event.update(
                    reason="rate_limited",
                    fallback=allow_fallback,
                )
                outcome = AgentState.RUNNING if event["fallback"] else AgentState.DEGRADED
        elif reply.status in _DEGRADED:
            event.update(reason=reply.status, fallback=allow_fallback)
            outcome = AgentState.RUNNING if event["fallback"] else AgentState.DEGRADED
        elif reply.call is None or reply.status != "available":
            event.update(reason="invalid_model_response", rejected=True)
        elif (reply.input_tokens is not None and reply.input_tokens > request_bytes) or (
            reply.output_tokens is not None and reply.output_tokens > context.output_tokens
        ):
            event.update(reason="provider_usage_exceeded_reservation", rejected=True)
            outcome = AgentState.EXHAUSTED
        else:
            if reply.call.call_id:
                event["call_id"] = reply.call.call_id
            tool_start = time.monotonic()
            outcome = await self._tool(job, report, limits, context, reply, event)
            event["tool_ms"] = int((time.monotonic() - tool_start) * 1000)
        event["duration_ms"] = int((time.monotonic() - started) * 1000)
        if event.get("fallback"):
            with trace_span(
                "agent.fallback",
                attributes={
                    "prohori.session_id": job["id"],
                    "prohori.step": context.step,
                    "prohori.provider": reply.provider,
                    "prohori.fallback": True,
                },
            ) as fallback:
                fallback.finish("scheduled", reason=event.get("reason"))
        await self.store.finish(job, event, outcome, self.clock.now(), next_run_at=next_run_at)
        logger.info(
            "agent session=%s incident=%s step=%s provider=%s outcome=%s",
            job["id"],
            job["incident_id"],
            context.step,
            reply.provider,
            outcome,
        )
        return outcome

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
        with trace_span(
            "agent.tool",
            attributes={
                "prohori.tool": event["tool"],
                "prohori.session_id": job["id"],
                "prohori.incident_id": job["incident_id"],
                "prohori.step": context.step,
                "prohori.provider": reply.provider,
                "prohori.tool_authorized": False,
                "prohori.tool_execution": "not_started",
            },
        ) as attempt:
            return await self._execute_tool(job, report, limits, context, call, event, attempt)

    async def _execute_tool(self, job, report, limits, context, call, event, attempt) -> AgentState:
        try:
            args = validate_call(call, report, context.autonomy, limits.result_limit)
            event["arguments"] = sanitize(args)
            key = fingerprint(
                (call.name, args, job["investigation_id"], report.get("completed_at"))
            )
            denied = await self.store.reserve(job, self.clock.now(), tool=(call.name, key))
            if denied:
                event.update(reason=denied, rejected=True)
                attempt.finish("rejected", reason=denied)
                return (
                    AgentState.EXHAUSTED
                    if denied in {"duplicate_call", "tool_calls", "per_tool"}
                    else AgentState.PAUSED
                )
            remaining = (datetime.fromisoformat(job["deadline"]) - self.clock.now()).total_seconds()
            attempt.set(**{"prohori.tool_authorized": True, "prohori.tool_execution": "started"})
            async with asyncio.timeout(min(limits.tool_seconds, max(0, remaining))):
                result = await self.tools.execute(
                    call.name, args, report, set(job["observed"]), limits.result_limit
                )
            attempt.set(
                **{
                    "prohori.tool_execution": "executed",
                    "prohori.evidence_count": len(result.evidence_ids),
                    "prohori.status": result.state,
                }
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
            attempt.finish("rejected", reason=str(exc))
        except TimeoutError:
            event.update(reason="tool_timeout", rejected=True)
            attempt.set(**{"prohori.tool_execution": "timed_out"})
            attempt.finish("timeout", error=True, reason="tool_timeout")
        except asyncio.CancelledError:
            attempt.set(**{"prohori.tool_execution": "cancelled"})
            raise
        except Exception:
            attempt.set(**{"prohori.tool_execution": "failed"})
            raise
        return AgentState.RUNNING
