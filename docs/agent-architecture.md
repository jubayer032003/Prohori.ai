# Bounded investigation architecture

`domain/agent.py` contains framework-free decision, tool, budget and operator types. The
domain-owned `Reasoning` port returns one next `ToolRequest` (with `call_id` when supplied by an
LLM provider). `application/agent/runtime.py` wraps a persisted Phase 4 investigation in a bounded,
progressive-disclosure context. The provider receives compact incident facts, compact tool schemas,
and compacted prior tool results, then dynamically selects the next authorized tool.

## Progressive disclosure, compaction and token accounting

- **Tool schemas**: LLM prompts receive compact tool definitions (`compact=True`), while
  `GET /api/v1/agent/tools` exposes full operational metadata.
- **Deterministic compaction**: `compact_tool_result()` aggregates repetitive proxy logs into
  bounded grouped records with occurrence counts and representative evidence IDs, while preserving
  all evidence IDs, causal candidates, contradictions, and evidence gaps. Original raw tool results
  remain persisted in PostgreSQL.
- **Explicit token accounting**: Every step records `request_bytes`, `request_chars`,
  `estimated_input_tokens`, `reserved_output_tokens`, and—only for real LLM calls—provider-reported
  `input_tokens`, `output_tokens`, `reasoning_tokens`, and `total_tokens`. Reserved tokens are
  never reported as consumed tokens, and deterministic `rules` turns report zero external LLM
  usage.
- **Request-driven evidence refresh**: `query_metrics`, `query_logs`, `search_traces`, and
  `list_change_events` accept an optional `refresh: true` flag to invoke the existing scoped
  `InvestigationEvidence` adapter while preserving incident scope, replay isolation, event-time
  boundaries, record limits, and provenance.
- **Advisory operational learning tool (`R14`)**: `retrieve_operational_knowledge` is a `read_only`
  (`L0`) typed tool capped at 5 ranked entries. It returns versioned historical corrections and
  recovery patterns alongside `historical_evidence_refs`, leaving `evidence_ids=()` empty so
  historical references can never satisfy `validate_attribution` or bypass live evidence checks.
  Agent reasoning contexts also receive up to 3 compact `learning_advisories` entries.

## Durable execution and rate limiting

The agent worker claims one reasoning step at a time using PostgreSQL leases and persists model
and tool reservations before invocation. Shared provider rate limits (`RPM`, `RPD`, `TPM`, `TPD`)
are persisted atomically in PostgreSQL (`agent_control` row `rl:<provider>`), reconciling
conservative pre-call reservations against provider-reported usage and `x-ratelimit-*` /
`retry-after` headers. Throttled sessions defer cleanly via `next_run_at` before falling back to
`rules` within the same session budget.

Free-tier defaults cap sessions at 12 steps, 12 model calls, 12 tool calls, 5,000 context tokens,
600 completion tokens per turn, 12,000 total provider tokens, and 1 concurrent session over 180
seconds. Checkpoint expiry escalates unattended reviews independently.
