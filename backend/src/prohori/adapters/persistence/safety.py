import asyncio
import json
from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4

from sqlalchemy import ForeignKey, Integer, String, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from prohori.adapters.persistence.agent_models import AgentBase, AgentControlRow, AgentSessionRow
from prohori.adapters.persistence.models import EventStoreRow, IncidentRow, InvestigationRow
from prohori.adapters.persistence.reliability import SqlReliabilityStore
from prohori.application.agent.tools import ToolRefusal, fingerprint, sanitize
from prohori.application.safety_authority import POLICY, adjudicate, proposal_digest, resolve
from prohori.application.tracing import Span, trace_id, trace_parent, trace_span
from prohori.domain.exceptions import ValidationError
from prohori.domain.safety.authorization import AuthorizedRemediation
from prohori.domain.value_objects import ensure_aware


class SafetyProposalRow(AgentBase):
    __tablename__ = "safety_proposals"
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    incident_id: Mapped[str] = mapped_column(ForeignKey(IncidentRow.__table__.c.id))
    request_key: Mapped[str] = mapped_column(String(64), unique=True)
    target_key: Mapped[str] = mapped_column(String(64), index=True)
    version: Mapped[int] = mapped_column(Integer)
    data: Mapped[dict] = mapped_column(JSONB)


class LocalTargetState:
    def __init__(self, path: Path | None):
        self.path = path

    async def read(self, target: dict) -> dict | None:
        if self.path is None:
            return None

        def load():
            with self.path.open("rb") as source:
                raw = source.read(65537)
            if len(raw) > 65536:
                return None
            matches = [entry for entry in json.loads(raw) if entry["target"] == target]
            if len(matches) != 1:
                return None
            state = matches[0]
            state["provenance"] = "local-simulated"
            for key in ("observed_at", "changed_at"):
                state[key] = ensure_aware(datetime.fromisoformat(state[key]))
            return state

        try:
            async with asyncio.timeout(2):
                return await asyncio.to_thread(load)
        except (
            OSError,
            ValueError,
            KeyError,
            TypeError,
            TimeoutError,
            RecursionError,
            ValidationError,
        ):
            return None


def view(row):
    return {
        "id": row.id,
        "version": row.version,
        **{key: value for key, value in row.data.items() if key not in {"keys", "trace_parent"}},
    }


