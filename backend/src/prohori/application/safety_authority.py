from dataclasses import asdict
from datetime import datetime, timedelta
from typing import Protocol

from prohori.application.agent.tools import (
    ToolRefusal,
    eligible_candidate,
    fingerprint,
    scoped_signals,
    validate_claim,
)
from prohori.domain.safety.authorization import (
    AuthorizedRemediation,
    Outcome,
    SafetyInput,
    evaluate,
)

POLICY = "safety-v1"


class TargetState(Protocol):
    async def read(self, target: dict) -> dict | None: ...


def resolve(report: dict, incident: dict) -> dict:
    review = next(
        (
            entry
            for entry in reversed(report.get("reviews", []))
            if entry.get("action") in {"confirm", "correct"}
        ),
        None,
    )
    if (
        report.get("incident_id") != incident["id"]
        or report.get("status") not in {"confirmed", "corrected"}
        or incident["status"] != "ATTRIBUTED"
        or not review
    ):
        raise ToolRefusal("confirmed_attribution_required")
    candidate = eligible_candidate(report, review["candidate_id"])
    if not candidate:
        raise ToolRefusal("eligible_candidate_required")
    claim = validate_claim(
        report, candidate["id"], candidate["evidence"], set(scoped_signals(report))
    )
    if not claim["object"]:
        raise ToolRefusal("configuration_target_required")
    return claim


def adjudicate(
    data: dict,
    *,
    snapshot: dict | None,
    now: datetime,
    controls: dict,
    fresh: bool,
    conflict: bool,
    evidence: bool,
    recency: timedelta,
    snapshot_age: timedelta,
) -> dict:
    proposal = data["proposal"]
    approval = data.get("approval")
    expires = datetime.fromisoformat(proposal["expires_at"])
    valid = bool(
        approval
        and approval["status"] == "approved"
        and approval["digest"] == proposal["digest"]
        and now < datetime.fromisoformat(approval["expires_at"])
    )
    guards = evaluate(
        SafetyInput(
            evidence,
            proposal["action"],
            proposal["target"],
            proposal["fields"],
            snapshot,
            proposal["revision"],
            fresh and controls["version"] == proposal["control_version"],
            conflict,
            controls["autonomy"],
            controls["stopped"],
            valid,
            now,
            recency,
            snapshot_age,
        )
    )
    outcomes = {guard.outcome for guard in guards}
    if now >= expires:
        status = "expired"
    elif Outcome.BLOCK in outcomes:
        status = "blocked"
    elif Outcome.UNKNOWN in outcomes:
        status = "indeterminate"
    elif Outcome.REVIEW in outcomes:
        status = "needs_review"
    else:
        status = "authorized"
    result = {
        "status": status,
        "policy_version": POLICY,
        "evaluated_at": now.isoformat(),
        "guards": [asdict(guard) for guard in guards],
        "risk": "elevated" if status in {"needs_review", "authorized"} else "unresolved",
        "risk_factors": [guard.reason for guard in guards if guard.outcome != Outcome.PASS],
        "evidence_ids": proposal["evidence_ids"],
        "digest": proposal["digest"],
        "authorization": None,
    }
    if status == "authorized":
        result["authorization"] = asdict(
            AuthorizedRemediation(
                proposal["id"],
                proposal["digest"],
                proposal["incident_id"],
                proposal["incident_version"],
                POLICY,
                proposal["control_version"],
                proposal["revision"],
                proposal["target"],
                proposal["fields"],
                approval["id"],
                min(expires, datetime.fromisoformat(approval["expires_at"])).isoformat(),
                proposal["digest"],
                "Reevaluate the original symptom and confirm the causal field change",
                "Retain and restore the pre-action revision if needed",
                proposal["provenance"],
            )
        )
    return result


def proposal_digest(proposal: dict) -> str:
    return fingerprint({key: value for key, value in proposal.items() if key != "digest"})
