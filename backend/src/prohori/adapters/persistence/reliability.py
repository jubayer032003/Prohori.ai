from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from uuid import uuid4

from sqlalchemy import and_, or_, select
from sqlalchemy.dialects.postgresql import insert

from prohori.adapters.persistence.database import Database
from prohori.adapters.persistence.models import (
    EventStoreRow,
    EvidenceRow,
    IncidentProjectionRow,
    IncidentRow,
    ObservationRow,
    OutboxRow,
    ReplaySessionRow,
    ServiceDependencyRow,
    ServiceRow,
)
from prohori.adapters.persistence.reliability_models import (
    EvaluationEvidenceRow,
    EvaluationRow,
    ReliabilityPolicyRow,
)
from prohori.application.reliability import EvaluationInput, digest
from prohori.domain.entities.models import Incident
from prohori.domain.exceptions import InvalidTransition
from prohori.domain.lifecycle.incident import IncidentStatus, transition
from prohori.domain.ports.contracts import Clock
from prohori.domain.slo.counters import RequestCounterSample
from prohori.domain.slo.detection import Detection
from prohori.domain.slo.evaluator import Attempt, Coverage
from prohori.domain.value_objects import AutonomyLevel, Severity, ensure_aware

MAX_ROWS = 100_000


def attempt(row: ObservationRow, evidence: EvidenceRow) -> Attempt:
    attrs = row.payload.get("attributes")
    attrs = attrs if isinstance(attrs, dict) else {}
    outcome = attrs.get("outcome")
    status = attrs.get("http_status", attrs.get("http.response.status_code"))
    shed = attrs.get("local_rate_limited") is True or attrs.get("response_flag") == "RL"
    failure = {"success": False, "error": True, "failure": True}.get(str(outcome))
    if outcome == "mesh_rejected" and (shed or (type(status) is int and 400 <= status < 600)):
        failure = True
    raw_duration = attrs.get("latency_ms")
    try:
        duration = Decimal(str(raw_duration))
        if not duration.is_finite() or duration < 0:
            duration = None
    except InvalidOperation:
        duration = None
    number = attrs.get("attempt_number")
    return Attempt(
        context=row.payload.get("replay_session_id")
        or (
            row.deduplication_key.rpartition(":")[0]
            if evidence.source == "fixture-replay"
            else f"{evidence.source}:{attrs.get('producer', 'default')}"
        ),
        service=row.service_id,
        route=attrs["route"] if isinstance(attrs.get("route"), str) else "",
        request=attrs["request_id"] if isinstance(attrs.get("request_id"), str) else "",
        number=number if type(number) is int else 0,
        at=row.observed_at,
        failed=failure,
        evidence=evidence.id,
        edge=attrs.get("edge_path", True) is True,
        canary=attrs.get("is_canary") is True,
        shed=shed,
        final=attrs.get("final") if isinstance(attrs.get("final"), bool) else None,
        merchant=attrs.get("merchant_id") if isinstance(attrs.get("merchant_id"), str) else None,
        duration_ms=duration,
        pod=attrs.get("pod") if isinstance(attrs.get("pod"), str) else None,
        status=status if type(status) is int else None,
    )


