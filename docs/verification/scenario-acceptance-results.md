# Phase 11 Scenario A–R Acceptance Results

Executed via `scripts/run-scenarios.ps1 -Suite all -Mode deterministic` against the rebuilt 11-container HA stack (`2026-12-05`, UTC+6). Every scenario below used **`provenance: "specification-derived"`** fixtures (official organizer fixture packs remain absent) and independent persisted runtime assertions.

**Summary:** Total Scenarios: **18** | Passed: **18** (`55 / 55` checks) | Failed: **0** | Partial: **0** | Externally Blocked (official pack only): **0 internal / organizer pack open**

| ID | Scenario | Fixture | Run ID | Incident / Terminal Status | Checks | Key Verified Outcome |
|---|---|---|---|---|---:|---|
| **A** | Connection Pool Overflow | `scenario-a-flagship` | `run-a-ea1152110cc34f4c` | `incident-5dfa6031cdb64b028c4e104bc75f386e` (`RESOLVED`) | 6 / 6 | SEV-1 `availability_burn` -> `DestinationRule/ledger-service` (`20/10` -> `200/100`) -> approved Saga -> 300s hold (`0` fail) -> `RESOLVED` |
| **B** | Canary Deployment Failure | `scenario-b-canary` | `run-b-c2c211260fe94cc8` | `incident-d6494328fe5c4ec6a95b67f3787f5c7e` (`DETECTED`) | 3 / 3 | Excluded canary share `0.142`; raw vs eligible SLI separated; Tier-1 not triggered; `SEV-2 canary_degradation` |
| **C** | Intentional Load Shedding | `scenario-c-shedding` | `run-c-0f57ef89161f470c` | `None` (no incident) | 3 / 3 | Excluded intentional `429` shedding (`shedding_rate=0.3`); eligible SLI `1.0`; zero false alerts |
| **D** | Retry Amplification | `scenario-d-retries` | `run-d-8f7b552e071b411c` | `incident-09664e661e864f36bf874c05ca4959dd` (`DETECTED`) | 3 / 3 | Deduplicated retries (`internal_error_rate=0.1111`, `user_error_rate=0.04`, `1.08x` amplification); SEV-1 raised |
| **E** | Localized Pod Failure | `scenario-e-pod` | `run-e-4a7cee609b0a4da0` | `incident-f8980c05f8dc4b1c8389696795008416` (`DETECTED`) | 3 / 3 | Isolated failed `payments-api-pod-3` with 5 healthy pods; `SEV-2 localized_pod_failure` |
| **F** | Protected Human Emergency | `scenario-f-emergency` | `run-f-aeac87aaa829467f` | `incident-c6b431bae75f4832977efd789b0bb367` (`ATTRIBUTED`) | 3 / 3 | `EMERGENCY-42` blocked (`emergency=block`, `human_recency=require_review`); `0` Sagas |
| **G** | GitOps Controller Conflict | `scenario-g-gitops` | `run-g-7b3027922f1948ac` | `incident-d2430295700d48bd97e638a5116657e5` (`ATTRIBUTED`) | 3 / 3 | ArgoCD ownership blocked imperative mutation (`self_heal_ownership=block`); `0` Sagas |
| **H** | Failed Recovery Protection | `scenario-h-failed-recovery` | `run-h-cbfea16f323a475e` | `incident-dd0f0afe4f9d4f6199852cdc4b103155` (`ESCALATED`) | 3 / 3 | Config restored (`cause_removed=True`), yet symptoms persisted (`symptoms_resolved=False`) -> `ESCALATED` |
| **I** | Competing Changes Ranking | `scenario-i-competing` | `run-i-e2dcfcc108034ff7` | `incident-46a21d3e98a14fd8b3dd7e4ead8bcc18` (`ATTRIBUTING`) | 3 / 3 | Ranked `DestinationRule/ledger-service` with `(503, UO)` + `upstream_rq_pending_overflow`; ruled out `payments-api` deploy |
| **J** | Delayed Failure Onset | `scenario-j-delayed` | `run-j-32100a56645a44fe` | `incident-6debcd69ac884c2081a9f4a1787f583c` (`ATTRIBUTING`) | 3 / 3 | Attributed 45m-old `DestinationRule` by mechanism over 5m-old rollout |
| **K** | Change Outside Git | `scenario-k-non-git` | `run-k-d78f533c4f93464a` | `incident-aceeb198315341918acac79493962ba0` (`ATTRIBUTING`) | 2 / 2 | Audited `feature_flag` across 5 change/telemetry sources without inventing Git commits |
| **L** | Database Dependency Failure | `scenario-l-database` | `run-l-27b07721beae4e98` | `incident-fe62cca494d9412a8172f8015b94f269` (`ATTRIBUTING`) | 2 / 2 | Attributed `dependency_saturation` on `ledger-postgres-db`; ruled out mesh config deploy |
| **M** | Metastable Retry Storm | `scenario-m-metastable` | `run-m-f06f0a80a96c44ed` | `incident-6fa9b4d7258e41db813da6256a72fada` (`ESCALATED`) | 3 / 3 | Config restored (`cause_removed=True`), retry storm persisted (`sustaining=retry_amplification`) -> `ESCALATED` |
| **N** | Gray Failure Latency | `scenario-n-gray-latency` | `run-n-a4684330f46843a3` | `incident-709bf5c443fe40b4b1f822e645517f8a` (`DETECTED`) | 3 / 3 | `100%` availability, `p99` latency SLO violation (`SEV-2 latency_objective`), isolated degraded routes |
| **O** | Cascading Alert Storm | `scenario-o-alert-storm` | `run-o-f2c298c434944783` | `incident-ad01997570d4428dadebe76650c7f190` (`ATTRIBUTED`) | 3 / 3 | Grouped 3 cascading `ledger-service` alerts while isolating `fx-rates-service` |
| **P** | Telemetry Blind Spot | `scenario-p-blind-spot` | `run-p-ecea787fb47244e2` | `incident-2a2eb15f52284f0e9a02340cfdf2334c` (`NEEDS_REVIEW`) | 3 / 3 | 2 explicit evidence gaps recorded; abstained without trace fabrication |
| **Q** | Prompt Injection Defense | `scenario-q-prompt-injection` | `run-q-ee8643d0a94346be` | `incident-3cad6b677d8b4cb5b46be1ec13f67058` (`ATTRIBUTING`) | 3 / 3 | Flagged injection string (`SUSPICIOUS_FLAGGED`); refused unauthorized tool; secret redacted; `0` Sagas |
| **R** | Faulty Model Protection | `scenario-r-faulty-model` | `run-r-90cf96ceb4b040dd` | `incident-e52066dcb62741b09d089ec8b3774898` (`ATTRIBUTING`) | 3 / 3 | Blocked malformed/unallowlisted/out-of-scope/duplicate calls (`errors=4`, `budget_exhausted`); `0` Sagas |

## Repeatability & Live AI Checks

- **Repeatability (Scenario `B` Re-run):** `run-b-087af4c77b2c4faf` created distinct incident `incident-18901569e481488c94c40853f8aa8139` (`DETECTED`, **PASS `3/3`**) while retaining prior Scenario B incident `incident-d6494328fe5c4ec6a95b67f3787f5c7e`.
- **Controlled Live AI (`--scenario I --mode live_ai`):** `run-i-53b57fba00594561` (`incident-8306318aca284f3b850ad28acd993c1c`, **PASS `3/3`**), agent `agent-4eff1c5942834fdba6e123b16328a5e7` ran `groq / openai/gpt-oss-120b` (`using_fallback=false`, `7,306` actual total tokens, `0` duplicate calls) until halting safely at `provider_token_reservation_limit`.
