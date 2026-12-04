import asyncio
from contextlib import ExitStack
from dataclasses import asdict, replace
from datetime import datetime, timedelta
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, String, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from prohori.adapters.persistence.agent_models import AgentBase, AgentControlRow
from prohori.adapters.persistence.models import (
    EventStoreRow,
    IdempotencyRecordRow,
    IncidentProjectionRow,
    IncidentRow,
    InvestigationRow,
)
from prohori.adapters.persistence.reliability import SqlReliabilityStore
from prohori.adapters.persistence.safety import SafetyProposalRow
from prohori.adapters.persistence.simulated_targets import SimulatedTargetRow, value_at
from prohori.application.agent.tools import ToolRefusal, fingerprint, sanitize
from prohori.application.tracing import trace_id, trace_parent, trace_span
from prohori.domain.lifecycle.incident import IncidentStatus, transition
from prohori.domain.remediation import assess_recovery, restore_fields
from prohori.domain.safety.authorization import AuthorizedRemediation


class RemediationSagaRow(AgentBase):
    __tablename__ = "remediation_sagas"
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    proposal_id: Mapped[str] = mapped_column(
        ForeignKey(SafetyProposalRow.__table__.c.id), unique=True
    )
    target_id: Mapped[str] = mapped_column(ForeignKey(SimulatedTargetRow.__table__.c.id))
    version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(40), index=True)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    data: Mapped[dict] = mapped_column(JSONB)


def public(row):
    return {
        "id": row.id,
        "proposal_id": row.proposal_id,
        "version": row.version,
        "status": row.status,
        **{
            key: item
            for key, item in row.data.items()
            if key not in {"commands", "trace_parent", "review_trace_parent", "sync_trace_parent"}
        },
    }


