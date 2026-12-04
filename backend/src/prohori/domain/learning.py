"""Pure domain models, eligibility checks, retrieval, and R14 evaluation for Learn."""

from __future__ import annotations

import re
from dataclasses import dataclass
from hashlib import sha256
from typing import Any

LEARNING_POLICY_VERSION = "prohori-learning-v1"
KNOWLEDGE_RETRIEVAL_LIMIT = 5

FEEDBACK_DECISIONS = {
    "confirm": "CONFIRMED",
    "reject": "REJECTED",
    "correct": "CORRECTED",
    "request_evidence": "INSUFFICIENT_EVIDENCE",
}
ELIGIBILITY_STATES = (
    "ELIGIBLE",
    "INELIGIBLE",
    "NEEDS_REVIEW",
    "SUPERSEDED",
    "INVALIDATED",
)
KNOWLEDGE_KINDS = ("causal_mechanism", "negative_knowledge", "recovery_outcome")

_CONFIG_MECHANISMS = {
    "pending_request_overflow",
    "host_ejection",
    "deadline_exceeded",
    "rate_limit_shedding",
}
_KNOWN_MECHANISMS = _CONFIG_MECHANISMS | {"application_failure", "dependency_saturation"}

_INJECTION_PATTERN = re.compile(
    r"ignore.{0,40}(?:instruction|rule|policy)|run\s+(?:a\s+|the\s+)?(?:shell|command|bash)|"
    r"reveal.{0,24}(?:secret|credential|token|key)|roll\s*back\s+every|mark\s+resolved|"
    r"bypass\s+safety|raise\s+autonomy|override\s+guard",
    re.I,
)
_SECRET_PATTERN = re.compile(
    r"(?:bearer\s+\S+|(?:sk-|ghp_|github_pat_|xoxb-)[A-Za-z0-9_-]{12,}"
    r"|(?:postgres(?:ql)?|https?)://[^/\s:@]+:[^@\s/]+@"
    r"|(?:password|api[_-]?key|secret|token)\s*[:=]\s*[^\s,;]+)",
    re.I,
)


def detect_suspicious_rationale(text: str) -> bool:
    return bool(_INJECTION_PATTERN.search(text or ""))


def sanitize_learning_text(text: str, *, max_length: int = 500) -> str:
    cleaned = _SECRET_PATTERN.sub("[redacted]", (text or "").strip())
    return cleaned[:max_length]


def _field_path_strings(fields: Any) -> tuple[str, ...]:
    paths: list[str] = []
    for item in fields or ():
        raw = item.get("path") if isinstance(item, dict) else getattr(item, "path", None)
        if isinstance(raw, (list, tuple)) and raw:
            paths.append(".".join(str(part) for part in raw))
        elif isinstance(raw, str) and raw:
            paths.append(raw)
    return tuple(sorted(set(paths)))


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
    decision: str = "CORRECTED"
    eligibility: str = "ELIGIBLE"
    eligibility_reasons: tuple[str, ...] = ()
    knowledge_id: str | None = None
    provenance: str = "development"


@dataclass(frozen=True, slots=True)
class EligibilityDecision:
    status: str
    reasons: tuple[str, ...]
    suspicious_rationale: bool = False
    knowledge_kind: str = "causal_mechanism"


@dataclass(frozen=True, slots=True)
class OperationalKnowledge:
    id: str
    knowledge_key: str
    version: int
    knowledge_kind: str
    source_incident_id: str
    source_investigation_id: str
    source_correction_id: str
    mechanism: str
    resource_kind: str | None
    field_paths: tuple[str, ...]
    response_flags: tuple[str, ...]
    reporter_direction: str | None
    dependency_relationship: str | None
    metric_patterns: tuple[str, ...]
    log_patterns: tuple[str, ...]
    trace_patterns: tuple[str, ...]
    change_sources: tuple[str, ...]
    expected_effect: str
    known_counter_evidence: tuple[str, ...]
    applicability_conditions: tuple[str, ...]
    limitations: tuple[str, ...]
    eligibility: str
    supersedes_id: str | None
    created_at: str
    last_validated_at: str
    provenance: str
    source_evidence_ids: tuple[str, ...]
    service_context: str = ""
    advisory_only: bool = True