class SqlSafetyAuthority:
    def __init__(
        self, database, source, clock, *, recency_minutes: int, age_seconds: int, ttl_seconds: int
    ):
        self.database, self.source, self.clock = database, source, clock
        self.recency = timedelta(minutes=recency_minutes)
        self.age = timedelta(seconds=age_seconds)
        self.ttl = timedelta(seconds=ttl_seconds)

    @staticmethod
    async def _context(session, incident_id):
        report = await session.scalar(
            select(InvestigationRow)
            .where(InvestigationRow.incident_id == incident_id)
            .with_for_update()
        )
        incident = await session.get(IncidentRow, incident_id, with_for_update=True)
        return incident, report

    @staticmethod
    def _claim(incident, report):
        if not incident or not report:
            raise LookupError("Incident investigation unavailable")
        return resolve(
            report.data | {"id": report.id, "incident_id": incident.id, "status": report.status},
            {"id": incident.id, "status": incident.status},
        )

    async def start(self, incident_id, actor, key, dry_run, agent_session=None):
        with trace_span(
            "pipeline.decide",
            attributes={
                "prohori.stage": "decide",
                "prohori.incident_id": incident_id,
            },
        ) as span:
            try:
                result = await self._start(incident_id, actor, key, dry_run, agent_session)
            except (ToolRefusal, LookupError):
                span.finish("refused")
                raise
            decision = result["decision"]
            span.set(
                **{
                    "prohori.proposal_id": result.get("id") or result["proposal"]["id"],
                    "prohori.status": decision["status"],
                    "prohori.policy_version": POLICY,
                }
            )
            span.finish(decision["status"])
            return result

    async def _start(self, incident_id, actor, key, dry_run, agent_session):
        async with self.database.session() as session, session.begin():
            control = await session.get(AgentControlRow, "global", with_for_update=True)
            if not control:
                raise ToolRefusal("operator_controls_unavailable")
            request_key = fingerprint((incident_id, actor, key))
            existing = await session.scalar(
                select(SafetyProposalRow).where(SafetyProposalRow.request_key == request_key)
            )
            if existing:
                if existing.data["proposal"].get("agent_session_id") != agent_session:
                    raise ToolRefusal("idempotency_key_reused")
                return view(existing)
            incident, report = await self._context(session, incident_id)
            claim = self._claim(incident, report)
            if agent_session:
                source_session = await session.get(AgentSessionRow, agent_session)
                if (
                    not source_session
                    or source_session.incident_id != incident_id
                    or source_session.investigation_id != report.id
                    or source_session.state != "completed"
                ):
                    raise ToolRefusal("agent_session_not_approved_in_scope")
                checkpoint = source_session.data.get("checkpoint") or {}
                suggested = checkpoint.get("proposal", {})
                if (
                    checkpoint.get("status") != "approve"
                    or suggested.get("kind") != "restore_prior_fields"
                    or suggested.get("validated", {}).get("candidate_id") != claim["candidate_id"]
                ):
                    raise ToolRefusal("agent_action_does_not_match_confirmed_attribution")
            snapshot = await self.source.read(claim["object"])
            now = self.clock.now()
            identity = f"safe-{uuid4().hex}"
            proposal = {
                "id": identity,
                "action": "restore_prior_fields",
                "incident_id": incident_id,
                "incident_version": incident.aggregate_version,
                "investigation_id": report.id,
                "agent_session_id": agent_session,
                "attribution_version": report.version,
                "candidate_id": claim["candidate_id"],
                "target": claim["object"],
                "fields": claim["fields"],
                "evidence_ids": claim["evidence_ids"],
                "change_id": claim["change_id"],
                "revision": snapshot.get("revision") if snapshot else None,
                "control_version": control.version,
                "created_at": now.isoformat(),
                "expires_at": (now + self.ttl).isoformat(),
                "policy_version": POLICY,
                "submitted_by": actor,
                "provenance": snapshot.get("provenance", "local-simulated")
                if snapshot
                else "unavailable",
            }
            proposal["digest"] = proposal_digest(proposal)
            target_key = fingerprint(proposal["target"])
            conflict = await self._conflict(session, target_key, identity, now)
            if conflict:
                return (
                    view(conflict)
                    if conflict.incident_id == incident_id and not dry_run
                    else self._blocked(proposal, now, control, snapshot)
                )
            data = {"proposal": proposal, "approval": None, "keys": {}}
            decision = self._evaluate(
                data, now, control, snapshot, fresh=True, conflict=False, evidence=True
            )
            data["decision"] = decision
            if dry_run:
                return data | {"dry_run": True}
            if decision["status"] == "needs_review" and all(
                guard["outcome"] == "pass" or guard["id"] == "approval"
                for guard in decision["guards"]
            ):
                data["approval"] = {
                    "id": f"approve-{uuid4().hex}",
                    "status": "pending",
                    "role": "operator",
                    "digest": proposal["digest"],
                    "expires_at": proposal["expires_at"],
                }
            row = SafetyProposalRow(
                id=identity,
                incident_id=incident_id,
                request_key=request_key,
                target_key=target_key,
                version=0,
                data=data,
            )
            session.add(row)
            self._event(session, row, "safety_evaluated", now)
            return view(row)

    def _blocked(self, proposal, now, control, snapshot):
        data = {"proposal": proposal, "approval": None}
        return data | {
            "decision": self._evaluate(
                data, now, control, snapshot, fresh=True, conflict=True, evidence=True
            )
        }

    async def _conflict(self, session, target, identity, now):
        return await session.scalar(
            select(SafetyProposalRow)
            .join(IncidentRow, SafetyProposalRow.incident_id == IncidentRow.id)
            .where(
                SafetyProposalRow.target_key == target,
                SafetyProposalRow.id != identity,
                IncidentRow.status.notin_(("RESOLVED", "ESCALATED", "CLOSED")),
                SafetyProposalRow.data["approval"]["status"].astext.in_(("pending", "approved")),
                SafetyProposalRow.data["proposal"]["expires_at"].astext > now.isoformat(),
            )
            .limit(1)
        )

    def _evaluate(self, data, now, control, snapshot, **checks):
        proposal = data["proposal"]
        with trace_span(
            "safety.evaluate",
            attributes={
                "prohori.incident_id": proposal["incident_id"],
                "prohori.proposal_id": proposal["id"],
                "prohori.investigation_id": proposal["investigation_id"],
                "prohori.policy_version": POLICY,
                "prohori.provenance": proposal["provenance"],
                "prohori.evidence_count": len(proposal["evidence_ids"]),
            },
        ) as span:
            result = self._adjudicate(data, now, control, snapshot, **checks)
            guards = result["guards"]
            span.set(
                **{
                    "prohori.guards": ",".join(f"{g['id']}:{g['outcome']}" for g in guards),
                    "prohori.guard_count": len(guards),
                }
            )
            span.finish(result["status"])
            return result

    def _adjudicate(self, data, now, control, snapshot, **checks):
        controls = control.data | {"version": control.version}
        try:
            return adjudicate(
                data,
                now=now,
                controls=controls,
                snapshot=snapshot,
                recency=self.recency,
                snapshot_age=self.age,
                **checks,
            )
        except (ValueError, KeyError, TypeError, AttributeError):
            return {
                "status": "indeterminate",
                "guards": [
                    {
                        "id": "policy_input",
                        "outcome": "indeterminate",
                        "reason": "Malformed authoritative target state",
                    }
                ],
                "authorization": None,
                "policy_version": POLICY,
            }

    @staticmethod
    def _event(session, row, kind, now):
        row.version += 1
        if trace_parent():
            row.data = row.data | {"trace_parent": trace_parent(), "trace_id": trace_id()}
        SqlReliabilityStore._event(
            session, row.id, row.version, kind, now, view(row), row.incident_id
        )

    async def list(self, incident_id, limit, offset):
        query = select(SafetyProposalRow).order_by(
            SafetyProposalRow.data["proposal"]["created_at"].astext.desc(), SafetyProposalRow.id
        )
        if incident_id:
            query = query.where(SafetyProposalRow.incident_id == incident_id)
        async with self.database.session() as session:
            return [view(row) for row in await session.scalars(query.limit(limit).offset(offset))]

    async def history(self, identity):
        async with self.database.session() as session:
            row = await session.get(SafetyProposalRow, identity)
            if not row:
                raise LookupError("Safety proposal unavailable")
            events = await session.scalars(
                select(EventStoreRow)
                .where(EventStoreRow.aggregate_id == identity)
                .order_by(EventStoreRow.aggregate_version)
                .limit(50)
            )
            return view(row) | {
                "history": [
                    {
                        "type": event.event_type,
                        "at": event.occurred_at.isoformat(),
                        "version": event.aggregate_version,
                        "status": event.payload["decision"]["status"],
                        **(
                            {"trace_id": event.payload["trace_id"]}
                            if "trace_id" in event.payload
                            else {}
                        ),
                    }
                    for event in events
                ]
            }

    async def expire_due(self):
        now = self.clock.now()
        async with self.database.session() as session:
            identities = list(
                await session.scalars(
                    select(SafetyProposalRow.id)
                    .where(
                        SafetyProposalRow.data["approval"]["status"].astext.in_(
                            ("pending", "approved")
                        ),
                        SafetyProposalRow.data["proposal"]["expires_at"].astext <= now.isoformat(),
                    )
                    .limit(10)
                )
            )
        for identity in identities:
            await self.update(identity)

    async def update(
        self,
        identity,
        *,
        version=None,
        action="revalidate",
        key=None,
        actor=None,
        rationale=None,
        dry_run=False,
    ):
        async with self.database.session() as session, session.begin():
            control = await session.get(AgentControlRow, "global", with_for_update=True)
            row = await session.get(SafetyProposalRow, identity, with_for_update=True)
            if not row:
                raise LookupError("Safety proposal unavailable")
            data = dict(row.data)
            proposal = data["proposal"]
            approval = data["approval"]
            key_digest = fingerprint(key) if key else None
            signature = fingerprint((version, action, actor, rationale))
            prior = data["keys"].get(key_digest)
            if prior is not None and prior != signature:
                raise ToolRefusal("idempotency_key_reused")
            if version is not None and version != row.version and prior is None:
                raise ToolRefusal("stale_proposal_version")
            # Investigation review locks investigation before incident; share that order.
            report = await session.scalar(
                select(InvestigationRow)
                .where(InvestigationRow.id == proposal["investigation_id"])
                .with_for_update()
            )
            incident = await session.get(IncidentRow, row.incident_id, with_for_update=True)
            try:
                self._claim(incident, report)
                evidence = True
            except (ToolRefusal, LookupError):
                evidence = False
            fresh = bool(
                incident
                and report
                and incident.aggregate_version == proposal["incident_version"]
                and report.version == proposal["attribution_version"]
                and proposal["policy_version"] == POLICY
            )
            snapshot = await self.source.read(proposal["target"])
            now = self.clock.now()
            conflict = bool(await self._conflict(session, row.target_key, row.id, now))
            if (
                approval
                and approval["status"] in {"pending", "approved"}
                and now >= datetime.fromisoformat(approval["expires_at"])
            ):
                data["approval"] = approval = approval | {"status": "expired"}
            event = "safety_revalidated"
            if action != "revalidate" and prior is None:
                if len(data["keys"]) >= 10:
                    raise ToolRefusal("review_command_limit")
                expected = {
                    "approve": {"pending"},
                    "reject": {"pending"},
                    "revoke": {"pending", "approved"},
                }
                if not approval or approval["status"] not in expected[action]:
                    raise ToolRefusal("approval_closed_or_unavailable")
                decision = self._evaluate(
                    data, now, control, snapshot, fresh=fresh, conflict=conflict, evidence=evidence
                )
                if action == "approve" and (
                    decision["status"] != "needs_review"
                    or any(
                        g["id"] != "approval" and g["outcome"] != "pass" for g in decision["guards"]
                    )
                ):
                    raise ToolRefusal("proposal_no_longer_eligible")
                data["approval"] = approval | {
                    "status": {"approve": "approved", "reject": "rejected", "revoke": "revoked"}[
                        action
                    ],
                    "actor": actor,
                    "rationale": sanitize(rationale),
                    "decided_at": now.isoformat(),
                }
                data["keys"] = data["keys"] | {key_digest: signature}
                event = f"safety_approval_{data['approval']['status']}"
            result = self._evaluate(
                data, now, control, snapshot, fresh=fresh, conflict=conflict, evidence=evidence
            )
            if (
                data.get("approval")
                and data["approval"]["status"] in {"pending", "approved"}
                and (
                    not fresh
                    or control.version != proposal["control_version"]
                    or (snapshot is not None and snapshot.get("revision") != proposal["revision"])
                )
            ):
                data["approval"] = data["approval"] | {"status": "superseded"}
                result = result | {"status": "blocked", "authorization": None}
            if data.get("approval") and data["approval"]["status"] in {"rejected", "revoked"}:
                result = result | {"status": "blocked", "authorization": None}
            data["decision"] = result
            if dry_run:
                return {
                    "id": row.id,
                    "version": row.version,
                    "dry_run": True,
                    **{k: v for k, v in data.items() if k != "keys"},
                }
            previous = row.data["decision"]
            if (
                event != "safety_revalidated"
                or previous["status"] != result["status"]
                or previous["guards"] != result["guards"]
                or row.data["approval"] != data["approval"]
            ):
                row.data = data
                self._event(session, row, event, now)
            # Phase 7 must retrieve a current decision by this ID.
            return view(row) | {"decision": result}

    async def command_in(self, session, identity, simulator) -> AuthorizedRemediation:
        """Re-evaluate Phase 6 inside the simulator's mutation transaction."""
        with trace_span("safety.revalidate", attributes={"prohori.proposal_id": identity}) as span:
            try:
                action = await self._command_in(session, identity, simulator, span)
            except (ToolRefusal, LookupError) as exc:
                span.finish("refused", reason=str(exc) if isinstance(exc, ToolRefusal) else None)
                raise
            span.set(
                **{
                    "prohori.incident_id": action.incident_id,
                    "prohori.provenance": action.provenance,
                    "prohori.revision": action.revision,
                }
            )
            span.finish("authorized")
            return action

    async def _command_in(self, session, identity, simulator, span: Span) -> AuthorizedRemediation:
        control = await session.get(AgentControlRow, "global", with_for_update=True)
        row = await session.get(SafetyProposalRow, identity, with_for_update=True)
        if row is None:
            raise LookupError("Safety proposal unavailable")
        span.link(row.data.get("trace_parent"))
        proposal = row.data["proposal"]
        if (
            not control
            or proposal["provenance"] != "postgres-simulated"
            or proposal_digest(proposal) != proposal["digest"]
        ):
            raise ToolRefusal("unsupported_authorization_provenance_or_digest")
        incident, report = await self._context(session, row.incident_id)
        claim = self._claim(incident, report)
        fresh = (
            incident.aggregate_version == proposal["incident_version"]
            and report.version == proposal["attribution_version"]
            and proposal["policy_version"] == POLICY
            and claim["candidate_id"] == proposal["candidate_id"]
            and claim["fields"] == proposal["fields"]
            and claim["object"] == proposal["target"]
            and claim["evidence_ids"] == proposal["evidence_ids"]
        )
        snapshot = await simulator.read_in(session, proposal["target"], lock=True)
        if snapshot is None or snapshot["revision"] != proposal["revision"]:
            raise ToolRefusal("authoritative_revision_changed")
        now = self.clock.now()
        conflict = bool(await self._conflict(session, row.target_key, row.id, now))
        result = self._evaluate(
            row.data, now, control, snapshot, fresh=fresh, conflict=conflict, evidence=True
        )
        if result["authorization"] is None:
            refused = next(
                (g["id"] for g in result["guards"] if g["outcome"] != "pass"), result["status"]
            )
            raise ToolRefusal(f"authorization_refused:{refused}")
        return AuthorizedRemediation(**result["authorization"])
