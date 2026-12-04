# Phase 5.1 Groq Validation Record

Phase 5.1 integrates Groq Cloud (`openai/gpt-oss-120b`) behind the existing domain-owned
`Reasoning` port and verifies live multi-step tool-calling investigations on the deployed Docker
Compose stack without replacing the custom bounded Python agent runtime.

## 1. Groq Connectivity & Provider Verification

- **Provider**: Groq Cloud (`https://api.groq.com/openai/v1`, allowlisted host `api.groq.com`)
- **Primary Model**: `openai/gpt-oss-120b` (verified active via `GET /models/openai/gpt-oss-120b`; `context_window=131072`, `max_completion_tokens=65536`)
- **Optional Smaller Model**: `openai/gpt-oss-20b` (verified active)
- **Reasoning Configuration**: `reasoning_effort="low"`, `include_reasoning=False` (private chain-of-thought suppressed)
- **Stage A (Authentication)**: HTTP 200 on `/models` and `/models/openai/gpt-oss-120b` using server-side `GROQ_API_KEY`.
- **Stage B (Minimal Inference)**: HTTP 200 in 322 ms (`prompt_tokens=78`, `completion_tokens=18`, `reasoning_tokens=8`, `total_tokens=96`).
- **Stage C (Tool Calling)**: HTTP 200 in 810 ms, `finish_reason="tool_calls"`, returned `query_metrics({"service": "payments-api"})` with tool-call ID `fc_56bb5447-0d2e-40a5-9e5a-1f56879b077a` (`prompt_tokens=151`, `completion_tokens=49`, `reasoning_tokens=21`).
- **Verified Free-Tier Account Limits** (from `x-ratelimit-*` headers):
  - `1,000` requests/day (`RPD`)
  - `8,000` tokens/minute (`TPM`)
  - Application defaults also enforce `30` RPM and `200,000` TPD via durable PostgreSQL rolling windows.

## 2. Token-Accounting Audit & Context Optimization

The earlier Phase 5 rules-provider run reported `126,792` charged input units and `4,200` reserved
output tokens across 7 turns. Code inspection confirmed `input_units` was UTF-8 byte length of
`canonical(asdict(context))` plus a 1,200-byte envelope (~18.1 KB/turn) caused by serializing full
22-tool metadata schemas (`result`, `side_effect`, `audit`, etc.) and raw tool outputs on every
turn—even for deterministic `rules` turns.

Phase 5.1 corrections:
- Separated `request_bytes`, `request_chars`, `estimated_input_tokens`, `reserved_output_tokens`,
  `actual_input_tokens`, `actual_output_tokens`, `actual_reasoning_tokens`, and
  `actual_total_tokens`.
- Compact tool schemas (`compact=True`) reduced serialized tool catalog bytes by >50% for LLM calls
  while keeping full metadata on `GET /api/v1/agent/tools`.
- Deterministic `compact_tool_result()` aggregates repetitive proxy logs into bounded grouped
  entries while preserving evidence IDs, contradictions, and gaps, and `build_context()` keeps a
  bounded 3-turn result window alongside compacted facts.
- Deterministic `rules` turns report zero external LLM token usage (`input_tokens=None`,
  `output_tokens=None`, `estimated_input_tokens=0`, `reserved_output_tokens=0`).

## 3. Live Deployed Worker Investigations (Groq Cloud)

All runs below executed through the deployed Docker Compose `backend` and `worker` containers
against PostgreSQL (`20261204_0007`), with autonomy temporarily set to `L1` and restored to `L0`
immediately after verification.

### A. Supported Attribution + Controlled Fallback (`attribution-overflow`)

- **Replay**: `replay-00c2c400852f44c9b806ef25193296fd` (90 events)
- **Evaluation / Incident**: `slo-92885b021b72c3d4059e1c73149fb6c2` / `incident-2d671e87d8c44660985bd4530f471eea`
- **Investigation / Agent Session**: `inv-3463b6329176449aaf5682212bf5d2d6` / `agent-e1c37ae9bd174432872fbe076296f109`
- **Groq-Selected Investigative Sequence**:
  1. `query_metrics` (Groq, `1,511` in / `57` out, `24` reasoning, 2 evidence IDs)
  2. `query_logs` (Groq, `1,963` in / `34` out, `12` reasoning, 1 evidence ID)
  3. `tpm_limit` proactive deferral → resumed on Groq → `search_traces` (`2,365` in / `68` out, `36` reasoning)
  4. `rank_candidate_causes` (Groq, `2,579` in / `80` out, `58` reasoning)
  5. `tpm_limit` proactive deferral → resumed on Groq → `get_evidence` using an earlier evidence ID (`3,187` in / `74` out, `42` reasoning)
  6. Controlled `rules` fallback inside the same session budget after hitting the 3rd TPM throttle near the 12,000-token cap: `list_change_events` → `validate_attribution` → `propose_attribution`
