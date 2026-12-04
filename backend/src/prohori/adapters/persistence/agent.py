from dataclasses import asdict
from datetime import datetime, timedelta
from uuid import uuid4

from sqlalchemy import Integer, cast, func, or_, select
from sqlalchemy.dialects.postgresql import insert

from prohori.adapters.persistence.agent_models import AgentControlRow, AgentSessionRow
from prohori.adapters.persistence.database import Database
from prohori.adapters.persistence.models import (
    EventStoreRow,
    IncidentProjectionRow,
    IncidentRow,
    InvestigationRow,
)
from prohori.adapters.persistence.reliability import SqlReliabilityStore
from prohori.adapters.reasoning.rate_limit import (
    ProviderRateLimits,
    check_and_reserve,
    empty_rate_state,
    reconcile_usage,
)
from prohori.application.agent.tools import ToolRefusal, fingerprint, sanitize
from prohori.application.tracing import trace_parent
from prohori.domain.agent import AgentLimits, AgentState, OperatorDecision, effective_level
from prohori.domain.exceptions import InvalidTransition
from prohori.domain.lifecycle.incident import IncidentStatus
from prohori.domain.value_objects import AutonomyLevel

_CONTROL = "global"
_CONTROL_AGGREGATE = "agent-control"
_ACTIVE = (AgentState.QUEUED, AgentState.RUNNING)


def public(row: AgentSessionRow) -> dict:
    return {
        "id": row.id,
        "incident_id": row.incident_id,
        "investigation_id": row.investigation_id,
        "state": row.state,
        "version": row.version,
        "created_at": row.created_at.isoformat(),
        "deadline": row.deadline.isoformat() if row.deadline else None,
        **{
            name: row.data.get(name)
            for name in (
                "limits",
                "usage",
                "checkpoint",
                "reason",
                "autonomy",
                "using_fallback",
                "provider",
                "model",
                "next_run_at",
                "reasoning_mode",
            )
        },
    }


def control_view(row: AgentControlRow) -> dict:
    return {
        "version": row.version,
        **{key: value for key, value in row.data.items() if key != "command"},
        "effective_autonomy": "L0" if row.data["stopped"] else row.data["autonomy"],
    }