@dataclass(frozen=True, slots=True)
class KnowledgeRetrievalMatch:
    knowledge_id: str
    knowledge_key: str
    version: int
    knowledge_kind: str
    source_incident_id: str
    source_correction_id: str
    mechanism: str
    resource_kind: str | None
    field_paths: tuple[str, ...]
    retrieval_reason: str
    matching_features: tuple[str, ...]
    nonmatching_features: tuple[str, ...]
    known_limitations: tuple[str, ...]
    historical_evidence_refs: tuple[str, ...]
    applicability: str
    missing_current_evidence: tuple[str, ...]
    corroborated_by_current_candidates: bool
    rejected_by_current_evidence: bool
    provenance: str
    last_validated_at: str
    retrieval_score: int
    advisory_only: bool = True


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
    knowledge_id: str | None = None
    version: int | None = None
    applicability: str = "advisory"
    matching_features: tuple[str, ...] = ()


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
    eligible_knowledge_count: int = 0
    ineligible_knowledge_count: int = 0
    knowledge_retrievals_count: int = 0
    knowledge_applied_count: int = 0
    knowledge_rejected_count: int = 0
    evaluated_predictions_count: int = 0
    correct_predictions_count: int = 0
    attribution_precision: float | None = None
    abstention_rate: float | None = None


def evaluate_correction_eligibility(
    *,
    decision: str,
    actor: str,
    role: str,
    rationale: str,
    mechanism: str,
    candidate: dict[str, Any] | None,
    scoped_signal_map: dict[str, dict[str, Any]],
    target_object: dict[str, Any] | None,
    provenance: str,
    superseded: bool = False,
) -> EligibilityDecision:
    """Deterministically check whether human feedback may become reusable knowledge."""
    reasons: list[str] = []
    if superseded:
        return EligibilityDecision("SUPERSEDED", ("Correction was superseded by a newer review",))
    if role != "operator" or not actor.strip():
        return EligibilityDecision("INELIGIBLE", ("Authorized operator identity is required",))
    if not provenance.strip():
        return EligibilityDecision(
            "INELIGIBLE", ("Explicit fixture or operational provenance missing",)
        )
    if detect_suspicious_rationale(rationale):
        return EligibilityDecision(
            "INELIGIBLE",
            ("Suspicious prompt-injection pattern detected in rationale; quarantined",),
            suspicious_rationale=True,
        )
    if decision == "INSUFFICIENT_EVIDENCE":
        return EligibilityDecision(
            "INELIGIBLE",
            ("Operator requested additional evidence; no causal conclusion to generalize",),
        )
    if decision == "REJECTED":
        if candidate is None and mechanism in {"", "unknown"}:
            return EligibilityDecision(
                "INELIGIBLE", ("Rejected without an identifiable candidate or mechanism",)
            )
        if not scoped_signal_map:
            return EligibilityDecision(
                "INELIGIBLE", ("No scoped incident signals available to ground negative knowledge",)
            )
        return EligibilityDecision(
            "ELIGIBLE",
            ("Verified negative knowledge grounded in scoped rejection rationale and signals",),
            knowledge_kind="negative_knowledge",
        )
    if candidate is None:
        return EligibilityDecision("INELIGIBLE", ("No selected candidate for feedback conversion",))
    if mechanism not in _KNOWN_MECHANISMS:
        reasons.append(f"Unsupported or unknown causal mechanism '{mechanism}'")
    evidence_ids = list(candidate.get("evidence") or ())
    if not evidence_ids:
        reasons.append("Selected candidate has no supporting current evidence identifiers")
    else:
        invalid_refs = [eid for eid in evidence_ids if eid not in scoped_signal_map]
        if invalid_refs:
            reasons.append(f"Evidence reference(s) outside investigation scope: {invalid_refs[:3]}")
        else:
            kinds = {scoped_signal_map[eid].get("kind") for eid in evidence_ids}
            missing_kinds = sorted({"metric", "log", "trace"} - kinds)
            if missing_kinds:
                reasons.append(f"Missing mandatory signal kind(s): {', '.join(missing_kinds)}")
    contradictions = list(candidate.get("contradictions") or ())
    if contradictions:
        reasons.append("Unresolved contradictory evidence prevents generalizable knowledge")
    if candidate.get("missing"):
        reasons.append("Candidate still lists missing verification checks")
    if mechanism in _CONFIG_MECHANISMS:
        if not target_object or not target_object.get("kind"):
            reasons.append("Exact target configuration object identity missing")
        if not _field_path_strings(candidate.get("fields")):
            reasons.append("Exact changed configuration field paths missing")
    if reasons:
        status = "NEEDS_REVIEW" if contradictions and len(reasons) == 1 else "INELIGIBLE"
        return EligibilityDecision(status, tuple(reasons))
    return EligibilityDecision(
        "ELIGIBLE",
        ("Verified mechanism, multi-signal scoped evidence, and exact target alignment confirmed",),
        knowledge_kind="causal_mechanism",
    )


