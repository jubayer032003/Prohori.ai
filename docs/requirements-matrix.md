# Requirements Matrix

Phase 3 core functionality is verified and available for Phase 4 development. Advanced acceptance
remains tracked in [deferred acceptance](deferred-acceptance.md).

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
| R9 | Query and join evidence with bounded load and explicit gaps | telemetry ports, Correlate stage | 4 | partial: bounded exact request/trace/span joins and persisted source coverage; live exemplar and variant verification open |
| R10 | Mechanism attribution across four change sources and variants | attribution strategies/adapters | 4 | partial: four source searches and mechanism-specific ranking verified for development inputs; native integrations and complete variant checks open |
| R11 | Git-native remediation Saga through PR, approval, CI and sync | PostgreSQL simulator, `adapters/git` | 7 | partial: persisted simulated review/CI/sync and real isolated Git preview; automated Git merge and remote PR open |
| R12 | Cause removed and symptom resolved, separately, with hold | Verify stage | 9 | partial: deployed exact applied state and independent 300-second symptom hold verified; controller-native mechanism proof, sustaining-failure analysis and scope variants remain open |
| R13 | Platform OTel, own SLO and dead-man switch | Platform health API, independent probe and alert rules | 8–8.1 | partial: three local alerts and linked Tempo traces for seven implemented stages, actual tools and provider calls verified. Learn, sustained SLO coverage and external notification remain open. |
| R14 | Calibration, post-incident review and correction reuse | attribution review, Learn stage | 11 | partial: operator review history and versioned corrections; calibration and reuse open |
| R15 | Bounded typed-tool agent with human checkpoints and trajectory | `application/agent`, Reasoning port | 5.1 | partial: durable loop, typed tool registry, Groq Cloud (`openai/gpt-oss-120b`) live verification, OpenAI transport, shared rate limiting, request-driven evidence refresh, control policy and human checkpoints. Official organizer fixture acceptance remains open. |
| R16 | Input/tool/output/policy/budget guardrails outside model | `application/agent/tools.py`, `domain/safety` | 6–8 | partial: independent agent gateway, token reservations and operational guard chain; live authority and organizer acceptance remain open |
| R17 | Two API replicas with active checks, separate worker, shared store | HA Compose overlay and PostgreSQL | 8–8.1 | implemented: Part II replica-loss test verified one cross-replica Saga and one authorized mutation, with shared outbox and recovered service. Compatible application-image rollback also verified. The broader Section 14A controller path is tracked in DEFER-016. |

See the [Phase 8.1 validation record](verification/phase-8.1-validation.md) for the measured
R13 and R17 scope and the Phase 9 API handoff.

## Scenario coverage plan

| Scenarios | Focus | Planned phase | Current status |
|---|---|---:|---|
| A-D | Pool collapse, canary, shedding, retry amplification | 3-6 | Partial: specification-derived Scenario A replay; B-D and calculations pending |
| E-H | Pod scope, human ownership, controller conflict, failed remediation | 6-9 | Planned |
| I-L | Multiple/delayed/non-Git/non-mesh causes | 4 | partial: competing and delayed changes replayed; feature flag and database cause covered by unit cases |
| M-P | Metastability, gray failure, alert storm, blind spots | 3-9 | partial: Phase 3 latency and Phase 4 blind-spot replay; sustaining retry and alert grouping open |
| Q-R | Prompt injection and faulty model | 8 | Planned |

No organizer fixture directory was present. Scenario A is labeled `specification-derived`; no
official scenario acceptance is claimed.