class SqlAgentStore:
    def __init__(self, database: Database) -> None:
        self.database = database

    async def controls(self, default: AutonomyLevel) -> dict:
        async with self.database.session() as session, session.begin():
            row = await session.get(AgentControlRow, _CONTROL)
            if row is None:
                await session.execute(
                    insert(AgentControlRow)
                    .values(
                        id=_CONTROL,
                        version=0,
                        data={
                            "autonomy": default.value,
                            "stopped": False,
                            "actor": None,
                            "changed_at": None,
                        },
                    )
                    .on_conflict_do_nothing()
                )
                row = await session.get(AgentControlRow, _CONTROL)
            return control_view(row)

    async def change_controls(self, version, level, stop, actor, key, dry_run, now) -> dict:
        async with self.database.session() as session, session.begin():
            row = await session.get(AgentControlRow, _CONTROL, with_for_update=True)
            command = fingerprint((version, level, stop, actor))
            prior = row.data.get("command", {})
            key_digest = fingerprint(key)
            if prior.get("key") == key_digest:
                if prior["fingerprint"] != command:
                    raise InvalidTransition("Idempotency key already used")
                return control_view(row)
            if row.version != version:
                raise InvalidTransition("Stale control version")
            change = {
                "autonomy": level.value if level else row.data["autonomy"],
                "stopped": stop if stop is not None else row.data["stopped"],
                "actor": actor,
                "changed_at": now.isoformat(),
            }
            if dry_run:
                return control_view(row) | {"dry_run": True, "would_apply": change}
            row.version += 1
            row.data = change | {"command": {"key": key_digest, "fingerprint": command}}
            SqlReliabilityStore._event(
                session,
                _CONTROL_AGGREGATE,
                row.version,
                "agent_controls_changed",
                now,
                change,
                _CONTROL_AGGREGATE,
            )
            return control_view(row)

    async def enqueue(
        self, report, actor, limits, now, *, reasoning_mode: str | None = None
    ) -> dict:
        async with self.database.session() as session, session.begin():
            control = await session.get(AgentControlRow, _CONTROL, with_for_update=True)
            if control.data["stopped"]:
                raise ToolRefusal("kill_switch_active")
            row = await session.scalar(
                select(AgentSessionRow).where(AgentSessionRow.incident_id == report["incident_id"])
            )
            if row:
                return public(row)
            row = AgentSessionRow(
                id=f"agent-{uuid4().hex}",
                incident_id=report["incident_id"],
                investigation_id=report["id"],
                state=AgentState.QUEUED,
                version=0,
                created_at=now,
                data={
                    "limits": asdict(limits),
                    "autonomy": control.data["autonomy"],
                    "usage": {
                        "steps": 0,
                        "model_calls": 0,
                        "tool_calls": 0,
                        "input_units": 0,
                        "output_total": 0,
                        "errors": 0,
                        "estimated_input_tokens": 0,
                        "reserved_output_tokens": 0,
                        "actual_input_tokens": 0,
                        "actual_output_tokens": 0,
                        "actual_reasoning_tokens": 0,
                        "actual_total_tokens": 0,
                        "rate_limited_events": 0,
                    },
                    "results": [],
                    "observed": [],
                    "invocations": {},
                    "fingerprints": {},
                    "using_fallback": False,
                    "provider": None,
                    "model": None,
                    "next_run_at": None,
                    "reasoning_mode": reasoning_mode,
                    **({"trace_parent": trace_parent()} if trace_parent() else {}),
                },
            )
            session.add(row)
            self._event(
                session,
                row,
                "agent_queued",
                now,
                {"actor": actor, "investigation_id": report["id"]},
            )
            return public(row)

    @staticmethod
    def _event(session, row, kind, now, payload):
        row.version += 1
        SqlReliabilityStore._event(
            session, row.id, row.version, kind, now, payload, row.incident_id
        )

    async def get(self, identity):
        async with self.database.session() as session:
            row = await session.get(AgentSessionRow, identity)
            return public(row) if row else None

    async def list_sessions(self, limit, offset):
        async with self.database.session() as session:
            rows = await session.scalars(
                select(AgentSessionRow)
                .order_by(AgentSessionRow.created_at.desc(), AgentSessionRow.id)
                .offset(offset)
                .limit(limit)
            )
            return [public(row) for row in rows]

    async def trajectory(self, identity, limit, offset):
        async with self.database.session() as session:
            rows = await session.scalars(
                select(EventStoreRow)
                .where(EventStoreRow.aggregate_id == identity)
                .order_by(EventStoreRow.aggregate_version)
                .offset(offset)
                .limit(limit)
            )
            return [
                {
                    "kind": row.event_type,
                    "at": row.occurred_at.isoformat(),
                    "version": row.aggregate_version,
                    **row.payload,
                }
                for row in rows
            ]

    async def provider_observation(self, provider, model):
        async with self.database.session() as session:
            statement = select(EventStoreRow).where(
                EventStoreRow.event_type == "agent_step",
                EventStoreRow.payload["provider"].astext == provider,
            )
            if model:
                statement = statement.where(EventStoreRow.payload["model"].astext == model)
            row = await session.scalar(statement.order_by(EventStoreRow.sequence.desc()).limit(1))
            return (
                {
                    "status": row.payload.get("provider_status"),
                    "at": row.occurred_at.isoformat(),
                    "model": row.payload.get("model"),
                    "input_tokens": row.payload.get("input_tokens"),
                    "output_tokens": row.payload.get("output_tokens"),
                    "reasoning_tokens": row.payload.get("reasoning_tokens"),
                }
                if row
                else None
            )

    @staticmethod
    def _rate_key(provider: str) -> str:
        return f"rl:{provider[:16]}"

    async def rate_limit_state(self, provider: str) -> dict | None:
        async with self.database.session() as session:
            row = await session.get(AgentControlRow, self._rate_key(provider))
            return dict(row.data) if row else None

    async def reserve_rate_limit(
        self,
        provider: str,
        limits: ProviderRateLimits,
        estimated_tokens: int,
        now: datetime,
    ) -> tuple[float | None, str | None]:
        key = self._rate_key(provider)
        async with self.database.session() as session, session.begin():
            row = await session.get(AgentControlRow, key, with_for_update=True)
            if row is None:
                await session.execute(
                    insert(AgentControlRow)
                    .values(id=key, version=0, data=empty_rate_state(now))
                    .on_conflict_do_nothing()
                )
                row = await session.get(AgentControlRow, key, with_for_update=True)
            updated, wait_seconds, reason = check_and_reserve(
                row.data, limits, estimated_tokens, now
            )
            row.version += 1
            row.data = updated
            return wait_seconds, reason

    async def reconcile_rate_limit(
        self,
        provider: str,
        estimated_tokens: int,
        actual_tokens: int | None,
        rate_limit_headers: dict | None,
        retry_after_seconds: float | None,
        was_rate_limited: bool,
        now: datetime,
    ) -> None:
        key = self._rate_key(provider)
        async with self.database.session() as session, session.begin():
            row = await session.get(AgentControlRow, key, with_for_update=True)
            if row is None:
                await session.execute(
                    insert(AgentControlRow)
                    .values(id=key, version=0, data=empty_rate_state(now))
                    .on_conflict_do_nothing()
                )
                row = await session.get(AgentControlRow, key, with_for_update=True)
            row.version += 1
            row.data = reconcile_usage(
                row.data,
                estimated_tokens,
                actual_tokens,
                rate_limit_headers,
                retry_after_seconds,
                was_rate_limited,
                now,
            )

    async def metrics(self) -> dict[str, int]:
        async with self.database.session() as session:
            states = dict(
                (
                    await session.execute(
                        select(AgentSessionRow.state, func.count()).group_by(AgentSessionRow.state)
                    )
                ).all()
            )
            payload = EventStoreRow.payload
            counts = (
                await session.execute(
                    select(
                        func.count().filter(EventStoreRow.event_type == "agent_model_reserved"),
                        func.count().filter(EventStoreRow.event_type == "agent_tool_reserved"),
                        func.count().filter(
                            (EventStoreRow.event_type == "agent_step")
                            & (payload["provider_status"].astext != "available")
                        ),
                        func.count().filter(payload["rejected"].as_boolean().is_(True)),
                        func.count().filter(payload["reason"].astext == "duplicate_call"),
                        func.count().filter(payload["fallback"].as_boolean().is_(True)),
                        func.count().filter(payload["outcome"].astext == "budget_exhausted"),
                        func.count().filter(
                            payload["checkpoint_id"].astext.is_not(None)
                            & (EventStoreRow.event_type == "agent_step")
                        ),
                        func.count().filter(EventStoreRow.event_type == "agent_checkpoint_expired"),
                        func.count().filter(
                            (EventStoreRow.event_type == "agent_step")
                            & (
                                (payload["provider_status"].astext == "rate_limited")
                                | payload["throttled"].as_boolean().is_(True)
                            )
                        ),
                        func.count().filter(
                            (EventStoreRow.event_type == "agent_step")
                            & payload["context_truncated"].as_boolean().is_(True)
                        ),
                        *[
                            func.coalesce(
                                func.sum(cast(payload[key].astext, Integer)).filter(
                                    EventStoreRow.event_type == "agent_step"
                                ),
                                0,
                            )
                            for key in (
                                "input_tokens",
                                "output_tokens",
                                "reasoning_tokens",
                                "total_tokens",
                                "estimated_input_tokens",
                                "duration_ms",
                                "model_ms",
                                "tool_ms",
                            )
                        ],
                    ).where(
                        EventStoreRow.event_type.in_(
                            (
                                "agent_model_reserved",
                                "agent_tool_reserved",
                                "agent_step",
                                "agent_checkpoint_expired",
                            )
                        )
                    )
                )
            ).one()
        metrics = {
            f"sessions_{state.value}": int(states.get(state.value, 0)) for state in AgentState
        }
        keys = (
            "model_calls_total",
            "tool_calls_total",
            "model_failures_total",
            "rejected_calls_total",
            "duplicate_calls_total",
            "fallbacks_total",
            "budget_exhaustions_total",
            "checkpoints_total",
            "checkpoint_timeouts_total",
            "rate_limited_total",
            "context_compactions_total",
            "reported_input_tokens_total",
            "reported_output_tokens_total",
            "reported_reasoning_tokens_total",
            "reported_total_tokens_total",
            "estimated_input_tokens_total",
            "execution_milliseconds_total",
            "model_milliseconds_total",
            "tool_milliseconds_total",
        )
        return metrics | dict(zip(keys, map(int, counts), strict=True))

    async def next_incident(self, severity):
        async with self.database.session() as session:
            return await session.scalar(
                select(IncidentRow.id)
                .join(IncidentProjectionRow)
                .outerjoin(AgentSessionRow)
                .where(
                    AgentSessionRow.id.is_(None),
                    IncidentRow.severity.in_(severity),
                    IncidentRow.status.in_(
                        (IncidentStatus.DETECTED.value, IncidentStatus.ATTRIBUTING.value)
                    ),
                    IncidentProjectionRow.data["notify_operator"].as_boolean().is_(True),
                )
                .order_by(IncidentRow.created_at, IncidentRow.id)
                .limit(1)
            )

    async def claim(self, now, limits):
        async with self.database.session() as session, session.begin():
            control = await session.get(AgentControlRow, _CONTROL, with_for_update=True)
            expired = await session.scalar(
                select(AgentSessionRow)
                .where(
                    AgentSessionRow.state == AgentState.WAITING_FOR_REVIEW,
                    AgentSessionRow.data["checkpoint"]["expires_at"].astext <= now.isoformat(),
                )
                .limit(1)
                .with_for_update(skip_locked=True)
            )
            if expired:
                expired.state = AgentState.ESCALATED
                expired.data = expired.data | {
                    "checkpoint": expired.data["checkpoint"] | {"status": "expired"},
                    "reason": "review_timeout",
                }
                self._event(
                    session, expired, "agent_checkpoint_expired", now, {"reason": "review_timeout"}
                )
            if control.data["stopped"]:
                return None
            count = await session.scalar(
                select(func.count(AgentSessionRow.id)).where(AgentSessionRow.lease_until > now)
            )
            if count >= limits.concurrent:
                return None
            row = await session.scalar(
                select(AgentSessionRow)
                .join(InvestigationRow)
                .where(
                    AgentSessionRow.state.in_(_ACTIVE),
                    InvestigationRow.status.not_in(("running", "queued")),
                    or_(AgentSessionRow.lease_until.is_(None), AgentSessionRow.lease_until <= now),
                    or_(
                        AgentSessionRow.data["next_run_at"].astext.is_(None),
                        AgentSessionRow.data["next_run_at"].astext <= now.isoformat(),
                    ),
                )
                .order_by(AgentSessionRow.created_at, AgentSessionRow.id)
                .limit(1)
                .with_for_update(of=AgentSessionRow, skip_locked=True)
            )
            if row is None:
                return None
            policy = AgentLimits(**row.data["limits"])
            row.deadline = row.deadline or now + timedelta(seconds=policy.seconds)
            if row.lease:
                self._event(
                    session,
                    row,
                    "agent_lease_recovered",
                    now,
                    {"reserved_calls": row.data["usage"]["model_calls"]},
                )
            row.state, row.lease = AgentState.RUNNING, uuid4().hex
            row.lease_until = now + timedelta(
                seconds=policy.model_seconds + policy.tool_seconds + 12
            )
            level = effective_level(
                AutonomyLevel(row.data["autonomy"]), AutonomyLevel(control.data["autonomy"]), False
            )
            return public(row) | {
                "lease": row.lease,
                "epoch": control.version,
                "effective_autonomy": level.value,
                "results": row.data["results"],
                "observed": row.data["observed"],
                "trace_parent": row.data.get("trace_parent"),
            }

    async def reserve(self, job, now, *, model_cost=None, tool=None):
        async with self.database.session() as session, session.begin():
            control = await session.get(AgentControlRow, _CONTROL, with_for_update=True)
            row = await session.get(AgentSessionRow, job["id"], with_for_update=True)
            if row.lease != job["lease"] or row.state != AgentState.RUNNING:
                return "stale_worker_lease"
            if control.data["stopped"] or control.version != job["epoch"]:
                return "controls_changed"
            if row.deadline <= now or row.lease_until <= now:
                return "wall_time_budget"
            policy = AgentLimits(**row.data["limits"])
            usage = dict(row.data["usage"])
            kind, payload = "agent_model_reserved", {}
            if model_cost:
                if len(model_cost) == 3:
                    charged = max(
                        usage.get("charged_provider_tokens", 0), usage.get("actual_total_tokens", 0)
                    )
                    if charged + model_cost[2] > policy.total_tokens:
                        return "provider_token_reservation_limit"
                    usage["charged_provider_tokens"] = charged + model_cost[2]
                charges = {
                    "steps": 1,
                    "model_calls": 1,
                    "input_units": model_cost[0],
                    "output_total": model_cost[1],
                }
                for limit, charge in charges.items():
                    if usage[limit] + charge > getattr(policy, limit):
                        return limit
                    usage[limit] += charge
                payload = {
                    "step": usage["steps"],
                    "input_units": model_cost[0],
                    "output_reserved": model_cost[1],
                    "provider_token_reservation": model_cost[2] if len(model_cost) == 3 else 0,
                }
            if tool:
                name, identity = tool
                calls, copies = dict(row.data["invocations"]), dict(row.data["fingerprints"])
                if usage["tool_calls"] >= policy.tool_calls:
                    return "tool_calls"
                if calls.get(name, 0) >= policy.per_tool:
                    return "per_tool"
                if copies.get(identity, 0) >= policy.duplicates:
                    return "duplicate_call"
                calls[name], copies[identity] = calls.get(name, 0) + 1, copies.get(identity, 0) + 1
                usage["tool_calls"] += 1
                row.data = row.data | {"invocations": calls, "fingerprints": copies}
                kind, payload = "agent_tool_reserved", {"tool": name, "fingerprint": identity}
            row.data = row.data | {"usage": usage}
            self._event(session, row, kind, now, payload)
            return None

    async def finish(self, job, event, outcome, now, *, next_run_at=None):
        async with self.database.session() as session, session.begin():
            control = await session.get(AgentControlRow, _CONTROL, with_for_update=True)
            row = await session.get(AgentSessionRow, job["id"], with_for_update=True)
            if row.lease != job["lease"] or row.state != AgentState.RUNNING:
                return
            policy = AgentLimits(**row.data["limits"])
            if control.data["stopped"] or control.version != job["epoch"]:
                outcome = AgentState.PAUSED
                next_run_at = None
                event = {
                    key: event[key]
                    for key in (
                        "step",
                        "provider",
                        "model",
                        "provider_status",
                        "duration_ms",
                        "input_tokens",
                        "output_tokens",
                        "reasoning_tokens",
                        "total_tokens",
                        "provider_token_reservation",
                        "estimated_input_tokens",
                        "reserved_output_tokens",
                    )
                    if key in event
                }
                event.update(
                    reason="controls_changed",
                    autonomy="L0" if control.data["stopped"] else control.data["autonomy"],
                )
            elif now >= row.deadline or now >= row.lease_until:
                outcome = AgentState.EXHAUSTED
                next_run_at = None
                event.pop("result", None)
                event.pop("evidence_ids", None)
                event.update(reason="wall_time_budget", rejected=True)
            usage = dict(row.data["usage"])
            for field in (
                "estimated_input_tokens",
                "reserved_output_tokens",
                "actual_input_tokens",
                "actual_output_tokens",
                "actual_reasoning_tokens",
                "actual_total_tokens",
                "rate_limited_events",
            ):
                usage.setdefault(field, 0)
            if isinstance(event.get("estimated_input_tokens"), int):
                usage["estimated_input_tokens"] += event["estimated_input_tokens"]
            if isinstance(event.get("reserved_output_tokens"), int):
                usage["reserved_output_tokens"] += event["reserved_output_tokens"]
            if isinstance(event.get("input_tokens"), int):
                usage["actual_input_tokens"] += event["input_tokens"]
            if isinstance(event.get("output_tokens"), int):
                usage["actual_output_tokens"] += event["output_tokens"]
            if isinstance(event.get("reasoning_tokens"), int):
                usage["actual_reasoning_tokens"] += event["reasoning_tokens"]
            if isinstance(event.get("total_tokens"), int):
                usage["actual_total_tokens"] += event["total_tokens"]
                if reserved := event.get("provider_token_reservation"):
                    usage["charged_provider_tokens"] = max(
                        usage["actual_total_tokens"],
                        usage.get("charged_provider_tokens", reserved)
                        - reserved
                        + event["total_tokens"],
                    )
            if event.get("throttled"):
                usage["rate_limited_events"] += 1
            if event.get("rejected"):
                usage["errors"] += 1
                if usage["errors"] >= policy.errors and outcome == AgentState.RUNNING:
                    outcome = AgentState.EXHAUSTED
                    event["exhausted_limit"] = "errors"
            row.state, row.lease, row.lease_until = outcome, None, None
            row.data = row.data | {
                "usage": usage,
                "reason": event.get("reason"),
                "using_fallback": row.data["using_fallback"] or event.get("fallback", False),
                "provider": event.get("provider") or row.data.get("provider"),
                "model": event.get("model") if "model" in event else row.data.get("model"),
                "next_run_at": next_run_at.isoformat() if next_run_at else None,
            }
            if "tool" in event:
                result = {
                    "tool": event["tool"],
                    "ok": bool(event.get("authorized") and not event.get("rejected")),
                    "data": event.get("result", {}),
                    "evidence_ids": list(event.get("evidence_ids", ())),
                    "reason": event.get("reason"),
                    "call_id": event.get("call_id"),
                    "arguments": event.get("arguments"),
                }
                row.data = row.data | {
                    "results": [*row.data["results"], result][-policy.steps :],
                    "observed": sorted(set(row.data["observed"]) | set(result["evidence_ids"])),
                }
            if outcome == AgentState.WAITING_FOR_REVIEW:
                row.data = row.data | {
                    "checkpoint": {
                        "id": f"check-{uuid4().hex}",
                        "status": "pending",
                        "role": "operator",
                        "proposal": event["result"],
                        "created_at": now.isoformat(),
                        "expires_at": (now + timedelta(seconds=policy.review_seconds)).isoformat(),
                    }
                }
                event["checkpoint_id"] = row.data["checkpoint"]["id"]
            self._event(
                session, row, "agent_step", now, event | {"outcome": outcome, "usage": usage}
            )

    async def review(self, identity, decision, replacement, now):
        async with self.database.session() as session, session.begin():
            control = await session.get(AgentControlRow, _CONTROL, with_for_update=True)
            row = await session.scalar(
                select(AgentSessionRow)
                .where(AgentSessionRow.data["checkpoint"]["id"].astext == identity)
                .with_for_update()
            )
            if row is None:
                raise LookupError("Checkpoint unavailable")
            prior = row.data["checkpoint"].get("response")
            signature = fingerprint(
                (
                    decision.version,
                    decision.action,
                    decision.actor,
                    decision.rationale,
                    decision.candidate_id,
                )
            )
            key_digest = fingerprint(decision.key)
            if prior and prior["key"] == key_digest:
                if prior["fingerprint"] != signature:
                    raise InvalidTransition("Idempotency key already used")
                return public(row)
            if row.version != decision.version or row.state != AgentState.WAITING_FOR_REVIEW:
                raise InvalidTransition("Checkpoint closed or version is stale")
            checkpoint = row.data["checkpoint"]
            if now >= datetime.fromisoformat(checkpoint["expires_at"]):
                raise InvalidTransition("Checkpoint expired")
            if decision.action in {"approve", "correct"} and (
                control.data["stopped"]
                or (
                    checkpoint["proposal"]["kind"] != "evidence_review"
                    and control.data["autonomy"] == "L0"
                )
            ):
                raise InvalidTransition("Current autonomy forbids proposal approval")
            if decision.dry_run:
                return public(row) | {"dry_run": True}
            expected = {
                "approve": AgentState.COMPLETED,
                "reject": AgentState.ABSTAINED,
                "correct": AgentState.COMPLETED,
                "request_evidence": AgentState.PAUSED,
            }
            row.state = expected[decision.action]
            response = {
                "key": key_digest,
                "fingerprint": signature,
                "actor": decision.actor,
                "role": "operator",
                "decision": decision.action,
                "rationale": sanitize(decision.rationale),
                "at": now.isoformat(),
                "correction": replacement,
            }
            row.data = row.data | {
                "checkpoint": checkpoint | {"status": decision.action, "response": response}
            }
            self._event(
                session,
                row,
                "agent_checkpoint_reviewed",
                now,
                {"response": response, "checkpoint_id": identity},
            )
            return public(row)

    async def cancel(self, identity: str, decision: OperatorDecision, now: datetime) -> dict:
        async with self.database.session() as session, session.begin():
            row = await session.get(AgentSessionRow, identity, with_for_update=True)
            if row is None:
                raise LookupError("Agent session unavailable")
            key_digest = fingerprint(decision.key)
            if row.state == AgentState.CANCELLED and row.data.get("cancel_key") == key_digest:
                return public(row)
            if row.version != decision.version or row.state not in (
                *_ACTIVE,
                AgentState.PAUSED,
                AgentState.WAITING_FOR_REVIEW,
            ):
                raise InvalidTransition("Session closed or version is stale")
            if decision.dry_run:
                return public(row) | {"dry_run": True}
            row.state, row.lease, row.lease_until = AgentState.CANCELLED, None, None
            row.data = row.data | {"cancel_key": key_digest}
            if row.data.get("checkpoint") and row.data["checkpoint"]["status"] == "pending":
                row.data = row.data | {
                    "checkpoint": row.data["checkpoint"] | {"status": "cancelled"}
                }
            self._event(
                session,
                row,
                "agent_cancelled",
                now,
                {"actor": decision.actor, "rationale": sanitize(decision.rationale)},
            )
            return public(row)
