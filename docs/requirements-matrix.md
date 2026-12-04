# Requirements Matrix

Status is intentionally conservative. Phase 2 proves a real telemetry vertical slice; it does not
claim later business calculations or official fixture acceptance.

| Req | Mandatory outcome | Planned module | Phase | Status |
|---|---|---|---:|---|
| R1 | Honest edge SLI, exclusions, budget and multi-window burn | `domain/slo`, Observe stage | 3 | partial: canonical replay and policy recomputation verified; no continuous live request coverage producer |
| R2 | Object/field/value/change attribution with metric, log and trace evidence | `domain/attribution`, Reasoning port | 5 | Partial: entity and port contracts |
| R3 | Blast radius, retry amplification and measured severity | `domain/slo/detection.py` | 3 | partial: directed reachability, route and merchant impact, retry arithmetic and measured severity; replica completeness and advanced scenarios remain |
| R4 | Ordered recovery ladder and safety classification | `domain/safety`, `application/saga` | 6 | Partial: policy/model foundation |
| R5 | Approved, idempotent, reversible execution and audit | Remediation port, event/outbox stores | 7 | Partial: contracts, live schema and idempotency/outbox transaction tests |
| R6 | Full injected chain, failure escalation and verified human closure | Verify stage, scenario runner | 9 | Partial: lifecycle rule only |
| R7 | Real OTel Collector into metrics/logs/traces backends | `adapters/telemetry`, `infrastructure/otel` | 2 | Implemented: real ingestion/retrieval integration test |
| R8 | 72h evaluator, four tiers, gaps, latency/merchant/low-traffic policies | `domain/slo`, Observe adapters | 3 | partial: stored counter, latency, merchant, budget and rule export paths; live ingestion and full-history stack validation remain |
| R9 | Query and join evidence with bounded load and explicit gaps | telemetry ports, Correlate stage | 4 | Partial: live/fixture ports, exact IDs, bounded queries and gaps implemented; broader scenarios remain |
| R10 | Mechanism attribution across four change sources and variants | attribution strategies/adapters | 5 | Planned |
| R11 | Git-native remediation Saga through PR, approval, CI and sync | `application/saga`, `adapters/git` | 7 | Partial: boundary only |
| R12 | Cause removed and symptom resolved, separately, with hold | Verify stage | 9 | Partial: typed result/config |
| R13 | Platform self-observability, own SLO and dead-man switch | OTel instrumentation, alerts | 10 | Partial: API/Collector metrics and health; own SLO/dead-man alert pending |
| R14 | Calibration, post-incident review and correction reuse | Learn stage | 11 | Partial: correction entity/schema |
| R15 | Bounded typed-tool agent with human checkpoints and trajectory | `application/agent`, reasoning adapters | 8 | Partial: budgets/trajectory schema |
| R16 | Input/tool/output/policy/budget guardrails outside model | `domain/guardrails` | 8 | Partial: budget/safety foundation |
| R17 | 2+ APIs behind local load balancer, separate worker, shared state | compose/HAProxy/deployment | 10 | Partial: verified shared store, API and separate worker; multi-instance HAProxy pending |

## Scenario coverage plan

| Scenarios | Focus | Planned phase | Current status |
|---|---|---:|---|
| A-D | Pool collapse, canary, shedding, retry amplification | 3-6 | Partial: specification-derived Scenario A replay; B-D and calculations pending |
| E-H | Pod scope, human ownership, controller conflict, failed remediation | 6-9 | Planned |
| I-L | Multiple/delayed/non-Git/non-mesh causes | 5 | Planned |
| M-P | Metastability, gray failure, alert storm, blind spots | 3-9 | Planned |
| Q-R | Prompt injection and faulty model | 8 | Planned |

No organizer fixture directory was present. Scenario A is labeled `specification-derived`; no
official scenario acceptance is claimed.