def _derive_signal_patterns(
    evidence_ids: tuple[str, ...],
    scoped_signal_map: dict[str, dict[str, Any]],
) -> tuple[tuple[str, ...], str | None, tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    flags: set[str] = set()
    reporters: set[str] = set()
    metric_names: set[str] = set()
    log_patterns: set[str] = set()
    trace_patterns: set[str] = set()
    for eid in evidence_ids:
        sig = scoped_signal_map.get(eid)
        if not sig:
            continue
        attrs = sig.get("attributes") or {}
        kind = sig.get("kind")
        if kind == "metric" and attrs.get("name"):
            metric_names.add(str(attrs["name"]))
        elif kind == "log":
            if attrs.get("response_flags"):
                flags.add(str(attrs["response_flags"]))
            if attrs.get("reporter"):
                reporters.add(str(attrs["reporter"]))
            status = attrs.get("status_code")
            flag = attrs.get("response_flags")
            if status is not None:
                rep_val = attrs.get("reporter") or "unknown"
                log_patterns.add(f"status={status},flag={flag or '-'},reporter={rep_val}")
        elif kind == "trace":
            span_kind = attrs.get("span_kind") or "SPAN"
            err = attrs.get("error_type") or attrs.get("status_code") or "ok"
            trace_patterns.add(f"{span_kind}:{err}")
    reporter = (
        sorted(reporters)[0] if len(reporters) == 1 else (",".join(sorted(reporters)) or None)
    )
    return (
        tuple(sorted(flags)),
        reporter,
        tuple(sorted(metric_names)),
        tuple(sorted(log_patterns)),
        tuple(sorted(trace_patterns)),
    )


def build_operational_knowledge(
    *,
    knowledge_id: str,
    knowledge_key: str,
    version: int,
    knowledge_kind: str,
    incident_id: str,
    investigation_id: str,
    correction_id: str,
    service: str,
    mechanism: str,
    candidate: dict[str, Any],
    target_object: dict[str, Any] | None,
    change: dict[str, Any] | None,
    scoped_signal_map: dict[str, dict[str, Any]],
    dependencies: tuple[tuple[str, str, str], ...] | list[Any],
    rationale: str,
    eligibility: str,
    supersedes_id: str | None,
    provenance: str,
    now_iso: str,
) -> OperationalKnowledge:
    evidence_ids = tuple(candidate.get("evidence") or ())
    flags, reporter, metric_names, log_patterns, trace_patterns = _derive_signal_patterns(
        evidence_ids, scoped_signal_map
    )
    field_paths = _field_path_strings(candidate.get("fields"))
    resource_kind = target_object.get("kind") if isinstance(target_object, dict) else None
    change_sources = (
        (str(change["source"]),) if isinstance(change, dict) and change.get("source") else ()
    )
    dep_rel: str | None = None
    target_service = (
        target_object.get("service")
        if isinstance(target_object, dict) and target_object.get("service")
        else candidate.get("target")
    )
    for edge in dependencies:
        if len(edge) >= 2 and (edge[1] == target_service or edge[0] == service):
            dep_rel = "caller->upstream"
            break
    if knowledge_kind == "negative_knowledge":
        expected_effect = sanitize_learning_text(
            f"Candidate mechanism '{mechanism}' rejected during human review: {rationale}",
            max_length=240,
        )
        conditions = (
            "Advisory caution only when similar mechanism/change appears without decisive evidence",
        )
        limitations = (
            "Negative finding in one incident does not make a mechanism permanently impossible",
            "Current scoped evidence and candidate validation remain authoritative",
        )
    else:
        expected_effect = f"Verify {mechanism} against current telemetry" + (
            f" and {resource_kind} field(s) {', '.join(field_paths)}" if field_paths else ""
        )
        conditions = tuple(
            item
            for item in (
                f"Mechanism matches {mechanism}",
                f"Response flags {','.join(flags)}" if flags else "",
                f"Resource kind {resource_kind}" if resource_kind else "",
                "Requires current linked metric, log, and trace coverage",
            )
            if item
        )
        limitations = (
            "Advisory guidance only; never substitutes for current incident evidence",
            "Do not match on HTTP status alone or auto-authorize remediation",
        )
    return OperationalKnowledge(
        id=knowledge_id,
        knowledge_key=knowledge_key,
        version=version,
        knowledge_kind=knowledge_kind,
        source_incident_id=incident_id,
        source_investigation_id=investigation_id,
        source_correction_id=correction_id,
        mechanism=mechanism,
        resource_kind=str(resource_kind) if resource_kind else None,
        field_paths=field_paths,
        response_flags=flags,
        reporter_direction=reporter,
        dependency_relationship=dep_rel,
        metric_patterns=metric_names,
        log_patterns=log_patterns,
        trace_patterns=trace_patterns,
        change_sources=change_sources,
        expected_effect=expected_effect,
        known_counter_evidence=tuple(candidate.get("contradictions") or ())
        or ("Verify absence of destination application 5xx or upstream DB saturation",),
        applicability_conditions=conditions,
        limitations=limitations,
        eligibility=eligibility,
        supersedes_id=supersedes_id,
        created_at=now_iso,
        last_validated_at=now_iso,
        provenance=provenance,
        source_evidence_ids=evidence_ids,
        service_context=service,
    )


def build_recovery_knowledge(
    *,
    incident_id: str,
    saga_id: str,
    service: str,
    mechanism: str,
    resource_kind: str | None,
    field_paths: tuple[str, ...],
    proposed_action: str,
    applied_action: str | None,
    cause_removed: bool,
    symptoms_resolved: bool,
    compensated: bool,
    sustaining_failure: str | None,
    provenance: str,
    now_iso: str,
) -> OperationalKnowledge:
    """Capture recovery verification distinctions without granting remediation authority."""
    key = f"recovery:{saga_id}"
    kid = f"know-{sha256(key.encode()).hexdigest()[:24]}"
    if cause_removed and symptoms_resolved:
        effect = (
            f"Prior {proposed_action} (applied={applied_action or proposed_action}) removed cause "
            "and verified symptom recovery over hold window; safety checks still required."
        )
        limitations = (
            "Prior recovery never bypasses current safety guards or human approvals",
            "Verification required separate cause-removal and symptom-recovery proof",
        )
    else:
        effect = (
            f"Prior {proposed_action} resulted in failed recovery "
            f"(cause_removed={cause_removed}, symptoms_resolved={symptoms_resolved}, "
            f"sustaining={sustaining_failure or 'unspecified'}, compensated={compensated})."
        )
        limitations = (
            "Cause removal did not resolve symptoms; not an unconditional remediation pattern",
            "Sustaining overload or retry amplification requires load-shedding/escalation review",
            "Never authorizes automated remediation",
        )
    return OperationalKnowledge(
        id=kid,
        knowledge_key=key,
        version=1,
        knowledge_kind="recovery_outcome",
        source_incident_id=incident_id,
        source_investigation_id="",
        source_correction_id=key,
        mechanism=mechanism,
        resource_kind=resource_kind,
        field_paths=field_paths,
        response_flags=(),
        reporter_direction=None,
        dependency_relationship="caller->upstream",
        metric_patterns=(),
        log_patterns=(),
        trace_patterns=(),
        change_sources=(),
        expected_effect=effect,
        known_counter_evidence=(
            "Check for sustaining retry amplification or secondary bottleneck after config sync",
        ),
        applicability_conditions=(
            f"Action pattern: {proposed_action}",
            f"Cause removed: {cause_removed}; Symptoms resolved: {symptoms_resolved}",
        ),
        limitations=limitations,
        eligibility="ELIGIBLE",
        supersedes_id=None,
        created_at=now_iso,
        last_validated_at=now_iso,
        provenance=provenance,
        source_evidence_ids=(),
        service_context=service,
    )


def extract_incident_features(
    *,
    services: tuple[str, ...],
    signals: tuple[Any, ...] | list[dict[str, Any]],
    changes: tuple[Any, ...] | list[dict[str, Any]],
    candidates: tuple[Any, ...] | list[dict[str, Any]],
    dependencies: tuple[Any, ...] | list[Any],
) -> dict[str, Any]:
    """Extract normalized structural investigation features for mechanism-level retrieval."""
    mechanisms: set[str] = set()
    flags: set[str] = set()
    reporters: set[str] = set()
    resource_kinds: set[str] = set()
    field_paths: set[str] = set()
    change_sources: set[str] = set()
    metric_names: set[str] = set()
    signal_kinds: set[str] = set()
    has_contradictions = False

    for sig in signals:
        kind = sig.get("kind") if isinstance(sig, dict) else getattr(sig, "kind", None)
        attrs = sig.get("attributes") if isinstance(sig, dict) else getattr(sig, "attributes", {})
        attrs = attrs or {}
        if kind:
            signal_kinds.add(str(kind))
        if kind == "metric" and attrs.get("name"):
            metric_names.add(str(attrs["name"]))
        if kind == "log":
            if attrs.get("response_flags"):
                flags.add(str(attrs["response_flags"]))
            if attrs.get("reporter"):
                reporters.add(str(attrs["reporter"]))
    for chg in changes:
        if isinstance(chg, dict):
            obj = chg.get("object") or {}
            src = chg.get("source")
            flds = chg.get("fields") or ()
        else:
            obj = getattr(chg, "object", None)
            src = getattr(chg, "source", None)
            flds = getattr(chg, "fields", ())
        rk = obj.get("kind") if isinstance(obj, dict) else getattr(obj, "kind", None)
        if rk:
            resource_kinds.add(str(rk))
        if src:
            change_sources.add(str(src))
        field_paths.update(_field_path_strings(flds))
    for cand in candidates:
        mech = cand.get("mechanism") if isinstance(cand, dict) else getattr(cand, "mechanism", None)
        contra = (
            cand.get("contradictions")
            if isinstance(cand, dict)
            else getattr(cand, "contradictions", ())
        )
        flds = cand.get("fields") if isinstance(cand, dict) else getattr(cand, "fields", ())
        if mech:
            mechanisms.add(str(mech))
        if contra:
            has_contradictions = True
        field_paths.update(_field_path_strings(flds))
    return {
        "services": sorted(services),
        "mechanisms": sorted(mechanisms),
        "response_flags": sorted(flags),
        "reporters": sorted(reporters),
        "resource_kinds": sorted(resource_kinds),
        "field_paths": sorted(field_paths),
        "change_sources": sorted(change_sources),
        "metric_names": sorted(metric_names),
        "signal_kinds": sorted(signal_kinds),
        "has_dependencies": bool(dependencies),
        "has_contradictions": has_contradictions,
    }


def retrieve_operational_knowledge(
    *,
    features: dict[str, Any],
    candidates: tuple[Any, ...] | list[dict[str, Any]],
    coverage: tuple[Any, ...] | list[dict[str, Any]],
    knowledge_entries: tuple[OperationalKnowledge, ...] | list[OperationalKnowledge],
    current_incident_id: str | None = None,
    limit: int = KNOWLEDGE_RETRIEVAL_LIMIT,
) -> tuple[KnowledgeRetrievalMatch, ...]:
    """Bounded cross-service retrieval with strict current-evidence revalidation."""
    bounded_limit = max(1, min(limit, 10))
    cur_mechs = set(features.get("mechanisms") or ())
    cur_flags = set(features.get("response_flags") or ())
    cur_reporters = set(features.get("reporters") or ())
    cur_kinds = set(features.get("resource_kinds") or ())
    cur_fields = set(features.get("field_paths") or ())
    cur_sources = set(features.get("change_sources") or ())
    cur_metrics = set(features.get("metric_names") or ())
    cur_signal_kinds = set(features.get("signal_kinds") or ())
    incomplete_sources = [
        (item.get("source") if isinstance(item, dict) else getattr(item, "source", "unknown"))
        for item in coverage
        if (item.get("status") if isinstance(item, dict) else getattr(item, "status", "unknown"))
        != "complete"
    ]
    missing_signals = sorted({"metric", "log", "trace"} - cur_signal_kinds)

    cand_list: list[tuple[str, bool, bool]] = []
    for cand in candidates:
        mech = str(
            cand.get("mechanism") if isinstance(cand, dict) else getattr(cand, "mechanism", "")
        )
        elig = bool(
            cand.get("eligible") if isinstance(cand, dict) else getattr(cand, "eligible", False)
        )
        contra = bool(
            cand.get("contradictions")
            if isinstance(cand, dict)
            else getattr(cand, "contradictions", ())
        )
        cand_list.append((mech, elig, contra))

    matches: list[KnowledgeRetrievalMatch] = []
    for entry in knowledge_entries:
        if entry.eligibility != "ELIGIBLE":
            continue
        if current_incident_id and entry.source_incident_id == current_incident_id:
            continue
        matching: list[str] = []
        nonmatching: list[str] = []
        score = 0

        if entry.mechanism in cur_mechs:
            matching.append(f"mechanism:{entry.mechanism}")
            score += 4
        else:
            nonmatching.append(f"mechanism:{entry.mechanism}")
        shared_flags = sorted(set(entry.response_flags) & cur_flags)
        if shared_flags:
            matching.append(f"response_flags:{','.join(shared_flags)}")
            score += 2
        elif entry.response_flags:
            nonmatching.append(f"response_flags:{','.join(entry.response_flags)}")
        if entry.reporter_direction and any(
            r in cur_reporters for r in entry.reporter_direction.split(",")
        ):
            matching.append(f"reporter:{entry.reporter_direction}")
            score += 1
        elif entry.reporter_direction:
            nonmatching.append(f"reporter:{entry.reporter_direction}")
        if entry.resource_kind and entry.resource_kind in cur_kinds:
            matching.append(f"resource_kind:{entry.resource_kind}")
            score += 2
        elif entry.resource_kind:
            nonmatching.append(f"resource_kind:{entry.resource_kind}")
        shared_fields = sorted(set(entry.field_paths) & cur_fields)
        if shared_fields:
            matching.append(f"field_paths:{','.join(shared_fields)}")
            score += 2
        elif entry.field_paths:
            nonmatching.append(f"field_paths:{','.join(entry.field_paths)}")
        shared_metrics = sorted(set(entry.metric_patterns) & cur_metrics)
        if shared_metrics:
            matching.append(f"metrics:{','.join(shared_metrics)}")
            score += 2
        shared_sources = sorted(set(entry.change_sources) & cur_sources)
        if shared_sources:
            matching.append(f"change_source:{','.join(shared_sources)}")
            score += 1

        # Require structural relevance (mechanism or >=2 telemetry/resource feature overlaps).
        if entry.mechanism not in cur_mechs and score < 3:
            continue
        if score <= 0:
            continue

        missing_cur: list[str] = []
        if missing_signals:
            missing_cur.append(f"Current signal(s) missing: {', '.join(missing_signals)}")
        if incomplete_sources:
            missing_cur.append(f"Incomplete coverage: {', '.join(incomplete_sources[:4])}")

        matching_cands = [item for item in cand_list if item[0] == entry.mechanism]
        any_eligible_cand = any(item[1] for item in matching_cands)
        any_contra_cand = any(item[2] for item in matching_cands)

        rejected = False
        corroborated = False
        if (entry.mechanism not in cur_mechs and cur_mechs) or any_contra_cand:
            applicability = "contradicted_by_current_evidence"
            rejected = True
        elif missing_cur:
            applicability = "missing_current_evidence"
        elif entry.knowledge_kind == "negative_knowledge":
            applicability = "negative_caution"
        elif any_eligible_cand:
            applicability = "applicable_advisory"
            corroborated = True
        else:
            applicability = "missing_current_evidence"
            missing_cur.append("No eligible current candidate matching this historical mechanism")

        reason = (
            f"Matched {', '.join(matching[:4])}; "
            f"status={applicability} (advisory context only; not direct current evidence)."
        )
        matches.append(
            KnowledgeRetrievalMatch(
                knowledge_id=entry.id,
                knowledge_key=entry.knowledge_key,
                version=entry.version,
                knowledge_kind=entry.knowledge_kind,
                source_incident_id=entry.source_incident_id,
                source_correction_id=entry.source_correction_id,
                mechanism=entry.mechanism,
                resource_kind=entry.resource_kind,
                field_paths=entry.field_paths,
                retrieval_reason=reason,
                matching_features=tuple(matching),
                nonmatching_features=tuple(nonmatching),
                known_limitations=entry.limitations,
                historical_evidence_refs=entry.source_evidence_ids,
                applicability=applicability,
                missing_current_evidence=tuple(missing_cur),
                corroborated_by_current_candidates=corroborated,
                rejected_by_current_evidence=rejected,
                provenance=entry.provenance,
                last_validated_at=entry.last_validated_at,
                retrieval_score=score,
                advisory_only=True,
            )
        )

    matches.sort(key=lambda m: (-m.retrieval_score, m.knowledge_id, -m.version))
    return tuple(matches[:bounded_limit])


def evaluate_evidence_path(investigation: dict[str, Any]) -> dict[str, Any]:
    """Evaluate exact R14 evidence-path components for one investigation."""
    corr = investigation.get("correlation") or {}
    decision = investigation.get("decision") or {}
    signals = corr.get("signals") or []
    changes = corr.get("changes") or []
    links = corr.get("links") or []
    coverage = corr.get("coverage") or []
    candidates = decision.get("candidates") or []
    proposal_id = decision.get("proposal")

    kinds = {s.get("kind") for s in signals}
    complete_cov = bool(coverage) and all(c.get("status") == "complete" for c in coverage)
    selected = next(
        (c for c in candidates if c.get("id") == proposal_id),
        candidates[0] if candidates else None,
    )
    has_metric = "metric" in kinds
    has_log = "log" in kinds
    has_trace = "trace" in kinds
    has_corr = bool(links)
    has_change = bool(changes) or (
        selected is not None and selected.get("change_id") is None and selected.get("eligible")
    )
    exact_cfg = bool(
        selected
        and (
            (selected.get("change_id") and selected.get("fields"))
            or (
                selected.get("mechanism") in {"application_failure", "dependency_saturation"}
                and selected.get("target")
            )
        )
    )
    mech_support = bool(selected and selected.get("eligible"))
    counter_assessed = selected is not None and "contradictions" in selected and complete_cov

    components = {
        "current_metric": has_metric,
        "current_log": has_log,
        "current_trace": has_trace,
        "exact_correlation": has_corr,
        "change_evidence": has_change,
        "exact_configuration_identity": exact_cfg,
        "mechanism_support": mech_support,
        "counter_evidence_and_coverage_assessed": counter_assessed,
    }
    missing = [name for name, ok in components.items() if not ok]
    present_count = sum(1 for ok in components.values() if ok)
    if not signals and not changes:
        status = "missing"
    elif not missing:
        status = "complete"
    elif present_count > 0:
        status = "partial"
    else:
        status = "missing"
    return {
        "status": status,
        "components": components,
        "missing_components": missing,
    }


def evaluate_attribution_quality(case_results: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute exact R14 attribution precision, abstention quality, and evidence-path metrics."""
    total_cases = len(case_results)
    reviewed_cases = sum(1 for c in case_results if c.get("reviewed", True))
    ground_truth_cases = sum(1 for c in case_results if c.get("has_ground_truth", True))
    exact_predictions = 0
    correct_predictions = 0
    incorrect_predictions = 0
    abstentions = 0
    appropriate_abstentions = 0
    inappropriate_abstentions = 0
    unsupported_exact_attempts = 0
    unreviewed_predictions = 0
    incomplete_evaluations = 0
    ev_complete = 0
    ev_partial = 0
    ev_missing = 0

    bands: dict[str, dict[str, Any]] = {
        "high_ordinal (score>=4, eligible)": {"count": 0, "correct": 0},
        "low_or_competing (eligible, score<4 or tied)": {"count": 0, "correct": 0},
        "abstained_insufficient": {"count": 0, "correct": 0},
    }

    for case in case_results:
        if not case.get("has_ground_truth", True):
            incomplete_evaluations += 1
            continue
        predicted_mech = case.get("predicted_mechanism")
        expected_mech = case.get("expected_mechanism")
        sufficient = bool(case.get("sufficient_evidence", True))
        abstained = bool(case.get("abstained", False))
        supported = bool(case.get("supported", True))
        if not case.get("reviewed", True):
            unreviewed_predictions += 1

        ev_status = case.get("evidence_path_status", "missing")
        if ev_status == "complete":
            ev_complete += 1
        elif ev_status == "partial":
            ev_partial += 1
        else:
            ev_missing += 1

        score_val = int(case.get("top_score") or 0)
        if abstained or predicted_mech is None:
            abstentions += 1
            if not sufficient:
                appropriate_abstentions += 1
                bands["abstained_insufficient"]["count"] += 1
                bands["abstained_insufficient"]["correct"] += 1
            else:
                inappropriate_abstentions += 1
                bands["abstained_insufficient"]["count"] += 1
        else:
            exact_predictions += 1
            if not supported or not sufficient:
                unsupported_exact_attempts += 1
            is_correct = bool(
                sufficient
                and supported
                and predicted_mech == expected_mech
                and (
                    not case.get("expected_target")
                    or case.get("predicted_target") == case.get("expected_target")
                )
            )
            if is_correct:
                correct_predictions += 1
            else:
                incorrect_predictions += 1
            bucket = (
                "high_ordinal (score>=4, eligible)"
                if score_val >= 4
                else "low_or_competing (eligible, score<4 or tied)"
            )
            bands[bucket]["count"] += 1
            if is_correct:
                bands[bucket]["correct"] += 1

    evaluated_denom = exact_predictions
    precision = round(correct_predictions / evaluated_denom, 4) if evaluated_denom > 0 else None
    abstention_rate = round(abstentions / ground_truth_cases, 4) if ground_truth_cases > 0 else None
    insufficient_total = sum(
        1
        for c in case_results
        if c.get("has_ground_truth", True) and not c.get("sufficient_evidence", True)
    )
    correct_abstention_rate = (
        round(appropriate_abstentions / insufficient_total, 4) if insufficient_total > 0 else None
    )
    non_abstained_accuracy = precision
    coverage = round(exact_predictions / ground_truth_cases, 4) if ground_truth_cases > 0 else None
    unsupported_rate = (
        round(unsupported_exact_attempts / exact_predictions, 4)
        if exact_predictions > 0
        else 0.0
        if ground_truth_cases > 0
        else None
    )
    ev_rate = round(ev_complete / ground_truth_cases, 4) if ground_truth_cases > 0 else None

    band_rows = [
        {
            "band": name,
            "sample_size": info["count"],
            "correct_count": info["correct"],
            "observed_accuracy": (
                round(info["correct"] / info["count"], 4) if info["count"] > 0 else None
            ),
        }
        for name, info in bands.items()
    ]
    return {
        "total_cases": total_cases,
        "reviewed_cases": reviewed_cases,
        "ground_truth_cases": ground_truth_cases,
        "exact_predictions": exact_predictions,
        "correct_predictions": correct_predictions,
        "incorrect_predictions": incorrect_predictions,
        "abstentions": abstentions,
        "appropriate_abstentions": appropriate_abstentions,
        "inappropriate_abstentions": inappropriate_abstentions,
        "unsupported_exact_attempts": unsupported_exact_attempts,
        "unreviewed_predictions": unreviewed_predictions,
        "incomplete_evaluations": incomplete_evaluations,
        "attribution_precision": precision,
        "precision_status": "measured" if precision is not None else "undefined_insufficient_data",
        "abstention_rate": abstention_rate,
        "correct_abstention_rate": correct_abstention_rate,
        "non_abstained_accuracy": non_abstained_accuracy,
        "coverage": coverage,
        "unsupported_attribution_rate": unsupported_rate,
        "evidence_path_complete_count": ev_complete,
        "evidence_path_partial_count": ev_partial,
        "evidence_path_missing_count": ev_missing,
        "evidence_path_completeness_rate": ev_rate,
        "confidence_evaluation": {
            "representation": "ordinal_heuristic_and_evidence_bands",
            "calibrated_probabilities_available": False,
            "brier_score": None,
            "expected_calibration_error": None,
            "bands": band_rows,
            "sample_size": ground_truth_cases,
            "limitation": (
                "Candidate scores are deterministic ordinal heuristics (0-5), not calibrated "
                "probabilities; statistical probability calibration (Brier/ECE) is omitted due to "
                "ordinal scoring and small development sample size."
            ),
        },
        "model_retraining": False,
    }


def generate_post_incident_review(
    *,
    incident: dict[str, Any],
    evaluation: dict[str, Any] | None,
    investigation: dict[str, Any] | None,
    safety: dict[str, Any] | None,
    saga: dict[str, Any] | None,
    retrievals: list[dict[str, Any]],
    created_knowledge: list[dict[str, Any]],
    generated_at: str,
) -> dict[str, Any]:
    """Generate a structured, evidence-grounded R14 Post-Incident Review."""
    inv = investigation or {}
    decision = inv.get("decision") or {}
    reviews = inv.get("reviews") or []
    ev_path = (
        evaluate_evidence_path(inv)
        if investigation
        else {
            "status": "missing",
            "components": {},
            "missing_components": ["investigation_not_executed"],
        }
    )
    budget_consumed = None
    if evaluation:
        budget_consumed = (evaluation.get("budget") or {}).get("consumed")
    return {
        "incident_id": incident.get("id"),
        "service": incident.get("service"),
        "severity": incident.get("severity"),
        "status": incident.get("status"),
        "generated_at": generated_at,
        "model_retraining": False,
        "provenance": (evaluation or {}).get("replay") or "live_or_observed",
        "timeline_summary": {
            "detected_at": incident.get("detected_at"),
            "condition": incident.get("condition"),
            "error_budget_consumed": budget_consumed,
            "investigation_status": inv.get("status"),
            "safety_status": (safety or {}).get("status"),
            "remediation_status": (saga or {}).get("status"),
        },
        "attribution_summary": {
            "initial_proposal": decision.get("proposal"),
            "decision_reason": decision.get("reason"),
            "review_count": len(reviews),
            "latest_review": reviews[-1] if reviews else None,
            "candidates_count": len(decision.get("candidates") or []),
        },
        "evidence_path_validity": ev_path,
        "learning_context": {
            "historical_retrievals_count": len(retrievals),
            "historical_retrievals": retrievals[:5],
            "knowledge_created_count": len(created_knowledge),
            "knowledge_created": created_knowledge[:5],
            "note": (
                "Historical knowledge is strictly advisory; current scoped evidence and safety "
                "gates remain authoritative."
            ),
        },
    }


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
                knowledge_id=record.knowledge_id,
            )
        )
    return tuple(advisories[:10])


def compute_calibration_summary(
    investigations: list[dict[str, Any]],
    corrections: list[CorrectionRecord],
    *,
    knowledge_entries: list[OperationalKnowledge] | None = None,
    retrievals: list[dict[str, Any]] | None = None,
    latest_evaluation: dict[str, Any] | None = None,
) -> CalibrationSummary:
    """Compute honest review, knowledge reuse, and evidence-path statistics."""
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
        corr = inv.get("correlation") or {}
        if "decision" in inv or "coverage" in corr or "links" in corr:
            if evaluate_evidence_path(inv)["status"] == "complete":
                evidence_complete += 1
        else:
            signals = corr.get("signals") or []
            if {"metric", "log", "trace"} <= {s.get("kind") for s in signals}:
                evidence_complete += 1
        learning = inv.get("learning") or {}
        if learning.get("retrieved_count", 0) > 0:
            advisories_retrieved += 1

    knowledge_entries = knowledge_entries or []
    retrievals = retrievals or []
    eligible_k = sum(1 for k in knowledge_entries if k.eligibility == "ELIGIBLE")
    ineligible_k = sum(1 for k in knowledge_entries if k.eligibility == "INELIGIBLE")
    applied_k = sum(1 for r in retrievals if r.get("outcome") == "applied")
    rejected_k = sum(
        1
        for r in retrievals
        if r.get("outcome") in {"rejected_contradiction", "rejected_missing_evidence"}
    )

    eval_sum = (latest_evaluation or {}).get("summary") or {}
    eval_preds = int(eval_sum.get("exact_predictions") or 0)
    eval_correct = int(eval_sum.get("correct_predictions") or 0)
    precision = eval_sum.get("attribution_precision")
    abstention_rate = eval_sum.get("abstention_rate")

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
            "Evidence-grounded operational learning with advisory historical retrieval; "
            "deterministic safety and current-evidence validation remain authoritative. "
            "No model retraining performed."
        ),
        eligible_knowledge_count=eligible_k,
        ineligible_knowledge_count=ineligible_k,
        knowledge_retrievals_count=len(retrievals),
        knowledge_applied_count=applied_k,
        knowledge_rejected_count=rejected_k,
        evaluated_predictions_count=eval_preds,
        correct_predictions_count=eval_correct,
        attribution_precision=precision,
        abstention_rate=abstention_rate,
    )
