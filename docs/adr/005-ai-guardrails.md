# ADR 005: Code-enforced AI Guardrails

- Status: Accepted (implemented and verified against prompt injection, faulty models, and memory poisoning)
- Date: 2026-12-05

## Decision

Model outputs are strictly untrusted proposals. The deterministic Python runtime enforces typed tool catalogs (`L0` read-only vs `review_only`), duplicate-call and per-tool budgets, token/byte/wall-clock reservations persisted in PostgreSQL (`agent_control` rolling `RPM`/`RPD`/`TPM`/`TPD`), secret redaction (`[redacted]`), prompt-injection flagging (`SUSPICIOUS_FLAGGED`), and mandatory `validate_attribution` against current-incident scoped evidence IDs. Historical operational knowledge (`operational_knowledge`) retrieved via `retrieve_operational_knowledge` leaves `evidence_ids=()` empty so it remains advisory only and never substitutes for current evidence, bypasses safety checks, or retrains model weights (`No model retraining performed`).
