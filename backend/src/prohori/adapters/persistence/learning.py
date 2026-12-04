"""PostgreSQL persistence for feedback, operational knowledge, retrievals, and evaluations."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import func, select

from prohori.adapters.persistence.database import Database
from prohori.adapters.persistence.models import (
    EventStoreRow,
    InvestigationRow,
    LearningEvaluationRow,
    LearningRetrievalRow,
    OperationalKnowledgeRow,
    OperatorCorrectionRow,
)
from prohori.adapters.persistence.reliability import SqlReliabilityStore
from prohori.domain.exceptions import InvalidTransition
from prohori.domain.learning import (
    CalibrationSummary,
    CorrectionRecord,
    KnowledgeRetrievalMatch,
    OperationalKnowledge,
    compute_calibration_summary,
)


def _to_record(row: OperatorCorrectionRow) -> CorrectionRecord:
    data = row.data or {}
    return CorrectionRecord(
        id=row.id,
        incident_id=row.incident_id,
        service=str(data.get("service", "")),
        actor=row.actor,
        corrected_at=row.corrected_at.isoformat(),
        original_proposal=data.get("original_proposal"),
        corrected_candidate_id=data.get("corrected_candidate_id"),
        mechanism=str(data.get("mechanism", "unknown")),
        target_object=data.get("target_object"),
        fields=tuple(data.get("fields") or ()),
        evidence_ids=tuple(data.get("evidence_ids") or ()),
        rationale=str(data.get("rationale", "")),
        decision=str(data.get("decision", "CORRECTED")),
        eligibility=str(data.get("eligibility", "ELIGIBLE")),
        eligibility_reasons=tuple(data.get("eligibility_reasons") or ()),
        knowledge_id=data.get("knowledge_id"),
        provenance=str(data.get("provenance", "development")),
    )


def _to_knowledge(row: OperationalKnowledgeRow) -> OperationalKnowledge:
    data = row.data or {}
    return OperationalKnowledge(
        id=row.id,
        knowledge_key=row.knowledge_key,
        version=row.version,
        knowledge_kind=row.knowledge_kind,
        source_incident_id=row.source_incident_id,
        source_investigation_id=row.source_investigation_id,
        source_correction_id=row.source_correction_id,
        mechanism=row.mechanism,
        resource_kind=row.resource_kind,
        field_paths=tuple(data.get("field_paths") or ()),
        response_flags=tuple(data.get("response_flags") or ()),
        reporter_direction=data.get("reporter_direction"),
        dependency_relationship=data.get("dependency_relationship"),
        metric_patterns=tuple(data.get("metric_patterns") or ()),
        log_patterns=tuple(data.get("log_patterns") or ()),
        trace_patterns=tuple(data.get("trace_patterns") or ()),
        change_sources=tuple(data.get("change_sources") or ()),
        expected_effect=str(data.get("expected_effect", "")),
        known_counter_evidence=tuple(data.get("known_counter_evidence") or ()),
        applicability_conditions=tuple(data.get("applicability_conditions") or ()),
        limitations=tuple(data.get("limitations") or ()),
        eligibility=row.eligibility,
        supersedes_id=row.supersedes_id,
        created_at=row.created_at.isoformat(),
        last_validated_at=row.last_validated_at.isoformat(),
        provenance=row.provenance,
        source_evidence_ids=tuple(data.get("source_evidence_ids") or ()),
        service_context=str(data.get("service_context", "")),
        advisory_only=True,
    )


def _to_retrieval_dict(row: LearningRetrievalRow) -> dict[str, Any]:
    return {
        "id": row.id,
        "incident_id": row.incident_id,
        "investigation_id": row.investigation_id,
        "knowledge_id": row.knowledge_id,
        "knowledge_version": row.knowledge_version,
        "outcome": row.outcome,
        "retrieved_at": row.retrieved_at.isoformat(),
        "trace_id": row.trace_id,
        **(row.data or {}),
    }


def _to_eval_dict(row: LearningEvaluationRow) -> dict[str, Any]:
    return {
        "id": row.id,
        "dataset_version": row.dataset_version,
        "dataset_provenance": row.dataset_provenance,
        "status": row.status,
        "created_at": row.created_at.isoformat(),
        "completed_at": row.completed_at.isoformat(),
        "trace_id": row.trace_id,
        "summary": row.summary,
        "cases": row.cases,
    }


class SqlLearningStore:
    def __init__(self, database: Database) -> None:
        self.database = database

    async def record_correction(
        self,
        session: Any,
        *,
        incident_id: str,
        service: str,
        actor: str,
        corrected_at: datetime,
        original_proposal: str | None,
        candidate: dict[str, Any],
        target_object: dict[str, Any] | None,
        rationale: str,
        decision: str = "CORRECTED",
        eligibility: str = "ELIGIBLE",
        eligibility_reasons: tuple[str, ...] = (),
        knowledge_id: str | None = None,
        provenance: str = "development",
        extra: dict[str, Any] | None = None,
        identity: str | None = None,
    ) -> dict[str, Any]:
        resolved_id = identity or f"corr-{uuid4().hex}"
        data = {
            "service": service,
            "decision": decision,
            "eligibility": eligibility,
            "eligibility_reasons": list(eligibility_reasons),
            "knowledge_id": knowledge_id,
            "provenance": provenance,
            "original_proposal": original_proposal,
            "corrected_candidate_id": candidate.get("id"),
            "mechanism": candidate.get("mechanism", "unknown"),
            "target": candidate.get("target"),
            "target_object": target_object,
            "fields": candidate.get("fields") or [],
            "evidence_ids": candidate.get("evidence") or [],
            "rationale": rationale,
            **(extra or {}),
        }
        row = OperatorCorrectionRow(
            id=resolved_id,
            incident_id=incident_id,
            actor=actor,
            data=data,
            corrected_at=corrected_at,
        )
        session.add(row)
        return {"id": resolved_id, "incident_id": incident_id, "actor": actor, **data}

    async def persist_knowledge_entry(
        self,
        session: Any,
        knowledge: OperationalKnowledge,
        occurred_at: datetime,
        *,
        correlation_id: str,
    ) -> dict[str, Any] | None:
        """Persist knowledge idempotently; supersedes prior eligible entries with the same key."""
        existing = await session.scalar(
            select(OperationalKnowledgeRow).where(
                OperationalKnowledgeRow.source_correction_id == knowledge.source_correction_id,
                OperationalKnowledgeRow.version == knowledge.version,
            )
        )
        if existing is not None:
            return asdict(_to_knowledge(existing))

        supersedes_id = knowledge.supersedes_id
        if knowledge.eligibility == "ELIGIBLE":
            prior_rows = list(
                (
                    await session.scalars(
                        select(OperationalKnowledgeRow)
                        .where(
                            OperationalKnowledgeRow.knowledge_key == knowledge.knowledge_key,
                            OperationalKnowledgeRow.eligibility == "ELIGIBLE",
                        )
                        .with_for_update()
                    )
                ).all()
            )
            for prev in prior_rows:
                prev.eligibility = "SUPERSEDED"
                prev.last_validated_at = occurred_at
                supersedes_id = supersedes_id or prev.id
                SqlReliabilityStore._event(
                    session,
                    prev.id,
                    prev.version + 1,
                    "operational_knowledge_superseded",
                    occurred_at,
                    {"superseded_by": knowledge.id, "knowledge_key": prev.knowledge_key},
                    correlation_id,
                )

        row = OperationalKnowledgeRow(
            id=knowledge.id,
            knowledge_key=knowledge.knowledge_key,
            version=knowledge.version,
            knowledge_kind=knowledge.knowledge_kind,
            source_incident_id=knowledge.source_incident_id,
            source_investigation_id=knowledge.source_investigation_id,
            source_correction_id=knowledge.source_correction_id,
            mechanism=knowledge.mechanism,
            resource_kind=knowledge.resource_kind,
            eligibility=knowledge.eligibility,
            supersedes_id=supersedes_id,
            provenance=knowledge.provenance,
            created_at=occurred_at,
            last_validated_at=occurred_at,
            data={
                "field_paths": list(knowledge.field_paths),
                "response_flags": list(knowledge.response_flags),
                "reporter_direction": knowledge.reporter_direction,
                "dependency_relationship": knowledge.dependency_relationship,
                "metric_patterns": list(knowledge.metric_patterns),
                "log_patterns": list(knowledge.log_patterns),
                "trace_patterns": list(knowledge.trace_patterns),
                "change_sources": list(knowledge.change_sources),
                "expected_effect": knowledge.expected_effect,
                "known_counter_evidence": list(knowledge.known_counter_evidence),
                "applicability_conditions": list(knowledge.applicability_conditions),
                "limitations": list(knowledge.limitations),
                "source_evidence_ids": list(knowledge.source_evidence_ids),
                "service_context": knowledge.service_context,
                "advisory_only": True,
            },
        )
        session.add(row)
        SqlReliabilityStore._event(
            session,
            row.id,
            1,
            "operational_knowledge_created",
            occurred_at,
            {
                "knowledge_id": row.id,
                "knowledge_key": row.knowledge_key,
                "knowledge_kind": row.knowledge_kind,
                "mechanism": row.mechanism,
                "eligibility": row.eligibility,
                "source_incident_id": row.source_incident_id,
                "source_correction_id": row.source_correction_id,
                "provenance": row.provenance,
            },
            correlation_id,
        )
        return asdict(_to_knowledge(row))

    async def next_knowledge_version(self, session: Any, knowledge_key: str) -> int:
        latest = await session.scalar(
            select(func.max(OperationalKnowledgeRow.version)).where(
                OperationalKnowledgeRow.knowledge_key == knowledge_key
            )
        )
        return int(latest or 0) + 1

    async def list_corrections(
        self, limit: int = 50, service: str | None = None
    ) -> list[CorrectionRecord]:
        async with self.database.session() as session:
            stmt = select(OperatorCorrectionRow).order_by(OperatorCorrectionRow.corrected_at.desc())
            if service:
                stmt = stmt.where(OperatorCorrectionRow.data["service"].astext == service)
            rows = list((await session.scalars(stmt.limit(limit))).all())
        return [_to_record(row) for row in rows]

    async def list_for_services(
        self, services: tuple[str, ...], limit: int = 25
    ) -> list[CorrectionRecord]:
        if not services:
            return []
        records = await self.list_corrections(limit=100)
        allowed = set(services)
        return [
            item
            for item in records
            if item.service in allowed
            or (
                isinstance(item.target_object, dict)
                and item.target_object.get("service") in allowed
            )
        ][:limit]

    async def list_knowledge(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        eligibility: str | None = None,
        mechanism: str | None = None,
        kind: str | None = None,
    ) -> list[OperationalKnowledge]:
        async with self.database.session() as session:
            stmt = select(OperationalKnowledgeRow).order_by(
                OperationalKnowledgeRow.created_at.desc(), OperationalKnowledgeRow.id
            )
            if eligibility:
                stmt = stmt.where(OperationalKnowledgeRow.eligibility == eligibility)
            if mechanism:
                stmt = stmt.where(OperationalKnowledgeRow.mechanism == mechanism)
            if kind:
                stmt = stmt.where(OperationalKnowledgeRow.knowledge_kind == kind)
            rows = list((await session.scalars(stmt.offset(offset).limit(limit))).all())
        return [_to_knowledge(row) for row in rows]

    async def list_eligible_knowledge(self, limit: int = 100) -> list[OperationalKnowledge]:
        return await self.list_knowledge(limit=limit, eligibility="ELIGIBLE")

    async def get_knowledge(self, identity: str) -> dict[str, Any] | None:
        async with self.database.session() as session:
            row = await session.get(OperationalKnowledgeRow, identity)
            if row is None:
                return None
            versions = list(
                (
                    await session.scalars(
                        select(OperationalKnowledgeRow)
                        .where(OperationalKnowledgeRow.knowledge_key == row.knowledge_key)
                        .order_by(OperationalKnowledgeRow.version.desc())
                    )
                ).all()
            )
            retrievals = list(
                (
                    await session.scalars(
                        select(LearningRetrievalRow)
                        .where(LearningRetrievalRow.knowledge_id == identity)
                        .order_by(LearningRetrievalRow.retrieved_at.desc())
                        .limit(20)
                    )
                ).all()
            )
        return asdict(_to_knowledge(row)) | {
            "versions": [asdict(_to_knowledge(v)) for v in versions],
            "retrievals": [_to_retrieval_dict(r) for r in retrievals],
        }

    async def invalidate_knowledge(
        self,
        identity: str,
        *,
        actor: str,
        rationale: str,
        now: datetime,
    ) -> dict[str, Any]:
        async with self.database.session() as session, session.begin():
            row = await session.get(OperationalKnowledgeRow, identity, with_for_update=True)
            if row is None:
                raise LookupError("Operational knowledge entry unavailable")
            if row.eligibility == "INVALIDATED":
                return asdict(_to_knowledge(row))
            if row.eligibility == "SUPERSEDED":
                raise InvalidTransition("Superseded knowledge cannot be separately invalidated")
            row.eligibility = "INVALIDATED"
            row.last_validated_at = now
            row.data = row.data | {
                "invalidated_by": actor,
                "invalidation_rationale": rationale,
                "invalidated_at": now.isoformat(),
            }
            next_seq = (
                await session.scalar(
                    select(func.max(EventStoreRow.aggregate_version)).where(
                        EventStoreRow.aggregate_id == row.id
                    )
                )
                or 1
            ) + 1
            SqlReliabilityStore._event(
                session,
                row.id,
                int(next_seq),
                "operational_knowledge_invalidated",
                now,
                {"actor": actor, "rationale": rationale, "knowledge_id": row.id},
                row.source_incident_id,
            )
            return asdict(_to_knowledge(row))

    async def record_retrievals(
        self,
        *,
        incident_id: str,
        investigation_id: str,
        matches: tuple[KnowledgeRetrievalMatch, ...],
        ordering_changed: bool,
        trace_id_val: str | None,
        now: datetime,
    ) -> list[dict[str, Any]]:
        if not matches:
            return []
        saved: list[dict[str, Any]] = []
        async with self.database.session() as session, session.begin():
            for match in matches:
                if match.applicability == "contradicted_by_current_evidence":
                    outcome = "rejected_contradiction"
                    event_type = "operational_knowledge_rejected"
                elif match.applicability == "missing_current_evidence":
                    outcome = "rejected_missing_evidence"
                    event_type = "operational_knowledge_rejected"
                elif match.applicability == "negative_caution":
                    outcome = "negative_caution"
                    event_type = "operational_knowledge_retrieved"
                else:
                    outcome = "applied" if match.corroborated_by_current_candidates else "retrieved"
                    event_type = (
                        "operational_knowledge_applied"
                        if outcome == "applied"
                        else "operational_knowledge_retrieved"
                    )
                rid = f"ret-{uuid4().hex}"
                payload = {
                    "knowledge_key": match.knowledge_key,
                    "knowledge_kind": match.knowledge_kind,
                    "mechanism": match.mechanism,
                    "source_incident_id": match.source_incident_id,
                    "applicability": match.applicability,
                    "matching_features": list(match.matching_features),
                    "nonmatching_features": list(match.nonmatching_features),
                    "missing_current_evidence": list(match.missing_current_evidence),
                    "historical_evidence_refs": list(match.historical_evidence_refs),
                    "known_limitations": list(match.known_limitations),
                    "retrieval_reason": match.retrieval_reason,
                    "retrieval_score": match.retrieval_score,
                    "ordering_changed": ordering_changed,
                    "corroborated_by_current_candidates": match.corroborated_by_current_candidates,
                    "rejected_by_current_evidence": match.rejected_by_current_evidence,
                    "provenance": match.provenance,
                    "advisory_only": True,
                }
                row = LearningRetrievalRow(
                    id=rid,
                    incident_id=incident_id,
                    investigation_id=investigation_id,
                    knowledge_id=match.knowledge_id,
                    knowledge_version=match.version,
                    outcome=outcome,
                    retrieved_at=now,
                    trace_id=trace_id_val,
                    data=payload,
                )
                session.add(row)
                SqlReliabilityStore._event(
                    session,
                    rid,
                    1,
                    event_type,
                    now,
                    {
                        "incident_id": incident_id,
                        "investigation_id": investigation_id,
                        "knowledge_id": match.knowledge_id,
                        "knowledge_version": match.version,
                        "outcome": outcome,
                    },
                    incident_id,
                )
                saved.append(_to_retrieval_dict(row))
        return saved

    async def list_retrievals(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        incident_id: str | None = None,
        knowledge_id: str | None = None,
        outcome: str | None = None,
    ) -> list[dict[str, Any]]:
        async with self.database.session() as session:
            stmt = select(LearningRetrievalRow).order_by(
                LearningRetrievalRow.retrieved_at.desc(), LearningRetrievalRow.id
            )
            if incident_id:
                stmt = stmt.where(LearningRetrievalRow.incident_id == incident_id)
            if knowledge_id:
                stmt = stmt.where(LearningRetrievalRow.knowledge_id == knowledge_id)
            if outcome:
                stmt = stmt.where(LearningRetrievalRow.outcome == outcome)
            rows = list((await session.scalars(stmt.offset(offset).limit(limit))).all())
        return [_to_retrieval_dict(row) for row in rows]

    async def save_evaluation(
        self,
        *,
        eval_id: str,
        dataset_version: str,
        dataset_provenance: str,
        now: datetime,
        trace_id_val: str | None,
        summary_data: dict[str, Any],
        cases: list[dict[str, Any]],
    ) -> dict[str, Any]:
        async with self.database.session() as session, session.begin():
            row = LearningEvaluationRow(
                id=eval_id,
                dataset_version=dataset_version,
                dataset_provenance=dataset_provenance,
                status="completed",
                created_at=now,
                completed_at=now,
                trace_id=trace_id_val,
                summary=summary_data,
                cases=cases,
            )
            session.add(row)
            SqlReliabilityStore._event(
                session,
                eval_id,
                1,
                "learning_evaluation_completed",
                now,
                {
                    "dataset_version": dataset_version,
                    "attribution_precision": summary_data.get("attribution_precision"),
                    "ground_truth_cases": summary_data.get("ground_truth_cases"),
                },
                eval_id,
            )
            return _to_eval_dict(row)

    async def list_evaluations(self, limit: int = 20, offset: int = 0) -> list[dict[str, Any]]:
        async with self.database.session() as session:
            rows = list(
                (
                    await session.scalars(
                        select(LearningEvaluationRow)
                        .order_by(
                            LearningEvaluationRow.completed_at.desc(), LearningEvaluationRow.id
                        )
                        .offset(offset)
                        .limit(limit)
                    )
                ).all()
            )
        return [_to_eval_dict(row) for row in rows]

    async def get_evaluation(self, identity: str) -> dict[str, Any] | None:
        async with self.database.session() as session:
            row = await session.get(LearningEvaluationRow, identity)
        return _to_eval_dict(row) if row else None

    async def metrics(self) -> dict[str, Any]:
        async with self.database.session() as session:
            corr_rows = list((await session.scalars(select(OperatorCorrectionRow))).all())
            know_rows = list((await session.scalars(select(OperationalKnowledgeRow))).all())
            ret_rows = list((await session.scalars(select(LearningRetrievalRow))).all())
            eval_rows = list((await session.scalars(select(LearningEvaluationRow))).all())
        return {
            "corrections_recorded": len(corr_rows),
            "corrections_validated": sum(
                1
                for r in corr_rows
                if (r.data or {}).get("eligibility") in {"ELIGIBLE", "INELIGIBLE", "NEEDS_REVIEW"}
            ),
            "knowledge_eligible": sum(1 for k in know_rows if k.eligibility == "ELIGIBLE"),
            "knowledge_ineligible": sum(1 for k in know_rows if k.eligibility == "INELIGIBLE"),
            "knowledge_superseded": sum(1 for k in know_rows if k.eligibility == "SUPERSEDED"),
            "knowledge_invalidated": sum(1 for k in know_rows if k.eligibility == "INVALIDATED"),
            "knowledge_retrievals": len(ret_rows),
            "knowledge_applied": sum(1 for r in ret_rows if r.outcome == "applied"),
            "knowledge_rejected_contradiction": sum(
                1 for r in ret_rows if r.outcome == "rejected_contradiction"
            ),
            "knowledge_rejected_missing_evidence": sum(
                1 for r in ret_rows if r.outcome == "rejected_missing_evidence"
            ),
            "evaluations_completed": len(eval_rows),
        }

    async def summary(self) -> CalibrationSummary:
        async with self.database.session() as session:
            inv_rows = list(
                (
                    await session.scalars(
                        select(InvestigationRow)
                        .order_by(InvestigationRow.created_at.desc())
                        .limit(200)
                    )
                ).all()
            )
            corr_rows = list(
                (
                    await session.scalars(
                        select(OperatorCorrectionRow)
                        .order_by(OperatorCorrectionRow.corrected_at.desc())
                        .limit(200)
                    )
                ).all()
            )
            know_rows = list(
                (
                    await session.scalars(
                        select(OperationalKnowledgeRow)
                        .order_by(OperationalKnowledgeRow.created_at.desc())
                        .limit(200)
                    )
                ).all()
            )
            ret_rows = list(
                (
                    await session.scalars(
                        select(LearningRetrievalRow)
                        .order_by(LearningRetrievalRow.retrieved_at.desc())
                        .limit(200)
                    )
                ).all()
            )
            latest_eval_row = await session.scalar(
                select(LearningEvaluationRow)
                .order_by(LearningEvaluationRow.completed_at.desc())
                .limit(1)
            )
        investigations = [row.data | {"status": row.status} for row in inv_rows]
        corrections = [_to_record(row) for row in corr_rows]
        knowledge_entries = [_to_knowledge(row) for row in know_rows]
        retrievals = [_to_retrieval_dict(row) for row in ret_rows]
        latest_eval = _to_eval_dict(latest_eval_row) if latest_eval_row else None
        return compute_calibration_summary(
            investigations,
            corrections,
            knowledge_entries=knowledge_entries,
            retrievals=retrievals,
            latest_evaluation=latest_eval,
        )

    async def record_feedback_event(
        self,
        session: Any,
        *,
        correction_id: str,
        decision_label: str,
        eligibility_status: str,
        reasons: tuple[str, ...],
        incident_id: str,
        investigation_id: str,
        original_proposal: str | None,
        occurred_at: datetime,
    ) -> None:
        SqlReliabilityStore._event(
            session,
            correction_id,
            1,
            "human_feedback_recorded",
            occurred_at,
            {
                "decision": decision_label,
                "eligibility": eligibility_status,
                "reasons": list(reasons),
                "incident_id": incident_id,
                "investigation_id": investigation_id,
                "original_proposal": original_proposal,
            },
            incident_id,
        )

    async def incident_artifacts(self, incident_id: str) -> dict[str, Any]:
        from prohori.adapters.persistence.remediation import RemediationSagaRow
        from prohori.adapters.persistence.safety import SafetyProposalRow

        async with self.database.session() as session:
            inv_row = await session.scalar(
                select(InvestigationRow).where(InvestigationRow.incident_id == incident_id)
            )
            safety_row = await session.scalar(
                select(SafetyProposalRow)
                .where(SafetyProposalRow.incident_id == incident_id)
                .order_by(SafetyProposalRow.id.desc())
                .limit(1)
            )
            saga_row = None
            if safety_row is not None:
                saga_row = await session.scalar(
                    select(RemediationSagaRow).where(
                        RemediationSagaRow.proposal_id == safety_row.id
                    )
                )
            created_rows = list(
                (
                    await session.scalars(
                        select(OperationalKnowledgeRow)
                        .where(OperationalKnowledgeRow.source_incident_id == incident_id)
                        .order_by(OperationalKnowledgeRow.created_at.desc())
                    )
                ).all()
            )
        return {
            "investigation": (
                inv_row.data
                | {"id": inv_row.id, "status": inv_row.status, "version": inv_row.version}
                if inv_row
                else None
            ),
            "safety": (
                {"id": safety_row.id, "status": safety_row.status, **safety_row.data}
                if safety_row
                else None
            ),
            "saga": (
                {"id": saga_row.id, "status": saga_row.status, **saga_row.data}
                if saga_row
                else None
            ),
            "created_knowledge": [asdict(_to_knowledge(r)) for r in created_rows],
        }

    async def summary_dict(self) -> dict[str, Any]:
        return asdict(await self.summary())