class SqlReliabilityStore:
    def __init__(self, database: Database) -> None:
        self.database = database

    async def policy_options(self, service: str) -> dict:
        async with self.database.session() as session:
            if await session.get(ServiceRow, service) is None:
                raise LookupError("Unknown service")
            row = await session.get(ReliabilityPolicyRow, service)
            return row.options if row else {}

    async def save_policy_options(self, service: str, options: dict) -> None:
        async with self.database.session() as session, session.begin():
            if await session.get(ServiceRow, service, with_for_update=True) is None:
                raise LookupError("Unknown service")
            await session.execute(
                insert(ReliabilityPolicyRow)
                .values(service_id=service, options=options)
                .on_conflict_do_update(
                    index_elements=[ReliabilityPolicyRow.service_id], set_={"options": options}
                )
            )

    async def replay_end(self, service: str, replay: str) -> datetime:
        async with self.database.session() as session:
            run = await session.get(ReplaySessionRow, replay)
            if run is None:
                raise LookupError("Unknown replay session")
            if run.completed_at is None:
                raise ValueError("Replay has not completed")
            boundary = await session.scalar(
                select(ObservationRow.observed_at)
                .where(
                    ObservationRow.service_id == service,
                    ObservationRow.observation_type.in_(["coverage", "request_counter"]),
                    ObservationRow.deduplication_key.startswith(replay + ":", autoescape=True),
                )
                .order_by(ObservationRow.observed_at.desc())
                .limit(1)
            )
            return boundary or run.completed_at

    async def counters(
        self,
        service: str,
        route: str,
        start: datetime,
        end: datetime,
        replay: str | None,
    ) -> list[RequestCounterSample]:
        async with self.database.session() as session:
            catalog = await session.get(ServiceRow, service)
            if catalog is None or not catalog.edge_path:
                raise LookupError("No user-visible counter scope for this service")
            statement = (
                select(ObservationRow, EvidenceRow)
                .join(
                    EvidenceRow,
                    EvidenceRow.observation_id == ObservationRow.id,
                )
                .where(
                    ObservationRow.service_id == service,
                    ObservationRow.observation_type == "request_counter",
                    ObservationRow.observed_at.between(start, end),
                    ObservationRow.payload["attributes"]["route"].astext == route,
                    ObservationRow.payload["attributes"]["counter_contract"].astext
                    == "eligible-v1",
                )
                .limit(MAX_ROWS + 1)
            )
            if replay:
                statement = statement.where(
                    EvidenceRow.source == "fixture-replay",
                    ObservationRow.deduplication_key.startswith(replay + ":", autoescape=True),
                )
            else:
                statement = statement.where(EvidenceRow.source != "fixture-replay")
            rows = (await session.execute(statement)).all()
        if len(rows) > MAX_ROWS:
            raise ValueError("Counter observation limit exceeded")
        sources = {
            (evidence.source, row.payload["attributes"].get("producer", "default"))
            for row, evidence in rows
        }
        if len(sources) > 1:
            raise ValueError("Multiple counter sources for this service and route")
        return [
            RequestCounterSample(
                row.observed_at,
                row.payload["attributes"].get("total", -1),
                row.payload["attributes"].get("failed", -1),
                evidence.id,
            )
            for row, evidence in rows
        ]

    async def read(
        self, service: str, start: datetime, end: datetime, replay: str | None, route: str | None
    ) -> EvaluationInput:
        async with self.database.session() as session:
            catalog = await session.get(ServiceRow, service)
            if catalog is None:
                raise LookupError("Unknown service")
            replay_row = await session.get(ReplaySessionRow, replay) if replay else None
            if replay and not replay_row:
                raise LookupError("Unknown replay session")
            statement = (
                select(ObservationRow, EvidenceRow)
                .join(EvidenceRow, EvidenceRow.observation_id == ObservationRow.id)
                .where(
                    ObservationRow.service_id == service,
                    ObservationRow.observation_type.in_(["request", "coverage"]),
                    ObservationRow.observed_at >= start,
                    or_(
                        ObservationRow.observed_at <= end,
                        and_(
                            ObservationRow.observation_type == "coverage",
                            ObservationRow.observed_at <= end + timedelta(seconds=60),
                        ),
                    )
                    if catalog.application_id is not None
                    else ObservationRow.observed_at <= end,
                )
                .order_by(ObservationRow.observed_at, ObservationRow.id, EvidenceRow.id)
                .limit(MAX_ROWS + 1)
            )
            if replay:
                statement = statement.where(
                    EvidenceRow.source == "fixture-replay",
                    ObservationRow.deduplication_key.startswith(replay + ":", autoescape=True),
                )
            else:
                statement = statement.where(EvidenceRow.source != "fixture-replay")
            if route:
                statement = statement.where(
                    ObservationRow.payload["attributes"]["route"].astext == route
                )
            rows = (await session.execute(statement)).all()
            if len(rows) > MAX_ROWS:
                raise ValueError(
                    "Observation limit exceeded. Use a narrower service or replay scope."
                )
            dependencies = (await session.scalars(select(ServiceDependencyRow))).all()
        collection_parent = (
            replay_row.payload.get("collect_trace_parent")
            if replay_row
            else next(
                (
                    record.payload["collect_trace_parent"]
                    for record, _ in reversed(rows)
                    if record.payload.get("collect_trace_parent")
                ),
                None,
            )
        )
        attempts, coverage = [], []
        seen = set()
        for row, evidence in rows:
            if row.id in seen:
                continue
            seen.add(row.id)
            if row.observation_type == "request" and row.observed_at < end:
                item = attempt(row, evidence)
                if not catalog.edge_path:
                    item = replace(item, edge=False)
                attempts.append(item)
            elif row.observation_type == "coverage":
                attrs = row.payload.get("attributes", {})
                if not replay and route is None and attrs.get("route") != "*":
                    continue
                seconds = attrs.get("complete_seconds")
                if type(seconds) is int and 0 < seconds <= 30 * 86400:
                    coverage.append(
                        Coverage(
                            row.observed_at - timedelta(seconds=seconds),
                            row.observed_at,
                            evidence.id,
                            attrs.get("pod"),
                        )
                    )
        return EvaluationInput(
            catalog.edge_path,
            attempts,
            coverage,
            [(row.upstream_id, row.downstream_id, row.user_visible) for row in dependencies],
            collection_parent,
        )

    async def save(self, result: dict, detection: Detection | None) -> dict:
        async with self.database.session() as session, session.begin():
            if await session.get(ServiceRow, result["service"], with_for_update=True) is None:
                raise LookupError("Unknown service")
            existing = await session.get(EvaluationRow, result["id"])
            if existing:
                return existing.result
            at = datetime.fromisoformat(result["evaluated_at"])
            result = dict(result)
            if detection:
                result["incident_id"] = await self._record_incident(session, result, detection, at)
            await session.execute(
                insert(EvaluationRow).values(
                    id=result["id"],
                    service_id=result["service"],
                    evaluated_at=at,
                    result=result,
                )
            )
            if result["evidence_ids"]:
                # Keep each SQL batch below the driver's bound parameter limit.
                for offset in range(0, len(result["evidence_ids"]), 1000):
                    await session.execute(
                        insert(EvaluationEvidenceRow),
                        [
                            {"evaluation_id": result["id"], "evidence_id": item}
                            for item in result["evidence_ids"][offset : offset + 1000]
                        ],
                    )
            self._event(
                session,
                result["id"],
                1,
                "slo_evaluation_completed",
                at,
                {
                    "evaluation_id": result["id"],
                    "policy_version": result["policy_version"],
                },
                result["id"],
            )
            return result

    async def _record_incident(self, session, result, detection, at) -> str:
        service_row = await session.get(ServiceRow, result["service"])
        scope = digest(
            {key: result[key] for key in ("service", "route", "replay")}
            | {
                "condition": detection.condition,
            }
        )
        current = (
            await session.execute(
                select(IncidentRow, IncidentProjectionRow)
                .join(IncidentProjectionRow)
                .where(
                    IncidentProjectionRow.data["detection_scope"].astext == scope,
                    IncidentRow.status != IncidentStatus.RESOLVED.value,
                )
                .order_by(IncidentRow.created_at.desc())
                .limit(1)
                .with_for_update(of=IncidentRow)
            )
        ).first()
        if current:
            row, projection = current
            if row.updated_at > at:
                return row.id
            previous_severity = row.severity
            row.aggregate_version += 1
            row.updated_at = at
            row.severity = detection.severity.value
            kind = "incident_impact_updated"
        else:
            previous_severity = None
            row = IncidentRow(
                id=f"incident-{uuid4().hex}",
                summary=detection.condition,
                severity=detection.severity.value,
                status=IncidentStatus.DETECTED.value,
                autonomy_level="L0",
                aggregate_version=1,
                created_at=at,
                updated_at=at,
                application_id=service_row.application_id if service_row else None,
                environment=service_row.environment if service_row else None,
            )
            session.add(row)
            await session.flush()
            projection = IncidentProjectionRow(incident_id=row.id)
            session.add(projection)
            kind = "incident_detected"
        payload = {
            "id": row.id,
            "detected_at": row.created_at.isoformat(),
            "status": row.status,
            "severity": row.severity,
            "detection_scope": scope,
            "service": result["service"],
            **(
                {
                    "application_id": service_row.application_id,
                    "logical_service": service_row.logical_name or result["service"],
                    "environment": service_row.environment,
                }
                if service_row and service_row.application_id
                else {}
            ),
            "route": result["route"],
            "condition": detection.condition,
            "attribution": projection.data.get("attribution", "pending") if current else "pending",
            "evaluation_id": result["id"],
            "impact": result["impact"],
            "evidence_ids": result["evidence_ids"][:100],
            "evidence_count": len(result["evidence_ids"]),
            "notify_operator": result["replay"] is None
            and (
                kind == "incident_detected"
                or (row.severity == "SEV-1" and previous_severity != "SEV-1")
            ),
        }
        if current:
            for key in ("investigation_id", "remediation_saga_id"):
                if key in projection.data:
                    payload[key] = projection.data[key]
        projection.data = payload
        projection.projection_version = row.aggregate_version
        projection.updated_at = at
        self._event(session, row.id, row.aggregate_version, kind, at, payload, result["id"])
        return row.id

    async def begin_attribution(self, incident_id: str, actor: str, clock: Clock) -> Incident:
        async with self.database.session() as session, session.begin():
            row = await session.get(IncidentRow, incident_id, with_for_update=True)
            if row is None:
                raise LookupError("Incident unavailable")
            projection = await session.get(IncidentProjectionRow, incident_id)
            if projection is None:
                raise LookupError("Incident projection unavailable")
            status = IncidentStatus(row.status)
            if status == IncidentStatus.DETECTED:
                status = transition(status, IncidentStatus.ATTRIBUTING)
                at = max(ensure_aware(clock.now()), row.updated_at)
                row.status, row.updated_at = status.value, at
                row.aggregate_version += 1
                projection.data = {**projection.data, "status": status.value}
                projection.updated_at = at
                projection.projection_version = row.aggregate_version
                self._event(
                    session,
                    row.id,
                    row.aggregate_version,
                    "incident_attribution_started",
                    at,
                    {"incident_id": row.id, "actor": actor, "status": status.value},
                    projection.data["evaluation_id"],
                )
            elif status != IncidentStatus.ATTRIBUTING:
                raise InvalidTransition("Incident is no longer awaiting initial investigation")
            return Incident(
                id=row.id,
                summary=row.summary,
                severity=Severity(row.severity),
                status=status,
                autonomy_level=AutonomyLevel(row.autonomy_level),
                version=row.aggregate_version,
            )

    @staticmethod
    def _event(session, aggregate, version, kind, at, payload, correlation):
        event_id = f"{aggregate}:{version}"
        session.add(
            EventStoreRow(
                event_id=event_id,
                aggregate_id=aggregate,
                aggregate_version=version,
                event_type=kind,
                occurred_at=at,
                correlation_id=correlation,
                payload=payload,
            )
        )
        session.add(
            OutboxRow(
                id=event_id,
                aggregate_id=aggregate,
                event_type=kind,
                correlation_id=correlation,
                available_at=at,
                payload=payload,
            )
        )

    async def history(self, limit: int, offset: int) -> list[dict]:
        async with self.database.session() as session:
            rows = await session.scalars(
                select(EvaluationRow)
                .order_by(EvaluationRow.evaluated_at.desc(), EvaluationRow.id)
                .offset(offset)
                .limit(limit)
            )
            return [
                {
                    k: row.result.get(k)
                    for k in (
                        "id",
                        "service",
                        "evaluated_at",
                        "policy_version",
                        "window",
                        "incident_id",
                    )
                }
                for row in rows
            ]

    async def latest_live(self) -> list[dict]:
        async with self.database.session() as session:
            rows = await session.scalars(
                select(EvaluationRow.result)
                .where(
                    EvaluationRow.result["route"].astext.is_(None),
                    EvaluationRow.result["replay"].astext.is_(None),
                )
                .distinct(EvaluationRow.service_id)
                .order_by(
                    EvaluationRow.service_id, EvaluationRow.evaluated_at.desc(), EvaluationRow.id
                )
            )
            return list(rows)

    async def evaluation(self, identity: str) -> dict | None:
        async with self.database.session() as session:
            row = await session.get(EvaluationRow, identity)
            return row.result if row else None

    async def incidents(self, limit: int, offset: int) -> list[dict]:
        async with self.database.session() as session:
            return list(
                await session.scalars(
                    select(IncidentProjectionRow.data)
                    .order_by(
                        IncidentProjectionRow.updated_at.desc(), IncidentProjectionRow.incident_id
                    )
                    .offset(offset)
                    .limit(limit)
                )
            )

    async def incident(self, identity: str) -> dict | None:
        async with self.database.session() as session:
            row = await session.get(IncidentProjectionRow, identity)
            return row.data if row else None

    async def evidence(self, identity: str) -> dict | None:
        async with self.database.session() as session:
            row = await session.get(EvidenceRow, identity)
            return (
                {
                    "id": row.id,
                    "source": row.source,
                    "locator": row.locator,
                    "occurred_at": row.occurred_at,
                    "payload": row.payload,
                }
                if row
                else None
            )