- **Provider-Reported Usage**: `11,605` input + `313` output (`172` reasoning) = **`11,918` total actual Groq tokens** (`3` TPM rate-limit events, `136.36s` wall time including TPM backoff).
- **Validated Attribution & Human Checkpoint**:
  - Checkpoint `check-ab501568111e4536b7d4265b7416e0e4` for `DestinationRule/ledger-service` in `payments` (`demo-pool-revision`), `http1MaxPendingRequests: 100 -> 10`, `maxConnections: 200 -> 20`, citing `ev-cc2b2b46979af1ca93230bd8`, `ev-df4ff17b7cca676517e74a8f`, and `ev-f0231968ff28decdd23ce77f`.
  - Approved by operator → session `completed`.

### B. Pure Groq Duplicate-Call Guard Demonstration (`attribution-overflow`)

- **Session**: `agent-ff6a5880db6742cbb292d5ed4e25a2fb` (`incident-b7d9483a251d41609c9bf3eec0999717`)
- **Behavior**: Executed 100% on Groq (`7` model calls, `13,259` in + `377` out = `13,636` total tokens, `1` TPM backoff, `fallback=False`). On step 7, Groq attempted to re-query metrics with identical arguments; the independent gateway refused `duplicate_call` and terminated with `budget_exhausted`.

### C. Mandatory Blind-Spot Acceptance (`attribution-blind-spot`) — 100% Pure Groq

- **Replay**: `replay-943eaf5a2a764037ac41ff24b18af602` (88 events)
- **Evaluation / Incident**: `slo-35f3b7f9fea3eaf2d8fd8b2d59687da7` / `incident-f10d2dcdb962466998ea18e56772cd29`
- **Investigation / Agent Session**: `inv-b0193496987a46148723f2a68796685c` / `agent-958632f9ad994f7fada0f9434372de27`
- **Groq-Selected Sequence (zero fallback, zero errors)**:
  1. `get_incident_context` (`1,511` in / `33` out, `12` reasoning)
  2. `query_metrics` (`2,782` in / `48` out, `20` reasoning)
  3. `query_logs` (`2,874` in / `36` out, `13` reasoning)
  4. `inspect_evidence_gaps` (`2,966` in / `32` out, `11` reasoning)
  5. `request_human_review` (`1,832` in / `50` out, `11` reasoning)
- **Provider-Reported Usage**: `11,965` input + `199` output (`67` reasoning) = **`12,164` total actual Groq tokens** (`2` clean TPM rate-limit deferrals, `118.28s`).
- **Outcome**: No nonexistent span fabricated, unsupported attribution withheld, human review checkpoint `check-7ebb5613ebe543dea6a8862195f94e89` created with question: *"Can you provide the linked caller CLIENT span for the upstream service to fill the missing trace evidence?"*

## 4. Quality Gates & Regression Summary

- **Backend tests**: 113 tests total across architecture, unit, contract, PostgreSQL integration, and telemetry integration (`test_monitoring_autonomy.py` deselected during live worker runs to avoid shared-window traffic collision). One initial `test_replay_reaches_all_three_signal_backends` failure occurred when run concurrently with two live OTLP replays; when run standalone it passed in `1.95s`.
- **Ruff**: `ruff check .` and `ruff format --check .` passed across 111 Python files.
- **Frontend**: `pnpm lint` (0 warnings), `pnpm typecheck`, and `pnpm build` passed.
- **Docker Compose**: `docker compose config -q` passed; all 8 containers healthy.
- **Metrics**: `GET /metrics` exposes `prohori_agent_rate_limited_total`, `prohori_agent_context_compactions_total`, `prohori_agent_reported_input_tokens_total`, `prohori_agent_reported_output_tokens_total`, `prohori_agent_reported_reasoning_tokens_total`, `prohori_agent_reported_total_tokens_total`, and `prohori_agent_estimated_input_tokens_total` with zero high-cardinality labels.

## 5. Remaining Limitations

- Groq free-tier `8,000` TPM means a 5–7 step investigation with 22 tool schemas typically requires 1–2 bounded TPM deferral cycles (~30–60s) to stay within free-tier quotas.
- `prohori_test` had legacy tables without `alembic_version`; PostgreSQL integration tests ran against the clean migrated `prohori_phase5_verify_e5d666fa` database.
- Phase 3/4 deferred acceptance items in [deferred-acceptance.md](../deferred-acceptance.md) and Phase 6/7 remediation execution remain open.
