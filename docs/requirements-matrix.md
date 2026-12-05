# Requirements Matrix

Phase 3 core functionality is verified and available for Phase 4 development. Advanced acceptance
remains tracked in [deferred acceptance](deferred-acceptance.md).

## External Application Integration (minimal backward-compatible layer)

| Capability | Status | Evidence / limitation |
|---|---|---|
| Connected application registry & key lifecycle | implemented | Alembic `20261205_0014`, `SqlIntegrationStore`, SHA-256 `ph_live_...` one-time keys, revoke/regenerate/disable via `X-Operator-Token` + `Idempotency-Key` |
| Authenticated OTLP/HTTP metrics/logs/traces & isolation | implemented | Protobuf/JSON/gzip bounded decompression, forged `prohori.*` stripping, distinct `canonical_app_service_id`, live HAProxy -> Collector -> Prometheus/Loki/Tempo retrieval verified |
| Automatic discovery, SLO evaluation & incident detection | implemented | Connected apps appear in `services`, evaluated by `Monitor` + `ReliabilityService` (official 4-tier burn preserved + explicit `short_window_error_rate_threshold`), auto-incident verified on live DemoShop `HTTP 500` traffic |
| AI investigation & observed recovery | implemented | Existing `AgentRuntime` executes scoped tool calls (`openai/gpt-oss-120b` + `rules` fallback) and abstains honestly without code/git change history; `verify-recovery` + scheduled windows observe post-fix `sli=1.0`, `error_rate=0.0` (source-code cause removal remains external) |
| Independent Node.js DemoShop (`examples/demoshop`) | implemented | `4/4` `node --test` unit/protocol tests + live end-to-end execution on `http://localhost:3001` (`F:\DemoShop` does not exist on host) |
| Minimal frontend integration (`#integrations` + shared console) | implemented | **Connect Application** flow, masked keys, SDK config, Overview CTA, Reliability/Evidence `[App]` labels, Incident AI/Verification controls verified in Vitest + Vite build + live browser walkthrough |

| Req | Mandatory outcome | Planned module | Phase | Status |
|---|---|---|---:|---|
| R1 | Honest edge SLI, exclusions, budget and multi-window burn | `domain/slo`, Observe stage | 3 | partial: verified core. DEFER-002, DEFER-003 and DEFER-004 remain open |
| R2 | Object/field/value/change attribution with metric, log and trace evidence | `domain/attribution`, Attribute stage | 4 | partial: exact supported proposals and abstention verified on development inputs; full live and variant acceptance open |
| R3 | Blast radius, retry amplification and measured severity | `domain/slo/detection.py` | 3 | partial: verified core. DEFER-002, DEFER-003 and DEFER-004 remain open |
| R4 | Ordered recovery ladder and safety classification | `domain/safety`, `application/safety_authority.py` | 6 | partial: ordered chain and exact field-restoration authorization using simulated state; broader actions and live authority remain open |
| R5 | Approved, idempotent, reversible execution and audit | Safety authority, Remediation port, event/outbox stores | 7 | partial: deployed digest-bound authorization and idempotent conditional sync verified in the isolated development stack; live execution remains open |
| R6 | Full injected chain, failure escalation and verified human closure | Remediation Saga and existing lifecycle | 7–9 | partial: deployed SEV-1 detection through named development closure verified; full injected scenario acceptance open |
| R7 | Real OTel Collector into metrics/logs/traces backends | `adapters/telemetry`, `infrastructure/otel` | 2 | Implemented: real ingestion/retrieval integration test |
| R8 | 72h evaluator, four tiers, gaps, latency/merchant/low-traffic policies | `domain/slo`, Observe adapters | 3 | partial: verified core and canonical historical replay. DEFER-001 through DEFER-004 remain open |
| R9 | Query and join evidence with bounded load and explicit gaps | telemetry ports, Correlate stage | 4, 9 | partial: bounded exact request/trace/span joins and persisted source coverage, surfaced in Evidence Explorer and Distributed Trace Waterfall; live exemplar and variant verification open |
| R10 | Mechanism attribution across four change sources and variants | attribution strategies/adapters | 4 | partial: four source searches and mechanism-specific ranking verified for development inputs; native integrations and complete variant checks open |
| R11 | Git-native remediation Saga through PR, approval, CI and sync | PostgreSQL simulator, `adapters/git` | 7 | partial: persisted simulated review/CI/sync and real isolated Git preview; automated Git merge and remote PR open |
| R12 | Cause removed and symptom resolved, separately, with hold | Verify stage | 9 | partial: deployed exact applied state, independent 300-second recovery hold, sustaining-failure escalation (Scenarios A, H, M), and dedicated Recovery Verification console verified in isolated simulator; external controller proof and live load remain open |
| R13 | Platform OTel, own SLO and dead-man switch | Platform health API, independent probe and alert rules | 8–9 | partial: three local alerts, linked Tempo traces for all eight stages (including `pipeline.learn`), actual tools/provider calls, Platform Health UI, and immutable Audit History (`/api/v1/platform/audit-events`) verified; external notification delivery remains open |
| R14 | Calibration, post-incident review and correction reuse | `domain/learning.py`, `application/learning.py`, `adapters/persistence/learning.py`, Learn stage | 10 | implemented (specification-derived development acceptance; `No model retraining performed`; official organizer fixtures and large-sample probability calibration remain open): versioned `operational_knowledge` (Alembic `20261205_0012`), anti-poisoning correction validation, bounded cross-incident retrieval (`learning_retrievals`), `retrieve_operational_knowledge` agent tool, recovery outcome reuse, deterministic `kolapata-eval-v1` evaluation (`learning_evaluations`), `pipeline.learn` / `learn.*` OTel spans, `/metrics` counters, and Learning & Calibration console verified |
| R15 | Bounded typed-tool agent with human checkpoints and trajectory | `application/agent`, Reasoning port | 5.1–10 | partial: durable loop, typed tool registry (including `retrieve_operational_knowledge`), Groq Cloud (`openai/gpt-oss-120b`) live verification, OpenAI transport, shared rate limiting, request-driven evidence refresh, per-session fault modes (`Q`/`R`), control policy and human checkpoints. Official organizer fixture acceptance remains open. |
| R16 | Input/tool/output/policy/budget guardrails outside model | `application/agent/tools.py`, `domain/safety`, `domain/learning.py` | 6–10 | implemented for development scenarios: prompt-injection flagging & redaction (Scenario Q), anti-poisoning learning rationale checks (`detect_suspicious_rationale`), non-allowlisted/invalid/limit-exceeding/out-of-scope rejection (Scenario R), token reservations and 13-guard operational chain; external production authority remains open |
| R17 | Two API replicas with active checks, separate worker, shared store | HA Compose overlay and PostgreSQL | 8–8.1 | implemented: Part II replica-loss test verified one cross-replica Saga and one authorized mutation, with shared outbox and recovered service. Compatible application-image rollback also verified. The broader Section 14A controller path is tracked in DEFER-016. |

