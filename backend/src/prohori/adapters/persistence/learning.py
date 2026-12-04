"""PostgreSQL persistence for operator attribution corrections and Learn advisories."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import select

from prohori.adapters.persistence.database import Database
from prohori.adapters.persistence.models import InvestigationRow, OperatorCorrectionRow
from prohori.domain.learning import (
    CalibrationSummary,
    CorrectionRecord,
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
    )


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
    ) -> dict[str, Any]:
        identity = f"corr-{uuid4().hex}"
        data = {
            "service": service,
            "original_proposal": original_proposal,
            "corrected_candidate_id": candidate.get("id"),
            "mechanism": candidate.get("mechanism", "unknown"),
            "target": candidate.get("target"),
            "target_object": target_object,
            "fields": candidate.get("fields") or [],
            "evidence_ids": candidate.get("evidence") or [],
            "rationale": rationale,
        }
        row = OperatorCorrectionRow(
            id=identity,
            incident_id=incident_id,
            actor=actor,
            data=data,
            corrected_at=corrected_at,
        )
        session.add(row)
        return {"id": identity, "incident_id": incident_id, "actor": actor, **data}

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
        investigations = [row.data | {"status": row.status} for row in inv_rows]
        corrections = [_to_record(row) for row in corr_rows]
        return compute_calibration_summary(investigations, corrections)

    async def summary_dict(self) -> dict[str, Any]:
        return asdict(await self.summary())
