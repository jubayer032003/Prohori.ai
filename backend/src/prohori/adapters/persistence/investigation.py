from datetime import datetime, timedelta
from uuid import uuid4

from sqlalchemy import or_, select

from prohori.adapters.persistence.database import Database
from prohori.adapters.persistence.models import (
    EventStoreRow,
    IncidentProjectionRow,
    IncidentRow,
    InvestigationRow,
    ServiceDependencyRow,
)
from prohori.adapters.persistence.reliability import SqlReliabilityStore
from prohori.application.investigation import Review
from prohori.application.tracing import trace_parent, trace_span
from prohori.domain.exceptions import InvalidTransition
from prohori.domain.lifecycle.incident import IncidentStatus, transition


def view(row: InvestigationRow) -> dict:
    return {
        **row.data,
        "id": row.id,
        "incident_id": row.incident_id,
        "status": row.status,
        "version": row.version,
        "created_at": row.created_at.isoformat(),
        "attempts": row.attempts,
    }


class SqlInvestigationStore:
    def __init__(self, database: Database, learning=None) -> None:
        self.database = database
        self.learning = learning

    async def topology(self):
        async with self.database.session() as session:
            rows = await session.execute(
                select(
                    ServiceDependencyRow.upstream_id,
                    ServiceDependencyRow.downstream_id,
                    ServiceDependencyRow.route,
                ).order_by(
                    ServiceDependencyRow.upstream_id,
                    ServiceDependencyRow.downstream_id,
                    ServiceDependencyRow.route,
                )
            )
            return tuple(tuple(row) for row in rows)

    async def eligible(self) -> str | None:
        async with self.database.session() as session:
            return await session.scalar(
                select(IncidentRow.id)
                .join(IncidentProjectionRow)
                .outerjoin(InvestigationRow)
                .where(
                    InvestigationRow.id.is_(None),
                    IncidentRow.status == IncidentStatus.DETECTED.value,
                    IncidentProjectionRow.data["notify_operator"].as_boolean().is_(True),
                )
                .order_by(IncidentRow.created_at, IncidentRow.id)
                .limit(1)
            )

    async def get(self, identity: str) -> dict | None:
        async with self.database.session() as session:
            row = await session.get(InvestigationRow, identity)
            return view(row) if row else None

    async def for_incident(self, identity: str) -> dict | None:
        async with self.database.session() as session:
            row = await session.scalar(
                select(InvestigationRow).where(InvestigationRow.incident_id == identity)
            )
            return view(row) if row else None

    async def queue(self, incident: str, context: dict, now: datetime) -> dict:
        async with self.database.session() as session, session.begin():
            parent = await session.get(IncidentRow, incident, with_for_update=True)
            if parent is None:
                raise LookupError("Incident unavailable")
            existing = await session.scalar(
                select(InvestigationRow).where(InvestigationRow.incident_id == incident)
            )
            if existing:
                return view(existing)
            if parent.status not in {
                IncidentStatus.DETECTED.value,
                IncidentStatus.ATTRIBUTING.value,
            }:
                raise InvalidTransition("Incident cannot start an initial investigation")
            row = InvestigationRow(
                id=f"inv-{uuid4().hex}",
                incident_id=incident,
                evaluation_id=context["evaluation_id"],
                status="queued",
                version=1,
                attempts=0,
                created_at=now,
                data={
                    "context": context,
                    **({"trace_parent": trace_parent()} if trace_parent() else {}),
                },
            )
            session.add(row)
            SqlReliabilityStore._event(
                session,
                row.id,
                1,
                "investigation_queued",
                now,
                {"incident_id": incident, "evaluation_id": row.evaluation_id},
                incident,
            )
            return view(row)

    async def claim(self, now: datetime, seconds: int):
        async with self.database.session() as session, session.begin():
            row = await session.scalar(
                select(InvestigationRow)
                .where(
                    or_(
                        InvestigationRow.status == "queued",
                        (InvestigationRow.status == "running")
                        & (InvestigationRow.lease_until <= now),
                    ),
                )
                .order_by(InvestigationRow.created_at, InvestigationRow.id)
                .limit(1)
                .with_for_update(skip_locked=True)
            )
            if not row:
                return None
            row.version += 1
            if row.attempts >= 3:
                row.status, row.lease, row.lease_until = "failed", None, None
                row.data = row.data | {"error": "Investigation retry budget exhausted"}
                SqlReliabilityStore._event(
                    session,
                    row.id,
                    row.version,
                    "investigation_failed",
                    now,
                    {"reason": row.data["error"]},
                    row.incident_id,
                )
                return None
            row.status, row.lease, row.lease_until = (
                "running",
                uuid4().hex,
                now + timedelta(seconds=seconds),
            )
            row.attempts += 1
            SqlReliabilityStore._event(
                session,
                row.id,
                row.version,
                "investigation_started",
                now,
                {"attempt": row.attempts},
                row.incident_id,
            )
            return row.id, row.incident_id, row.lease, row.evaluation_id

    @staticmethod
    async def _set_incident(session, row, status, attribution, now):
        incident = await session.get(IncidentRow, row.incident_id, with_for_update=True)
        projection = await session.get(IncidentProjectionRow, row.incident_id)
        current = IncidentStatus(incident.status)
        if current == IncidentStatus.NEEDS_REVIEW and status == IncidentStatus.ATTRIBUTED:
            current = transition(current, IncidentStatus.ATTRIBUTING)
            incident.aggregate_version += 1
            SqlReliabilityStore._event(
                session,
                incident.id,
                incident.aggregate_version,
                "incident_attribution_resumed",
                now,
                {"investigation_id": row.id},
                row.id,
            )
        if status != current:
            transition(current, status)
        at = max(now, incident.updated_at)
        incident.status, incident.updated_at = status.value, at
        incident.aggregate_version += 1
        projection.projection_version, projection.updated_at = incident.aggregate_version, at
        projection.data = projection.data | {
            "status": status.value,
            "attribution": attribution,
            "investigation_id": row.id,
        }
        SqlReliabilityStore._event(
            session,
            incident.id,
            incident.aggregate_version,
            "incident_attribution_updated",
            at,
            {"status": status.value, "attribution": attribution, "investigation_id": row.id},
            row.id,
        )

    async def finish(self, identity: str, lease: str, result: dict, now: datetime) -> None:
        async with self.database.session() as session, session.begin():
            row = await session.get(InvestigationRow, identity, with_for_update=True)
            if not row or row.lease != lease:
                return
            proposed = bool(result["decision"]["proposal"])
            row.status = "proposed" if proposed else "abstained"
            row.version += 1
            row.lease = row.lease_until = None
            row.data = result | {"completed_at": now.isoformat(), "reviews": []}
            await self._set_incident(
                session,
                row,
                IncidentStatus.ATTRIBUTING if proposed else IncidentStatus.NEEDS_REVIEW,
                row.status,
                now,
            )
            SqlReliabilityStore._event(
                session,
                row.id,
                row.version,
                "attribution_proposed" if proposed else "attribution_abstained",
                now,
                row.data,
                row.incident_id,
            )

    async def review(self, incident: str, review: Review, now: datetime) -> dict:
        async with self.database.session() as session, session.begin():
            row = await session.scalar(
                select(InvestigationRow)
                .where(InvestigationRow.incident_id == incident)
                .with_for_update()
            )
            if row is None:
                raise LookupError("Investigation unavailable")
            reviews = row.data.get("reviews", [])
            previous = next((item for item in reviews if item["key"] == review.key), None)
            decision = row.data.get("decision", {})
            selection = (
                review.candidate_id
                if review.action == "correct"
                else decision.get("proposal")
                if review.action == "confirm"
                else None
            )
            data = {
                "action": review.action,
                "candidate_id": selection,
                "actor": review.actor,
                "role": review.role,
                "rationale": review.rationale,
                "key": review.key,
                "expected_version": review.version,
            }
            if previous:
                if any(previous[key] != value for key, value in data.items()):
                    raise InvalidTransition("Idempotency key was used for a different decision")
                return view(row)
            if review.version != row.version or row.status not in {
                "proposed",
                "abstained",
                "more_evidence_requested",
            }:
                raise InvalidTransition("Investigation version is stale or review is closed")
            if review.action in {"confirm", "correct"} and not any(
                candidate["id"] == selection and candidate["eligible"]
                for candidate in decision["candidates"]
            ):
                raise InvalidTransition(
                    "Review requires an eligible candidate from this investigation"
                )
            status = {
                "confirm": "confirmed",
                "correct": "corrected",
                "reject": "rejected",
                "request_evidence": "more_evidence_requested",
            }[review.action]
            if review.dry_run:
                return view(row) | {"dry_run": True, "proposed_status": status}
            if len(reviews) >= 20:
                raise InvalidTransition("Review history limit reached")
            row.status, row.version = status, row.version + 1
            data.update(
                at=now.isoformat(), version=row.version, original_proposal=decision.get("proposal")
            )
            row.data = row.data | {"reviews": [*reviews, data]}
            await self._set_incident(
                session,
                row,
                IncidentStatus.ATTRIBUTED if selection else IncidentStatus.NEEDS_REVIEW,
                status,
                now,
            )
            SqlReliabilityStore._event(
                session, row.id, row.version, f"attribution_{status}", now, data, row.incident_id
            )
            if self.learning is not None:
                if hasattr(self.learning, "process_review"):
                    async with session.begin_nested():
                        await self.learning.process_review(
                            session,
                            investigation_row=row,
                            action=review.action,
                            actor=review.actor,
                            role=review.role,
                            selection=selection,
                            rationale=review.rationale,
                            now=now,
                        )
                elif review.action == "correct" and selection:
                    chosen = next(
                        (c for c in decision.get("candidates", []) if c["id"] == selection), None
                    )
                    changes = row.data.get("correlation", {}).get("changes", [])
                    matched_change = (
                        next((ch for ch in changes if ch["id"] == chosen.get("change_id")), None)
                        if chosen
                        else None
                    )
                    target_object = matched_change.get("object") if matched_change else None
                    service_name = (
                        row.data.get("context", {}).get("incident", {}).get("service")
                        or (chosen.get("target") if chosen else "")
                        or ""
                    )
                    if chosen:
                        with trace_span(
                            "pipeline.learn",
                            attributes={
                                "prohori.stage": "learn",
                                "prohori.incident_id": row.incident_id,
                                "prohori.investigation_id": row.id,
                                "prohori.service": service_name,
                            },
                        ):
                            correction = await self.learning.record_correction(
                                session,
                                incident_id=row.incident_id,
                                service=service_name,
                                actor=review.actor,
                                corrected_at=now,
                                original_proposal=decision.get("proposal"),
                                candidate=chosen,
                                target_object=target_object,
                                rationale=review.rationale,
                            )
                            SqlReliabilityStore._event(
                                session,
                                correction["id"],
                                1,
                                "learning_correction_recorded",
                                now,
                                correction,
                                row.incident_id,
                            )
            return view(row)

    async def timeline(self, identity: str) -> list[dict]:
        async with self.database.session() as session:
            rows = await session.scalars(
                select(EventStoreRow)
                .where(EventStoreRow.aggregate_id == identity)
                .order_by(EventStoreRow.aggregate_version)
                .limit(50)
            )
            return [
                {"type": row.event_type, "at": row.occurred_at, "version": row.aggregate_version}
                for row in rows
            ]
