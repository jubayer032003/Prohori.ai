from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Any


class Outcome(StrEnum):
    PASS = "pass"
    BLOCK = "block"
    REVIEW = "require_review"
    UNKNOWN = "indeterminate"


@dataclass(frozen=True, slots=True)
class GuardResult:
    id: str
    outcome: Outcome
    reason: str


@dataclass(frozen=True, slots=True)
class SafetyInput:
    evidence: bool
    action: str
    target: dict
    fields: list[dict]
    snapshot: dict | None
    revision: str | None
    fresh: bool
    conflict: bool
    autonomy: str
    stopped: bool
    approval: bool
    now: datetime
    human_recency: timedelta
    snapshot_age: timedelta


@dataclass(frozen=True, slots=True)
class AuthorizedRemediation:
    proposal_id: str
    action_digest: str
    incident_id: str
    incident_version: int
    policy_version: str
    control_version: int
    revision: str
    target: dict
    fields: list[dict]
    approval_id: str
    expires_at: str
    idempotency_key: str
    verification: str
    compensation: str
    provenance: str


def identity_valid(request: SafetyInput) -> bool:
    allowed = {
        ("spec", "trafficPolicy", "connectionPool", "tcp", "maxConnections"),
        ("spec", "trafficPolicy", "connectionPool", "http", "http1MaxPendingRequests"),
    }
    if request.target.get("kind") != "DestinationRule" or not all(
        isinstance(request.target.get(key), str) and request.target[key]
        for key in ("namespace", "name", "service")
    ):
        return False
    return bool(request.fields) and all(
        tuple(field["path"]) in allowed
        and field["operation"] == "modified"
        and all(
            type(field[key]) is int and 0 <= field[key] <= 2**32 - 1 for key in ("before", "after")
        )
        for field in request.fields
    )


def evaluate(request: SafetyInput) -> tuple[GuardResult, ...]:
    snapshot = request.snapshot or {}

    def guard(identity: str, condition: Any, reason: str, failure: Outcome = Outcome.BLOCK):
        return GuardResult(
            identity, Outcome.PASS if condition else failure, "verified" if condition else reason
        )

    def state(identity: str, condition: bool, reason: str):
        return guard(
            identity, condition, reason, Outcome.UNKNOWN if not snapshot else Outcome.BLOCK
        )

    updated = snapshot.get("observed_at")
    changed = snapshot.get("changed_at")
    recency_known = snapshot.get("actor_type") in {"human", "automation"} and changed is not None
    recent = (
        recency_known
        and snapshot["actor_type"] == "human"
        and request.now - changed < request.human_recency
    )
    protected = snapshot.get("emergency")
    if snapshot.get("emergency_record") or "EMERGENCY-" in snapshot.get("change_message", ""):
        protected = True
    fields = snapshot.get("fields", {})
    matches = bool(
        snapshot
        and snapshot.get("revision")
        and snapshot.get("target") == request.target
        and all(fields.get(".".join(item["path"])) == item["after"] for item in request.fields)
    )
    current = bool(
        updated and updated <= request.now and request.now - updated <= request.snapshot_age
    )
    return (
        guard(
            "evidence_integrity",
            request.evidence,
            "Current confirmed attribution and linked evidence required",
        ),
        guard(
            "action_allowlist",
            request.action == "restore_prior_fields",
            "Action is outside the allowlist",
        ),
        guard("exact_identity", identity_valid(request), "Unsupported object or field identity"),
        state(
            "freshness",
            current
            and matches
            and request.fresh
            and (request.revision is None or request.revision == snapshot.get("revision")),
            "Current revision, values or authoritative observation cannot be verified",
        ),
        state(
            "compensation", matches, "The current field values cannot be verified for compensation"
        ),
        guard(
            "human_recency",
            recency_known and changed <= request.now and not recent,
            "Human change is less than 30 minutes old or actor history is unverified",
            Outcome.REVIEW if recent else Outcome.UNKNOWN,
        ),
        guard(
            "emergency",
            protected is False,
            "Emergency protection is active or unverified",
            Outcome.BLOCK if protected else Outcome.UNKNOWN,
        ),
        guard(
            "self_heal_ownership",
            snapshot.get("owner") == "gitops"
            and snapshot.get("source") == "git"
            and snapshot.get("drift") is False,
            "Verified Git ownership with no reconciliation conflict required",
            Outcome.BLOCK if snapshot.get("owner") else Outcome.UNKNOWN,
        ),
        guard(
            "sync_window",
            snapshot.get("sync_allowed") is True and snapshot.get("reconciling") is False,
            "Synchronization window or reconciliation is unavailable",
        ),
        guard("idempotency", not request.conflict, "Another active proposal owns this target"),
        guard(
            "blast_radius",
            bool(snapshot.get("scope"))
            and set(snapshot["scope"]) == {request.target.get("service")},
            "Action scope is unknown or extends beyond one verified service",
            Outcome.UNKNOWN,
        ),
        guard(
            "autonomy",
            not request.stopped and request.autonomy in {"L2", "L3"},
            "Operational authorization requires L2 or L3 and an inactive stop",
        ),
        guard(
            "approval",
            request.approval,
            "Named operator must approve the exact digested proposal",
            Outcome.REVIEW,
        ),
    )
