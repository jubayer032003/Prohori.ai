# Phase 5.1 Engineering Specification — Groq Cloud Integration, Genuine Agentic Intelligence & Free-Tier Optimization

## Scope

Phase 5.1 replaces the remaining Phase 5 live-provider acceptance gap with a genuine Groq Cloud LLM integration behind the existing domain-owned `Reasoning` port, preserving the hexagonal modular monolith, custom bounded Python agent runtime, independent deterministic attribution validator, authorization gateway, human checkpoints, autonomy L0–L3 controls, emergency kill switch, and deterministic rules fallback.

## Provider & Model Selection

- **Provider**: Groq Cloud (`https://api.groq.com/openai/v1`, OpenAI-compatible Chat Completions API)
- **Primary Model**: `openai/gpt-oss-120b`
- **Optional Smaller Model**: `openai/gpt-oss-20b`
- **Reasoning Effort**: `low` (`include_reasoning: false` so private chain-of-thought is not exposed)
- **Deterministic Fallback**: `rules` (`RulesReasoning`) within the same session budget
- **Fault Injection**: `fault` (`FaultReasoning`, development only)
- **Optional OpenAI Provider**: Retained (`OpenAIReasoning`)

## Key Engineering Requirements

1. **Approved Host Allowlist**: Credentials are transmitted only to allowlisted HTTPS hosts (`api.groq.com` for Groq, `api.openai.com` for OpenAI). Arbitrary URLs are rejected.
2. **Authentic Multi-Turn Tool Calling**: `GroqReasoning` uses multi-turn `assistant` (`tool_calls` with `tool_call_id`) and `tool` (`tool_call_id`) messages with `trust: "untrusted_data"` wrappers separating untrusted telemetry/change records from system instructions.
3. **Token-Accounting Audit & Separation**:
   - Replaces opaque `input_units` (UTF-8 serialized request bytes + 1,200 envelope) with explicit separation of `request_bytes`, `request_chars`, `estimated_input_tokens`, `reserved_output_tokens`, `actual_input_tokens`, `actual_output_tokens`, `actual_reasoning_tokens`, and `actual_total_tokens`.
   - Never reports reserved tokens as consumed provider tokens and never claims external LLM token usage for `rules` execution.
4. **Free-Tier Optimization & Progressive Evidence Disclosure**:
   - Compact tool schemas for LLM calls (`compact=True`), preserving full metadata on `GET /api/v1/agent/tools`.
   - Deterministic context compaction (`compact_tool_result`) aggregating repetitive proxy logs while preserving evidence IDs, contradictions, and evidence gaps.
   - Configurable free-tier defaults: 12 max steps/model calls/tool calls, 5,000 max context tokens, 600 max completion tokens, 12,000 max total session tokens, 1 concurrent session.
5. **Shared Provider-Aware Rate Limiting**:
   - Durable PostgreSQL-backed rolling minute/day tracking (`RPM`, `RPD`, `TPM`, `TPD`), conservative pre-call reservation, post-call reconciliation with actual provider usage, `x-ratelimit-*` header parsing, and `Retry-After` bounded deferral (`next_run_at`) before controlled rules fallback.
6. **Request-Driven Scoped Evidence Refresh**:
   - Optional `refresh: true` parameter on `query_metrics`, `query_logs`, `search_traces`, and `list_change_events` invokes the existing scoped `InvestigationEvidence` adapter while preserving incident scope, replay isolation, event-time windows, record bounds, and provenance.
7. **Live Acceptance**:
   - Real Groq authentication, minimal inference, tool calling, persistent worker execution on `attribution-overflow` (supported attribution + Phase 4 validation + human checkpoint approval) and `attribution-blind-spot` (honest abstention without fabricated spans).
   - Browser verification of the updated AI Agent Command Center.
