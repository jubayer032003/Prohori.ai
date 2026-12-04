# Reasoning providers

`PROHORI_REASONING_PROVIDER=rules` runs a deterministic strategy over actual investigation results.
It retrieves metric, log, trace and change evidence before comparing candidates. Missing or
competing evidence can lead to abstention or review. This mode needs no external credentials.

`PROHORI_REASONING_PROVIDER=openai` uses one structured function call per Chat Completions turn.
Set `PROHORI_LLM_MODEL` to a tool-capable model and provide `OPENAI_API_KEY` or
`PROHORI_LLM_API_KEY` privately on the server. The adapter uses the fixed OpenAI API host.
Allow only investigations whose telemetry may be sent to the configured provider. Readiness
shows configuration and the most recent observed provider result separately. Mocked HTTP
transport tests exercise response validation, authentication failures and rate limiting.

`PROHORI_REASONING_PROVIDER=fault` selects synthetic development frames from
`fixtures/agentic/llm-faults.json`. Set `PROHORI_REASONING_FAULT_PROFILE` to `mixed`, `loop`,
`prompt-injection`, `unavailable`, `timeout` or `rate-limited`. The normal gateway processes the
fault frames. `PROHORI_REASONING_FALLBACK=true` permits a charged next turn with rules after a
provider is unavailable or times out. Malformed replies use a bounded error allowance.
