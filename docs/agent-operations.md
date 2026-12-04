# Agent operations

Upgrade Alembic to `20261204_0007`, configure `.env`, and run the backend, worker and frontend.
Open **AI Agent**, enter the private demo operator token, select a detected incident and start an
investigation. New sessions use persisted autonomy, initially L0 by default.

## Provider configuration

- **Groq Cloud (recommended for live LLM)**: Set `REASONING_PROVIDER=groq`, `GROQ_API_KEY`
  (private), `LLM_BASE_URL=https://api.groq.com/openai/v1`, `LLM_MODEL=openai/gpt-oss-120b`,
  `LLM_REASONING_EFFORT=low`, and `LLM_FALLBACK_PROVIDER=rules`.
- **Rules (offline / deterministic)**: Set `PROHORI_REASONING_PROVIDER=rules`.
- **OpenAI (optional)**: Set `PROHORI_REASONING_PROVIDER=openai`, `PROHORI_LLM_MODEL`, and
  `OPENAI_API_KEY`.
- **Automatic queuing**: Set `PROHORI_AGENT_AUTO_SEVERITIES=["SEV-1"]` to queue qualifying
  operator-notifiable live incidents; leave empty for manual starts.

## Observability and controls

Session history shows model-call reservations, provider/model identity, actual vs. estimated token
usage, compaction metadata, validated arguments, results, evidence references, rate-limit backoffs,
and refusals. `GET /metrics` exposes aggregate agent counters (`model_calls_total`,
`tool_calls_total`, `rate_limited_total`, `context_compactions_total`, `fallbacks_total`,
`reported_input_tokens_total`, `reported_output_tokens_total`, `reported_reasoning_tokens_total`,
`reported_total_tokens_total`, `estimated_input_tokens_total`, and duration totals) with no
high-cardinality incident or session labels.

At a checkpoint, approve or reject the proposal, select a supported attribution correction, or ask
for more evidence. Reviews are versioned and authenticated. Emergency stop pauses a claimed session
at the next checked boundary and immediately enforces effective L0.

Both HA API replicas read the same agent controls, durable trajectory and provider budgets.
Use the platform health view to inspect worker freshness. Provider configuration alone does
not establish provider availability. Existing fault-adapter tests exercise degraded behavior
without consuming live inference quota.
