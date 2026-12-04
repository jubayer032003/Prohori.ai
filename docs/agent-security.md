# Agent security

Provider messages separate trusted system instructions and tool definitions from untrusted
incident facts and tool results (`trust: "untrusted_data"`). Known credential patterns and
sensitive fields are redacted before persistence or external transmission. Suspicious evidence
can appear in the audit trail as data (`suspicious_evidence: true`) without redefining tools or
policies. Provider output can choose only one registered tool per turn. Unsupported argument keys,
requests outside the service or evidence scope, invented evidence, and unauthorized tools are
refused by the independent deterministic gateway.

## Provider endpoint & credential protection

- External provider URLs are validated against an HTTPS host allowlist (`api.groq.com` for Groq,
  `api.openai.com` for OpenAI). Arbitrary destinations, plaintext HTTP, userinfo, and query strings
  are rejected so server-side credentials cannot be exfiltrated.
- Provider API keys (`GROQ_API_KEY`, `OPENAI_API_KEY`, `PROHORI_LLM_API_KEY`) are held server-side
  in `SecretStr`, excluded from readiness endpoints, API responses, logs, trajectories, and frontend
  bundles.
- Private model chain-of-thought is suppressed (`include_reasoning: false` for Groq) and never
  persisted or returned to clients.

## Control-plane authority & kill switch

The operator control record is consulted before reserving a model call, before reserving a tool,
and when committing results or a proposal. The emergency kill switch immediately exposes effective
L0 and invalidates any in-flight control version. An already-transmitted external HTTP request
cannot be retroactively unsent, but its response cannot authorize a subsequent tool call or
produce a proposal once the switch is active.

Sessions start with an autonomy ceiling. A later control change cannot silently raise the authority
of an already-queued session. Approvals expire without authority to act. L1 permits review-only
proposals. Infrastructure execution is scheduled for Phase 7.

An external provider turn reserves estimated input plus maximum completion before dispatch. A
reported total reconciles that reservation. Uncertain calls retain their charge, and a provider
overage stops the session before the returned tool is authorized. The provider's tokenizer can
still report an overage for a request already sent.
