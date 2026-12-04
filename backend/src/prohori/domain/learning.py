"""Pure domain models and advisory matching for the Learn stage (R14)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class CorrectionRecord:
    id: str
    incident_id: str
    service: str
    actor: str
    corrected_at: str
    original_proposal: str | None
    corrected_candidate_id: str | None
    mechanism: str
    target_object: dict[str, Any] | None
    fields: tuple[dict[str, Any], ...]
    evidence_ids: tuple[str, ...]
    rationale: str


@dataclass(frozen=True, slots=True)
class LearningAdvisory:
    correction_id: str
    incident_id: str
    service: str
    mechanism: str
    target_object: dict[str, Any] | None
    corroborated_by_current_candidates: bool
    advisory: bool
    note: str
    corrected_at: str


@dataclass(frozen=True, slots=True)
class CalibrationSummary:
    total_investigations: int
    reviewed_count: int
    confirmed_count: int
    corrected_count: int
    rejected_count: int
    abstained_count: int
    evidence_path_complete_count: int
    evidence_path_completeness_rate: float | None
    correction_records_count: int
    advisories_retrieved_count: int
    model_retraining: bool
    note: str


def match_prior_corrections(
    services: tuple[str, ...],
    candidates: tuple[Any, ...] | list[dict[str, Any]],
    prior_corrections: tuple[CorrectionRecord, ...] | list[CorrectionRecord],
) -> tuple[LearningAdvisory, ...]:
    """Match prior human corrections by exact service or target as non-binding advisories."""
    service_set = set(services)
    candidate_mechanisms: set[str] = set()
    candidate_targets: set[str] = set()
    for item in candidates:
        if isinstance(item, dict):
            mech = item.get("mechanism")
            target = item.get("target")
        else:
            mech = getattr(item, "mechanism", None)
            target = getattr(item, "target", None)
        if mech:
            candidate_mechanisms.add(str(mech))
        if target:
            candidate_targets.add(str(target))

    advisories: list[LearningAdvisory] = []
    for record in prior_corrections:
        obj_service = (
            record.target_object.get("service") if isinstance(record.target_object, dict) else None
        )
        if record.service not in service_set and obj_service not in service_set:
            continue
        corroborated = record.mechanism in candidate_mechanisms and (
            obj_service is None or obj_service in candidate_targets
        )
        note = (
            f"Prior human correction on {record.service} confirmed {record.mechanism}; "
            "corroborated by current candidates (advisory only, revalidated against "
            "current evidence)."
            if corroborated
            else f"Prior human correction on {record.service} recorded {record.mechanism}; "
            "not corroborated by current candidate set (advisory only)."
        )
        advisories.append(
            LearningAdvisory(
                correction_id=record.id,
                incident_id=record.incident_id,
                service=record.service,
                mechanism=record.mechanism,
                target_object=record.target_object,
                corroborated_by_current_candidates=corroborated,
                advisory=True,
                note=note,
                corrected_at=record.corrected_at,
            )
        )
    return tuple(advisories[:10])


def compute_calibration_summary(
    investigations: list[dict[str, Any]],
    corrections: list[CorrectionRecord],
) -> CalibrationSummary:
    """Compute honest review and evidence-path statistics with exact denominators."""
    total = len(investigations)
    reviewed = 0
    confirmed = 0
    corrected = 0
    rejected = 0
    abstained = 0
    evidence_complete = 0
    advisories_retrieved = 0

    for inv in investigations:
        status = inv.get("status")
        if status == "abstained":
            abstained += 1
        reviews = inv.get("reviews") or []
        if reviews:
            reviewed += 1
            last_action = reviews[-1].get("action")
            if last_action == "confirm":
                confirmed += 1
            elif last_action == "correct":
                corrected += 1
            elif last_action == "reject":
                rejected += 1
        signals = inv.get("correlation", {}).get("signals") or []
        kinds = {s.get("kind") for s in signals}
        if {"metric", "log", "trace"} <= kinds:
            evidence_complete += 1
        learning = inv.get("learning") or {}
        if learning.get("retrieved_count", 0) > 0:
            advisories_retrieved += 1

    rate = round(evidence_complete / total, 4) if total > 0 else None
    return CalibrationSummary(
        total_investigations=total,
        reviewed_count=reviewed,
        confirmed_count=confirmed,
        corrected_count=corrected,
        rejected_count=rejected,
        abstained_count=abstained,
        evidence_path_complete_count=evidence_complete,
        evidence_path_completeness_rate=rate,
        correction_records_count=len(corrections),
        advisories_retrieved_count=advisories_retrieved,
        model_retraining=False,
        note=(
            "Advisory correction history only; deterministic safety and evidence validation "
            "remain authoritative. No model retraining is claimed."
        ),
    )