class SqlRemediationSaga:
    def __init__(
        self,
        database,
        safety,
        simulator,
        reliability,
        clock,
        hold_seconds,
        *,
        observation_lag=0,
        learning=None,
    ):
        self.database, self.safety, self.simulator, self.reliability, self.clock = (
            database,
            safety,
            simulator,
            reliability,
            clock,
        )
        self.hold_seconds = hold_seconds
        self.observation_lag = timedelta(seconds=observation_lag)
        self.learning = learning

    @staticmethod
    def _event(session, row, kind, now, details):
        row.version += 1
        SqlReliabilityStore._event(
            session,
            row.id,
            row.version,
            kind,
            now,
            {
                "status": row.status,
                "command_digest": row.data["authorization"]["action_digest"],
                **details,
                **({"trace_id": trace_id()} if trace_id() else {}),
            },
            row.data["authorization"]["incident_id"],
        )

    async def enqueue(
        self, proposal_id, actor, dry_run, key=None, *, accelerated_replay: bool = False
    ):
        with trace_span(
            "pipeline.remediate.plan",
            attributes={
                "prohori.stage": "remediate",
                "prohori.proposal_id": proposal_id,
            },
        ) as span:
            try:
                result = await self._enqueue(
                    proposal_id, actor, dry_run, key, accelerated_replay=accelerated_replay
                )
            except (ToolRefusal, LookupError):
                span.finish("refused")
                raise
            authorization = result["authorization"]
            span.set(
                **{
                    "prohori.saga_id": result["id"],
                    "prohori.status": result["status"],
                    "prohori.incident_id": authorization["incident_id"],
                    "prohori.policy_version": authorization["policy_version"],
                    "prohori.provenance": result["provenance"],
                }
            )
            return result

    async def _enqueue(self, proposal_id, actor, dry_run, key, *, accelerated_replay: bool = False):
        async with self.database.session() as session, session.begin():
            await session.get(AgentControlRow, "global", with_for_update=True)
            request_key = fingerprint(("remediation.execute", actor, key)) if key else None
            signature = fingerprint((proposal_id, dry_run, accelerated_replay))
            prior = await session.get(IdempotencyRecordRow, request_key) if request_key else None
            if prior and prior.request_hash != signature:
                # Backward-compatible signature check when accelerated_replay was False
                legacy_sig = fingerprint((proposal_id, dry_run))
                if accelerated_replay or prior.request_hash != legacy_sig:
                    raise ToolRefusal("idempotency_key_reused")

            existing = await session.scalar(
                select(RemediationSagaRow).where(RemediationSagaRow.proposal_id == proposal_id)
            )
            if prior and (not existing or prior.response.get("saga_id") != existing.id):
                raise ToolRefusal("remediation_receipt_state_unavailable")
            if existing:
                if request_key and not prior and not dry_run:
                    self._remember(session, request_key, signature, existing.id, self.clock.now())
                return public(existing) | ({"dry_run": True} if dry_run else {})
            action = await self.safety.command_in(session, proposal_id, self.simulator)
            proposal = await session.get(SafetyProposalRow, proposal_id)
            investigation = await session.get(
                InvestigationRow, proposal.data["proposal"]["investigation_id"]
            )
            baseline = investigation.data["context"]["evaluation"]
            if accelerated_replay and not baseline.get("replay"):
                raise ToolRefusal("accelerated_replay_requires_replay_session")
            target_id = fingerprint(action.target)
            target = await session.get(SimulatedTargetRow, target_id)
            desired = restore_fields(target.data["applied"], action)
            now = self.clock.now()
            row = RemediationSagaRow(
                id=f"saga-{uuid4().hex}",
                proposal_id=proposal_id,
                target_id=target_id,
                version=0,
                status="waiting_for_review",
                due_at=datetime.fromisoformat(action.expires_at),
                data={
                    "authorization": asdict(action),
                    "verification_scope": {
                        key: baseline[key]
                        for key in ("service", "route", "replay", "policy_version")
                    },
                    "verification_clock": (
                        "accelerated_development_replay" if accelerated_replay else "wall_clock"
                    ),
                    "fault_window_end": baseline["window"]["end"],
                    "provenance": "postgres-simulated",
                    "pull_request": {
                        "kind": "simulated_review",
                        "status": "pending",
                        "base": target.revision,
                        "diff_digest": fingerprint(desired),
                    },
                    "commands": {},
                    **(
                        {"trace_parent": trace_parent(), "trace_id": trace_id()}
                        if trace_parent()
                        else {}
                    ),
                },
            )
            if dry_run:
                return public(row) | {"dry_run": True}
            session.add(row)
            if request_key:
                self._remember(session, request_key, signature, row.id, now)
            self._event(
                session,
                row,
                "remediation_review_requested",
                now,
                {"actor": actor, "pull_request": row.data["pull_request"]},
            )
            return public(row)

    @staticmethod
    def _remember(session, key, signature, identity, now):
        session.add(
            IdempotencyRecordRow(
                key=key,
                operation="remediation.execute",
                request_hash=signature,
                response={"saga_id": identity},
                created_at=now,
            )
        )

    async def demonstrate_controller(self, identity: str, revision: str, *, recover: bool) -> None:
        """Inject independent controller behavior in an explicitly isolated simulator."""
        async with self.database.session() as session, session.begin():
            row = await session.get(RemediationSagaRow, identity, with_for_update=True)
            if (
                row is None
                or row.status != "completed"
                or row.data.get("applied_revision") != revision
            ):
                raise ValueError("Expected a completed simulator Saga at the supplied revision")
            target = await session.get(SimulatedTargetRow, row.target_id, with_for_update=True)
            data = target.data
            action = AuthorizedRemediation(**row.data["authorization"])
            if (
                data["owner_saga"]
                or data["desired_revision"] != revision
                or action.provenance != "postgres-simulated"
            ):
                raise ValueError("Target desired state has changed")
            reverted = data.get("controller_reverted_revision")
            if recover:
                if reverted != revision or target.revision != action.revision:
                    raise ValueError("No matching simulated controller reversion")
                configuration = restore_fields(data["applied"], action)
                if configuration != data["desired"]:
                    raise ValueError("Controller precondition failed")
                target.revision = revision
                kind = "remediation_simulated_controller_recovered"
            else:
                if reverted or target.revision != revision or data["applied"] != data["desired"]:
                    raise ValueError("Expected the exact currently applied configuration")
                inverse = replace(
                    action,
                    fields=[
                        field | {"before": field["after"], "after": field["before"]}
                        for field in action.fields
                    ],
                )
                configuration = restore_fields(data["applied"], inverse)
                target.revision = action.revision
                kind = "remediation_simulated_controller_reverted"
            target.data = data | {
                "applied": configuration,
                "drift": not recover,
                "controller_reverted_revision": None if recover else revision,
            }
            self._event(
                session, row, kind, self.clock.now(), {"controller_revision": target.revision}
            )

    async def list(self, limit, offset):
        async with self.database.session() as session:
            return [
                public(row)
                for row in await session.scalars(
                    select(RemediationSagaRow)
                    .order_by(RemediationSagaRow.due_at.desc(), RemediationSagaRow.id)
                    .limit(limit)
                    .offset(offset)
                )
            ]

    async def detail(self, identity):
        async with self.database.session() as session:
            row = await session.get(RemediationSagaRow, identity)
            if not row:
                raise LookupError("Saga unavailable")
            events = await session.scalars(
                select(EventStoreRow)
                .where(EventStoreRow.aggregate_id == identity)
                .order_by(EventStoreRow.aggregate_version)
                .limit(100)
            )
            return public(row) | {
                "events": [
                    {
                        "kind": event.event_type,
                        "at": event.occurred_at,
                        "version": event.aggregate_version,
                        "details": event.payload,
                    }
                    for event in events
                ]
            }

    async def review(self, identity, version, action, actor, rationale, key, dry_run):
        async with self.database.session() as session, session.begin():
            control = await session.get(AgentControlRow, "global", with_for_update=True)
            row = await session.get(RemediationSagaRow, identity, with_for_update=True)
            if row is None:
                raise LookupError("Saga unavailable")
            digest = fingerprint(key)
            signature = fingerprint((version, action, actor, rationale))
            previous = row.data["commands"].get(digest)
            if previous is not None:
                if signature != previous:
                    raise ToolRefusal("idempotency_key_reused")
                return public(row)
            if row.version != version:
                raise ToolRefusal("stale_saga_version")
            if action == "close":
                await self._close(session, row, actor, rationale, dry_run)
            elif action in {"approve", "reject"} and row.status == "waiting_for_review":
                if action == "approve":
                    await self._current(session, row)
                if not dry_run:
                    row.status = "waiting_for_ci" if action == "approve" else "cancelled"
                    row.data = row.data | {
                        "pull_request": row.data["pull_request"]
                        | {"status": action, "reviewer": actor},
                        **({"review_trace_parent": trace_parent()} if trace_parent() else {}),
                    }
            elif action == "cancel" and row.status in {
                "waiting_for_review",
                "waiting_for_ci",
                "waiting_for_sync",
                "blocked",
            }:
                if not dry_run:
                    with trace_span(
                        "remediate.compensate", expected=(ToolRefusal,)
                    ) as compensation:
                        compensated = await self._discard_desired(session, row, control)
                        compensation.finish("compensated" if compensated else "unchanged")
                    row.status = "compensated" if compensated else "cancelled"
            else:
                raise ToolRefusal("invalid_saga_transition")
            if dry_run:
                return public(row) | {"dry_run": True}
            now = self.clock.now()
            row.due_at = now
            row.data = row.data | {"commands": row.data["commands"] | {digest: signature}}
            self._event(
                session,
                row,
                f"remediation_operator_{action}",
                now,
                {"actor": actor, "rationale": sanitize(rationale)},
            )
            return public(row)

    async def _current(self, session, row):
        current = await self.safety.command_in(session, row.proposal_id, self.simulator)
        if asdict(current) != row.data["authorization"]:
            raise ToolRefusal("authorization_changed")
        return current

    async def _discard_desired(self, session, row, control):
        target = await session.get(SimulatedTargetRow, row.target_id, with_for_update=True)
        if target.data["owner_saga"] != row.id:
            return False
        if not control or control.data["stopped"] or control.data["autonomy"] not in {"L2", "L3"}:
            raise ToolRefusal("compensation_control_refused")
        if target.revision != row.data["authorization"]["revision"] or target.data[
            "desired_revision"
        ] != row.data.get("desired_revision"):
            raise ToolRefusal("compensation_revision_conflict")
        target.data = target.data | {
            "desired": target.data["applied"],
            "desired_revision": target.revision,
            "owner_saga": None,
        }
        return True

    async def work_once(self):
        now = self.clock.now()
        with ExitStack() as observer:
            async with self.database.session() as session, session.begin():
                control = await session.get(AgentControlRow, "global", with_for_update=True)
                row = await session.scalar(
                    select(RemediationSagaRow)
                    .where(
                        RemediationSagaRow.status.in_(
                            (
                                "waiting_for_review",
                                "waiting_for_ci",
                                "waiting_for_sync",
                                "verifying",
                            )
                        ),
                        RemediationSagaRow.due_at <= now,
                    )
                    .order_by(RemediationSagaRow.due_at, RemediationSagaRow.id)
                    .limit(1)
                    .with_for_update(skip_locked=True)
                )
                if not row:
                    return
                verification = row.status == "verifying"
                stage = "verify" if verification else "remediate"
                span = observer.enter_context(
                    trace_span(
                        f"pipeline.{stage}",
                        new_trace=True,
                        links=(
                            row.data.get("trace_parent"),
                            row.data.get("review_trace_parent"),
                            row.data.get("sync_trace_parent"),
                        ),
                        attributes={
                            "prohori.stage": stage,
                            "prohori.saga_id": row.id,
                            "prohori.incident_id": row.data["authorization"]["incident_id"],
                            "prohori.proposal_id": row.proposal_id,
                            "prohori.policy_version": row.data["authorization"]["policy_version"],
                            "prohori.provenance": row.data["provenance"],
                            "prohori.phase": row.status,
                        },
                    )
                )
                await self._advance(session, row, control, now)
                span.set(**{"prohori.status": row.status})
                if row.status in {"blocked", "compensated", "needs_review"}:
                    span.finish(row.status, reason=row.data.get("reason"))

    async def _advance(self, session, row, control, now):
        if row.status == "waiting_for_review":
            row.status = "blocked"
            row.data = row.data | {"reason": "authorization_expired_waiting_for_review"}
            self._event(session, row, "remediation_blocked", now, {"reason": row.data["reason"]})
            return
        if row.status == "verifying":
            await self._verify(session, row, now)
            return
        try:
            action = await self._current(session, row)
            target = await session.get(SimulatedTargetRow, row.target_id, with_for_update=True)
            expected = restore_fields(target.data["applied"], action)
            if fingerprint(expected) != row.data["pull_request"]["diff_digest"]:
                raise ToolRefusal("approved_diff_changed")
            if row.status == "waiting_for_ci":
                with trace_span("remediate.stage_desired", expected=(ToolRefusal,)):
                    if target.data["owner_saga"] is not None:
                        raise ToolRefusal("desired_state_busy")
                    revision = fingerprint((action.revision, action.action_digest, expected))
                    target.data = target.data | {
                        "desired": expected,
                        "desired_revision": revision,
                        "owner_saga": row.id,
                    }
                    row.data = row.data | {
                        "desired_revision": revision,
                        "ci": "passed",
                        "sync": "pending",
                    }
                    row.status, row.due_at = "waiting_for_sync", now + timedelta(seconds=2)
                    self._event(
                        session,
                        row,
                        "remediation_simulated_merge",
                        now,
                        {"revision": revision, "ci": "passed"},
                    )
                    return
            with trace_span("remediate.sync", expected=(ToolRefusal, LookupError)) as sync:
                if (
                    target.data["owner_saga"] != row.id
                    or target.data["desired"] != expected
                    or target.data["desired_revision"] != row.data["desired_revision"]
                ):
                    raise ToolRefusal("desired_state_changed")
                if target.data["sync_failure"]:
                    raise ToolRefusal("controller_reconciliation_failed")
                # The authorization check and applied-revision change share the target row lock.
                target.revision = target.data["desired_revision"]
                target.data = target.data | {
                    "applied": expected,
                    "owner_saga": None,
                    "changed_at": now.isoformat(),
                }
                accelerated = row.data.get("verification_clock") == "accelerated_development_replay"
                row.status, row.due_at = (
                    "verifying",
                    now + timedelta(seconds=2 if accelerated else self.hold_seconds),
                )
                row.data = row.data | {
                    "sync": "applied",
                    "applied_at": now.isoformat(),
                    "applied_revision": target.revision,
                    **({"sync_trace_parent": trace_parent()} if trace_parent() else {}),
                }
                await self._incident(
                    session,
                    row,
                    (
                        IncidentStatus.PLANNING,
                        IncidentStatus.AWAITING_APPROVAL,
                        IncidentStatus.EXECUTING,
                        IncidentStatus.VERIFYING,
                    ),
                    now,
                )
                self._event(
                    session,
                    row,
                    "remediation_simulated_sync_applied",
                    now,
                    {"revision": target.revision},
                )
                sync.set(**{"prohori.revision": target.revision})
        except (ValueError, LookupError) as exc:
            reason = (
                str(exc) if isinstance(exc, ToolRefusal) else "configuration_precondition_failed"
            )
            compensated = False
            if row.status == "waiting_for_sync" and control and not control.data["stopped"]:
                try:
                    with trace_span(
                        "remediate.compensate", expected=(ToolRefusal,)
                    ) as compensation:
                        compensated = await self._discard_desired(session, row, control)
                        compensation.finish("compensated" if compensated else "unchanged")
                except ToolRefusal as compensation_error:
                    reason = str(compensation_error)
            row.status = "compensated" if compensated else "blocked"
            row.data = row.data | {"reason": reason}
            self._event(
                session,
                row,
                "remediation_compensated" if compensated else "remediation_blocked",
                now,
                {"reason": reason},
            )

    async def _incident(self, session, row, steps, now, closure=None):
        identity = row.data["authorization"]["incident_id"]
        incident = await session.get(IncidentRow, identity, with_for_update=True)
        projection = await session.get(IncidentProjectionRow, identity)
        for step in steps:
            transition(
                IncidentStatus(incident.status),
                step,
                verification_recorded=bool(closure),
                closure_recorded=bool(closure),
            )
            incident.status = step.value
            incident.updated_at = max(incident.updated_at, now)
            incident.aggregate_version += 1
            payload = {"status": step.value, "remediation_saga_id": row.id}
            if closure:
                payload["closure"] = closure
            projection.data = projection.data | payload
            projection.updated_at, projection.projection_version = (
                incident.updated_at,
                incident.aggregate_version,
            )
            SqlReliabilityStore._event(
                session,
                identity,
                incident.aggregate_version,
                "incident_remediation_transition",
                now,
                payload,
                row.id,
            )

    @staticmethod
    def _cause_applied(target, row):
        return (
            target.revision == row.data["applied_revision"]
            and not target.data["drift"]
            and target.data["desired_revision"] == target.revision
            and all(
                type(value_at(target.data["applied"], tuple(field["path"])))
                is type(field["before"])
                and value_at(target.data["applied"], tuple(field["path"])) == field["before"]
                for field in row.data["authorization"]["fields"]
            )
        )

    async def record_replay_recovery(
        self, identity: str, replay_start: datetime, replay_end: datetime
    ) -> None:
        async with self.database.session() as session, session.begin():
            row = await session.get(RemediationSagaRow, identity, with_for_update=True)
            if row is None or row.status != "verifying":
                return
            now = self.clock.now()
            row.data = row.data | {
                "replay_recovery_start": replay_start.isoformat(),
                "replay_recovery_end": replay_end.isoformat(),
            }
            row.due_at = now

    async def _verify(self, session, row, now):
        target = await session.get(SimulatedTargetRow, row.target_id, with_for_update=True)
        applied = datetime.fromisoformat(row.data["applied_at"])
        accelerated = row.data.get("verification_clock") == "accelerated_development_replay"
        # A whole closed window must begin after the persisted applied revision.
        minutes = (self.hold_seconds + 59) // 60
        with trace_span(
            "verify.hold", attributes={"prohori.hold_seconds": self.hold_seconds}
        ) as hold:
            if accelerated:
                raw_start = row.data.get("replay_recovery_start")
                raw_end = row.data.get("replay_recovery_end")
                if not raw_start or not raw_end:
                    hold.finish("waiting")
                    row.due_at = now + timedelta(seconds=2)
                    return
                replay_start = datetime.fromisoformat(raw_start)
                replay_end = datetime.fromisoformat(raw_end)
                if (replay_end - replay_start).total_seconds() < self.hold_seconds:
                    hold.finish("waiting")
                    row.due_at = now + timedelta(seconds=2)
                    return
                end = replay_end
            else:
                end = now - self.observation_lag
                if self.observation_lag:
                    end = end.replace(second=0, microsecond=0)
                if end < applied + timedelta(minutes=minutes):
                    hold.finish("waiting")
                    row.due_at = now + timedelta(seconds=15)
                    return
            with trace_span("verify.cause_removal") as cause:
                cause_removed = self._cause_applied(target, row)
                cause.set(**{"prohori.cause_removed": cause_removed})
                cause.finish("removed" if cause_removed else "present")
            scope = row.data["verification_scope"]
            with trace_span("verify.symptom_resolution") as symptom:
                try:
                    async with asyncio.timeout(4):
                        evaluation = await self.reliability.evaluate_configured(
                            scope["service"],
                            route=scope["route"],
                            replay=scope["replay"],
                            end=end,
                            minutes=minutes,
                            dry_run=True,
                        )
                except (LookupError, ValueError, TimeoutError) as exc:
                    symptom.set(**{"prohori.reason": type(exc).__name__})
                    evaluation = {}
                if evaluation.get("policy_version") != scope["policy_version"]:
                    evaluation = {}
                decision = assess_recovery(cause_removed, evaluation, self.hold_seconds)
                symptom.set(
                    **{
                        "prohori.symptoms_resolved": decision.symptoms_resolved,
                        "prohori.evidence_count": len(decision.evidence_ids),
                        "prohori.evaluation_id": evaluation.get("id"),
                    }
                )
                symptom.finish(decision.status)
            hold.set(
                **{"prohori.coverage_seconds": evaluation.get("window", {}).get("coverage_seconds")}
            )
            hold.finish(decision.status)
        row.data = row.data | {
            "verification": asdict(decision)
            | {
                "at": now.isoformat(),
                "window": evaluation.get("window"),
                "hold_seconds": self.hold_seconds,
                "policy_version": evaluation.get("policy_version"),
                "budget": evaluation.get("budget"),
                "clock_mode": ("accelerated_development_replay" if accelerated else "wall_clock"),
                **(
                    {
                        "replay_window_start": row.data.get("replay_recovery_start"),
                        "replay_window_end": row.data.get("replay_recovery_end"),
                    }
                    if accelerated
                    else {}
                ),
            }
        }
        if decision.status == "verified_recovery":
            row.status = "verified"
        elif (
            decision.status == "cause_not_removed"
            or (accelerated and decision.status == "cause_removed_symptoms_persist")
            or now >= applied + timedelta(minutes=minutes + 10)
        ):
            row.status = "needs_review"
            await self._incident(session, row, (IncidentStatus.ESCALATED,), now)
        else:
            row.due_at = now + timedelta(seconds=60)
        self._event(session, row, "remediation_recovery_evaluated", now, row.data["verification"])
        if (
            row.status in {"verified", "needs_review"}
            and self.learning is not None
            and hasattr(self.learning, "process_recovery_outcome")
        ):
            try:
                async with session.begin_nested():
                    await self.learning.process_recovery_outcome(
                        session, saga_row=row, decision=decision, now=now
                    )
            except Exception:
                pass

    async def _close(self, session, row, actor, rationale, dry_run):
        with trace_span(
            "verify.closure_eligibility",
            attributes={"prohori.saga_id": row.id},
            links=(row.data.get("sync_trace_parent"),),
        ) as closure_span:
            try:
                await self._close_verified(session, row, actor, rationale, dry_run)
            except ToolRefusal:
                closure_span.finish("refused")
                raise
            closure_span.finish("eligible")

    async def _close_verified(self, session, row, actor, rationale, dry_run):
        target = await session.get(SimulatedTargetRow, row.target_id, with_for_update=True)
        if row.status != "verified" or not self._cause_applied(target, row):
            raise ToolRefusal("verified_recovery_required")
        now = self.clock.now()
        verification = row.data["verification"]
        if now - datetime.fromisoformat(verification["at"]) > timedelta(minutes=2):
            raise ToolRefusal("verification_expired")
        if not dry_run:
            closure = {
                "actor": actor,
                "rationale": sanitize(rationale),
                "verification": verification,
            }
            await self._incident(session, row, (IncidentStatus.RESOLVED,), now, closure)
            row.status = "completed"
            row.data = row.data | {"closure": closure}
