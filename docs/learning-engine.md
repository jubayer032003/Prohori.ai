# Operational Learning Engine (R14)

**No model retraining performed.** PROHORI.AI learns by extracting verified causal, negative, and recovery patterns from human reviews and verified recovery holds into structured, versioned knowledge stored in PostgreSQL and revalidated against live current telemetry on every reuse.

## 1. Human Feedback Semantics (`evaluate_correction_eligibility`)
Human attribution reviews map deterministically to official `FEEDBACK_DECISIONS`:
- `confirm` -> `CONFIRMED`
- `correct` -> `CORRECTED`
- `reject` -> `REJECTED`
- `request_evidence` -> `INSUFFICIENT_EVIDENCE`

Every review preserves original investigation state (`original_proposal`, `original_version`, `original_mechanism`, `original_score`) and records operator actor, role, rationale (sanitized), idempotency key, policy version (`prohori-learning-v1`), and provenance.

### Deterministic Eligibility Rules
A correction becomes `ELIGIBLE` knowledge only when all gates pass:
1. Authorized `operator` role and non-empty actor identity.
2. Explicit provenance present (`specification-derived`, replay ID, or `observed`).
3. No prompt-injection instruction patterns detected in operator rationale (`detect_suspicious_rationale`).
4. `INSUFFICIENT_EVIDENCE` -> always `INELIGIBLE` (does not fabricate causal knowledge).
5. `REJECTED` -> `ELIGIBLE` as `negative_knowledge` only when grounded by scoped incident signals and an identifiable candidate/mechanism.
6. `CONFIRMED` / `CORRECTED` -> known mechanism, non-empty supporting `evidence_ids` all inside `scoped_signal_map`, all three mandatory signal kinds (`metric`, `log`, `trace`) present, zero unresolved candidate `contradictions`, zero missing checks, and exact `target_object` + changed `field_paths` for configuration mechanisms (`pending_request_overflow`, `host_ejection`, `deadline_exceeded`, `rate_limit_shedding`). Contradicted candidates yield `NEEDS_REVIEW`; invalid/incomplete candidates yield `INELIGIBLE` with persisted reasons.

## 2. Historical Retrieval & Revalidation (`retrieve_operational_knowledge`)
- Queries **only** `ELIGIBLE` knowledge entries whose `source_incident_id != current_incident_id`.
- Matches across services using normalized structural features (`extract_incident_features`): mechanism, response flags (`UO`, `UH`, `UT`, `RL`), reporter direction, resource kind (`DestinationRule`, `VirtualService`, `FeatureFlag`, `ConfigMap`), dotted field paths, metric names, and change sources. Bounded to `<= 5` entries by default (`<= 10` max).
- Immediately revalidates every candidate match against current incident evidence & coverage:
  - Contradictory current mechanism or candidate contradictions -> `contradicted_by_current_evidence` (`rejected_by_current_evidence=True`).
  - Missing current `metric`/`log`/`trace` or incomplete source coverage -> `missing_current_evidence` (`corroborated_by_current_candidates=False`).
  - Matching prior `negative_knowledge` -> `negative_caution`.
  - Corroborated current eligible candidate -> `applicable_advisory` (`corroborated_by_current_candidates=True`).

## 3. Candidate Generation & Agent Integration
- `domain/attribution/investigation.py:rank(..., knowledge_matches=...)` uses `applicable_advisory` and `negative_caution` strictly as a **same-score tie-breaker** among equal-evidence candidates: sort key `(not item.eligible, -item.score, advisory_tie_break, item.id)`. Historical knowledge **never** raises `eligible` and **never** appends old evidence IDs.
- Bounded agent runtime exposes `retrieve_operational_knowledge` (`read_only`, `L0`, bounded `<= 5`, `evidence_ids=()` so `validate_claim` rejects historical evidence IDs cleanly) and compact `learning_advisories` context (`<= 3` entries). `RulesReasoning` invokes `retrieve_operational_knowledge` deterministically before `rank_candidate_causes` when advisories are present.

## 4. Recovery Outcomes & Limitations
Verified Saga completions (`verified`) and escalations (`needs_review`) persist `recovery_outcome` knowledge capturing `proposed_action`, `applied_action`, `cause_removed`, `symptoms_resolved`, `compensated`, and `sustaining_failure`. When cause is removed yet symptoms persist (`H`, `M`), limitations explicitly block treating the restoration as an unconditional remediation pattern. Retrieval scores are heuristic relevance counts, **not** calibrated probabilities.
