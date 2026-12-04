# Scenario A–R Acceptance Report

All scenarios below were executed end-to-end against the real rebuilt containerized PROHORI.AI HA stack (`backend`, `backend-b`, `worker`, `postgres`, `haproxy`, `otel-collector`, `prometheus`, `loki`, `tempo`, `blackbox`, `frontend`) on **2026-12-05 (UTC+6)**.

> **Fixture Provenance Disclosure:** Official organizer fixture packs referenced in `CHA-BAGAN_OPS_AI_Cleaned.pdf` are not present in this repository (`EXTERNALLY_BLOCKED` for official competition fixtures). Every scenario fixture (`scenario-a-flagship` through `scenario-r-faulty-model`) is explicitly labeled **`provenance: "specification-derived"`** based on Part II §§17–21 superseding Part I.

## 1. Automated Full Acceptance Suite (Phase 11 — 18 / 18 PASS)

Executed via `scripts/run-scenarios.ps1 -Suite all -Mode deterministic`: **18 / 18 PASS (`55 / 55` checks)**, with repeatability verified on Scenario `B` (`run-b-087af4c77b2c4faf`, **PASS `3/3`**) without deleting existing incident history.

Full per-scenario run table, IDs, and outcomes are recorded in [Phase 11 Scenario Acceptance Results](verification/scenario-acceptance-results.md).

## 2. Controlled Live AI Verification (`groq / openai/gpt-oss-120b`)

- **Phase 11 Scenario I (`--scenario I --mode live_ai`):** `run-i-53b57fba00594561` (`incident-8306318aca284f3b850ad28acd993c1c`, **PASS `3/3`**); agent session `agent-4eff1c5942834fdba6e123b16328a5e7` executed 4 non-duplicate Groq steps (`query_metrics`, `query_logs`, `search_traces`, `inspect_evidence_gaps`, `using_fallback=false`, `actual_input_tokens=7,144`, `actual_output_tokens=162`, `actual_reasoning_tokens=58`, `actual_total_tokens=7,306`, `charged_provider_tokens=9,834`, `rate_limited_events=1`), halted cleanly at `provider_token_reservation_limit`.
- Prior hybrid Groq + rules overflow run (`run-i-e2d7c2008d044d6e` / `agent-9c7dc9cd29eb4c66981d50fc55577510`, `11,482` actual tokens, **PASS `3/3`**) and Phase 5.1 pure-Groq blind-spot completion (`agent-958632f9ad994f7fada0f9434372de27`, `12,164` tokens) are preserved for honest provider-budget provenance.

## 3. Live Browser UI Verification (`http://localhost:5173`)

Verified across all **17 routes**, `#incidents/{id}`, `#traces/{id}`, `#scenario-lab/run/{id}`, Dark/Light themes, mobile `390x844` zero horizontal overflow, and `0` console / `>= 400` HTTP errors on active views (see [Phase 11 Validation](verification/phase-11-validation.md)).