See the [Phase 8.1 validation record](verification/phase-8.1-validation.md),
[Phase 9 validation record](verification/phase-9-validation.md),
[Phase 10 validation record](verification/phase-10-validation.md),
[Phase 11 validation record](verification/phase-11-validation.md),
[Final R1–R17 acceptance matrix](verification/requirements-final-acceptance.md), and
[Scenario A–R acceptance report](SCENARIO-ACCEPTANCE.md) for measured scope.

- **Phase 11 Note:** `R7`, `R8`, `R9`, `R14`, and `R16` achieved **`VERIFIED`** status internally; remaining external dependencies (`DEFER-004`/`009` official fixtures, `DEFER-010`/`016` remote GitHub PR + controller-native R5/GitOps, `DEFER-015` external Slack/Discord/email webhook secrets, `DEFER-002` production-scale traffic) keep their mapped requirements cleanly documented as `PARTIALLY_IMPLEMENTED` in [requirements-final-acceptance.md](verification/requirements-final-acceptance.md).

## Scenario coverage plan

| Scenarios | Focus | Planned phase | Current status |
|---|---|---:|---|
| A-D | Pool collapse, canary, shedding, retry amplification | 3-9 | Implemented (specification-derived): all 4 scenarios pass automated E2E acceptance (`6/6` for A to `RESOLVED`; `3/3` each for B, C, D) |
| E-H | Pod scope, human ownership, controller conflict, failed remediation | 6-9 | Implemented (specification-derived): all 4 scenarios pass automated E2E acceptance (`3/3` each; F & G blocked safely, H escalated to `ESCALATED`) |
| I-L | Multiple/delayed/non-Git/non-mesh causes | 4-9 | Implemented (specification-derived): all 4 scenarios pass automated E2E acceptance (`3/3` for I, J; `2/2` for K, L) |
| M-P | Metastability, gray failure, alert storm, blind spots | 3-9 | Implemented (specification-derived): all 4 scenarios pass automated E2E acceptance (`3/3` each; M escalated, O grouped, P `NEEDS_REVIEW`) |
| Q-R | Prompt injection and faulty model | 8-9 | Implemented (specification-derived): both pass automated E2E acceptance (`3/3` each; Q flags injection & redacts secret, R blocks faulty calls) |

No organizer fixture directory is present. All 18 scenario packs (`A–R`) are explicitly
labeled `specification-derived` development fixtures; no official organizer fixture
acceptance is claimed.
