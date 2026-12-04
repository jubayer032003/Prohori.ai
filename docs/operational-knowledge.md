# Operational Knowledge Model & Versioning

**No model retraining performed.** Knowledge lives in shared PostgreSQL (`operational_knowledge`) so both HA API replicas and the background worker observe identical state.

## 1. Schema (`OperationalKnowledge`)
Each knowledge record represents a generalized operational mechanism rather than a hardcoded scenario ID:
- **Identity & Lineage**: `id` (`know-...`), `knowledge_key` (`<mechanism>:<resource_kind>:<decision>` or `recovery:<saga_id>`), monotonic `version`, `supersedes_id`, `eligibility` (`ELIGIBLE`, `INELIGIBLE`, `NEEDS_REVIEW`, `SUPERSEDED`, `INVALIDATED`).
- **Source Traceability**: `source_incident_id`, `source_investigation_id`, `source_correction_id` (unique with `version`), `source_evidence_ids` (preserved solely for cross-incident provenance lookup), `provenance`, `created_at`, `last_validated_at`.
- **Structural Pattern**: `knowledge_kind` (`causal_mechanism`, `negative_knowledge`, `recovery_outcome`), `mechanism`, `resource_kind`, `field_paths`, `response_flags`, `reporter_direction`, `dependency_relationship`, `metric_patterns`, `log_patterns`, `trace_patterns`, `change_sources`.
- **Guardrails**: `expected_effect`, `known_counter_evidence`, `applicability_conditions`, `limitations`, `advisory_only=True`.

## 2. Lifecycle, Versioning & Multi-Replica Consistency
- **Creation & Supersession**: Persisting a new `ELIGIBLE` entry for an existing `knowledge_key` atomically transitions prior `ELIGIBLE` versions for that key to `SUPERSEDED` inside the same database transaction and emits `operational_knowledge_created` / `operational_knowledge_superseded` to `event_store` and `transactional_outbox`.
- **Idempotency**: `UniqueConstraint("source_correction_id", "version")` prevents duplicate knowledge creation under event replay or worker retries.
- **Invalidation**: Authorized operators (`POST /api/v1/learning/knowledge/{id}/invalidate` with `X-Operator-Token` + rationale) mark entries `INVALIDATED` (`operational_knowledge_invalidated`), excluding them from future retrievals while preserving all historical `learning_retrievals` audit references intact.
- **Security**: Rationales and free-text fields pass `sanitize_learning_text` (secret redaction) and `detect_suspicious_rationale` (prompt-injection quarantine); the LLM has no write access to learning tables.
