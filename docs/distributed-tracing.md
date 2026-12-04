# Distributed tracing

The API and independent worker export OTLP traces and operational logs through the
existing Collector to Tempo and Loki. Application instrumentation supplies trace
context at the boundaries where work happens. The domain remains independent of
telemetry libraries.

| Pipeline stage | Span | Runtime path |
|---|---|---|
| Collect | `pipeline.collect` | Canonical observation acquisition or replay emission |
| Observe | `pipeline.observe` | Reliability evaluation against canonical observations and policy |
| Correlate | `pipeline.correlate` | Investigation evidence and change collection |
| Attribute | `pipeline.attribute` | Deterministic mechanism and candidate evaluation |
| Decide | `pipeline.decide`, `safety.evaluate`, `safety.revalidate` | Proposal and ordered deterministic safety guards |
| Remediate | `pipeline.remediate.plan`, `pipeline.remediate` | Enqueue and durable Saga advance, with desired state, conditional sync and compensation child spans |
| Verify | `pipeline.verify`, `verify.hold`, `verify.cause_removal`, `verify.symptom_resolution`, `verify.closure_eligibility` | Recovery evidence gates and operator closure |
| Learn | Implemented (Phase 10) | `pipeline.learn`, `learn.validate_correction`, `learn.create_knowledge`, `learn.retrieve_knowledge`, `learn.revalidate_applicability`, `learn.record_recovery_outcome`, `learn.evaluate_dataset` ([Phase 10 validation](verification/phase-10-validation.md)) |

## Correlation and outcomes

- HAProxy forwards W3C `traceparent` to FastAPI. The API exposes `X-Prohori-Instance` and
  `X-Prohori-Trace-Id`. Synchronous calls share a trace and use parent-child spans.
- Linked worker traces start fresh after durable handoff. The queue retains the originating
  span context in existing PostgreSQL records. Investigation links the observation evaluation
  and request, agent steps link investigation and queue, and the Saga links the execution
  request, accepted review or applied revision as applicable. A retry uses its own request
  trace and can return the original Saga and its trace references.
- Trace attributes include the relevant persisted incident, evaluation, investigation, replay,
  session, proposal or Saga reference, the evidence count, policy version, provenance, and
  bounded outcome codes when available at that stage. Stage status and wall-clock start are
  recorded with monotonic duration. Safe refusals remain visible as outcomes with a successful
  execution status. Unexpected failures surface as errors. Cancellation is recorded separately.
- `agent.tool` records actual gateway authorization and tool execution, with registered tool,
  session, step, provider, evidence count and outcome when available. Protective rejections
  carry their reason. `gen_ai.chat` records actual Groq, OpenAI-compatible, rules or fault
  adapter calls. The runtime records provider and model metadata, error or limit classification,
  and observed or estimated usage in distinct fields. Rules calls omit LLM usage fields.
  `agent.fallback` records activation. The trajectory remains the authoritative audit history.
- The export and read schemas allow specific operational fields and the original remote span
  relationship. Trace attributes exclude operator credentials, tool arguments, provider
  prompts, hidden reasoning and raw telemetry. Metrics continue using bounded route templates
  and labels. The trace buffer and export batches are bounded, so a telemetry interruption
  can result in missing spans while application work continues.

## Exact lookup and sampling

`GET /api/v1/platform/traces/{identity}` looks up a 32-character lowercase trace ID in
Tempo through `LiveTraceQuery`. It returns `trace_id`, `truncated` and typed span records
with resource service and instance, parent and link IDs, duration in nanoseconds, status,
outcome and allowed attributes. The existing frontend client exposes `api.operationalTrace`.
HTTP 404 covers sampled-out, missing or unavailable-yet operational traces. A malformed
identity returns 422 and an unavailable backend returns 503. For recent writes, use a bounded
retry of exact lookup. Tempo search has its own visibility window and can lag exact retrieval.
Filter searches to the observation window. Tempo's search without a time range covers
recent live data. [Tempo HTTP API](https://grafana.com/docs/tempo/latest/api_docs/#search)

The Collector retains error traces and a 10% baseline sample. A second policy retains
operational spans marked by `PROHORI_TRACE_ACCEPTANCE=true` in the isolated development
profile. It marks actual stages and commands. Routine read and worker poll roots
continue using baseline sampling. Linked traces can make different sampling decisions
under that policy.
Treat an emitted trace ID as a correlation reference, with availability determined by
sampling, export and retention. The isolation overlay enables the acceptance policy for
the demo and uses the same Collector protocol and Tempo query adapter as the main application.

See [Phase 8.1 trace evidence](verification/phase-8.1-validation.md#distributed-tracing).
The propagation and provider fields follow the relevant protocol conventions.
[W3C Trace Context](https://www.w3.org/TR/trace-context/),
[OTLP](https://opentelemetry.io/docs/specs/otlp/) and
[OpenTelemetry GenAI spans](https://opentelemetry.io/docs/specs/semconv/gen-ai/).
