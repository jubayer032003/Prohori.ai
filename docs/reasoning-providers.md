# Reasoning providers

PROHORI.AI selects a `Reasoning` port implementation in `bootstrap.py`:

- **`REASONING_PROVIDER=groq`** (or `PROHORI_REASONING_PROVIDER=groq`): Connects to Groq Cloud's
  OpenAI-compatible Chat Completions API at `https://api.groq.com/openai/v1` (allowlisted host
  `api.groq.com`). Primary model: `openai/gpt-oss-120b` (`LLM_MODEL`), optional smaller model
  `openai/gpt-oss-20b` (`GROQ_FALLBACK_MODEL`), reasoning effort `low` (`LLM_REASONING_EFFORT`),
  and `include_reasoning: false` so private chain-of-thought is never persisted or returned.
  Uses multi-turn `assistant` (`tool_calls` with `tool_call_id`) and `tool` (`tool_call_id`)
  messages with `trust: "untrusted_data"` wrappers. Parses provider `usage` (input, output,
  and reasoning tokens) and `x-ratelimit-*` / `retry-after` headers, backed by durable PostgreSQL
  rolling-window rate limiting (`RPM`, `RPD`, `TPM`, `TPD`). Set `GROQ_API_KEY` privately on the
  server; never expose it to the frontend, logs, trajectories, or Git.
- **`PROHORI_REASONING_PROVIDER=openai`**: Retains the OpenAI Chat Completions adapter against
  allowlisted `api.openai.com`. Set `PROHORI_LLM_MODEL` and `OPENAI_API_KEY` (or
  `PROHORI_LLM_API_KEY`) privately on the server.
- **`PROHORI_REASONING_PROVIDER=rules`**: Deterministic strategy over actual investigation results
  requiring no external credentials or LLM tokens. Serves as the controlled fallback when
  `PROHORI_REASONING_FALLBACK=true` and `LLM_FALLBACK_PROVIDER=rules`.
- **`PROHORI_REASONING_PROVIDER=fault`**: Synthetic development frames from
  `fixtures/agentic/llm-faults.json` (`mixed`, `loop`, `prompt-injection`, `unavailable`,
  `timeout`, `rate-limited`). Available only when `PROHORI_ENVIRONMENT=development`.

## Readiness and fallback semantics

`GET /api/v1/agent/providers` and `GET /api/v1/agent/status` distinguish configuration from live
operational readiness (`not_configured`, `configured`, `operational`, `rate_limited`,
`authentication_failure`, `unavailable`) and expose the shared rate-limit window state.
Transient rate limits defer the next step via `next_run_at` within the session deadline before
falling back to `rules` inside the same session budget. Rules execution never reports external
LLM token consumption.

## External provider data privacy

When `groq` or `openai` is active, only scoped, sanitized incident summaries, compact tool schemas,
and compacted tool outputs for the active incident are transmitted externally. Known credential
patterns and sensitive fields are redacted before serialization. Use fictional or approved
demonstration telemetry when verifying external providers.
