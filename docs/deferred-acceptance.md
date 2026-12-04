# Deferred Phase 3 acceptance

Phase 4 development is authorized on the verified Phase 3 core. These items remain open.
Close each item only after its acceptance evidence is recorded in the requirements matrix.

| ID | Requirement mapping | Current implementation and limitation | Dependencies | Acceptance criteria | Target |
|---|---|---|---|---|---|
| DEFER-001 | R7, R8, R9 | The 72-hour counter and 30-day budget histories were verified using canonical PostgreSQL replay. External-store historical backfill has no end-to-end acceptance evidence. | Supported historical ingestion, backend retention and timestamp configuration, isolated dataset with known counts | Backfill the labeled history through the external telemetry stores. Retrieve and reconcile the samples with canonical observations, demonstrate gaps and counter resets, and verify all four tiers and budget results. | Phase 11 |
| DEFER-002 | R1, R3, R8, R13, R17 | Phase 8 measured a two-service pilot. Sustained multi-service capacity and recovery under load remain unverified. | Representative multi-service traffic, explicit coverage feeds, declared load and latency targets, resource monitoring | Sustain the agreed load over the agreed duration with multiple services and policies. Record throughput, lag, resource usage, evidence loss or duplication, incident deduplication, notification delivery and recovery under worker and backend faults. | Phase 11 |
| DEFER-003 | R1, R3, R8, R9 | Corrected A/B/D arithmetic, gray failure, merchant degradation and replica scope have development evidence. The full variant matrix has not run end to end. | Versioned development fixtures and expected results covering the official scenario variants, repeatable runner | Run each Phase 3-relevant development variant through the intended application path. Record parameters, coverage, classifications, evidence IDs and results, including missing and contradictory observations. | Phase 11 |
| DEFER-004 | R1, R3, R7, R8, R9 | Specification-derived and synthetic fixtures are available. The organizer pack is unavailable and official acceptance remains externally blocked. | Organizer release, provenance and checksums, fixture format validation | Import the official pack without changing original records, execute the applicable acceptance scenarios, and report official results separately from development results. | Pending external availability |

## Deferred Phase 4 acceptance

| ID | Requirement | Open acceptance | Dependencies and evidence required | Target |
|---|---|---|---|---|
| DEFER-005 | R2 | Exact attribution variants beyond the verified overflow path | Versioned variants with expected field/value/evidence sets. Run them through the unchanged deterministic validator and audit correct abstention. | Phase 11 |
| DEFER-006 | R9 | Live exemplars and backend-native evidence navigation | Query real exemplar-capable instrumentation. Verify links reopen the original query, time and locator and preserve sampled-out and missing cases. | Phase 11 |
| DEFER-007 | R10 | Wider reporter and mechanism variants | Exercise HTTP/2, ambient waypoint and synthetic partial ejection cases with independent expected classifications. | Phase 11 |
| DEFER-008 | R3, R10, R12 | Sustaining retry analysis and shared-cause alert grouping | A change removal with persistent retry load, and expanded topology with unrelated controls. Verify cause/symptom separation and defensible grouping with original histories intact. | Phases 9 and 11 |
| DEFER-009 | R2, R3, R9, R10 | Official organizer attribution fixtures | Obtain released organizer fixtures. Preserve checksums and run the applicable attribution scenarios and withheld variants. | Pending external availability |

## Phase 6 handoff

Pure-Groq successful attribution within the reconciled provider reservation budget remains a
Phase 5 optimization acceptance item. Preserve the hybrid Groq/rules record as such. A repeat
requires an approved development run with measured provider usage and no fallback.

## Deferred Phase 7 acceptance

| ID | Requirement | Current implementation and limitation | Dependencies and acceptance criteria | Target |
|---|---|---|---|---|
| DEFER-010 | R4, R5, R11 | Durable development Saga and local Git review preparation are verified separately. Remote review, CI, merge, sync and controller reconciliation remain open. | Use explicitly approved disposable infrastructure and scoped identities. Verify the real PR, independent review, required checks, conditional merge, desired/applied state and audit links. Exercise retry, stale revisions and compensation without mutating an unrelated target. | Phase 7 follow-up |
| DEFER-011 | R3, R6, R12 | Separate configuration and SLO hold checks exist. Mechanism evidence, full H/M/N variants, and detailed merchant/replica acceptance remain open. | Use versioned development scenarios and independent mechanism, retry and scoped symptom observations. Record cause, symptoms, coverage and hold results, and keep incidents open when verification fails. | Phases 9 and 11 |
| DEFER-012 | R5, R11, R12 | Saga evidence and lifecycle events are durable. Dedicated Saga notifications, operational metrics and sustained load acceptance remain open. | Verify delivery, duplicate suppression, useful stage/age/failure metrics, bounded worker backlog and crash recovery under agreed development load. | Phase 8 and Phase 7 follow-up |

The deployed development run verifies conditional sync and the 300-second recovery hold.
DEFER-010 still needs a real PR path and controller-native acceptance. DEFER-011 still needs
independent native mechanism evidence, granular scope coverage and the full scenario matrix.

| ID | Requirement | Current implementation and limitation | Dependencies and acceptance criteria | Target |
|---|---|---|---|---|
| DEFER-013 | R4, R5, R11 | The engine permits exact DestinationRule pool restorations in the scoped simulator. Broader actions and risk classes remain open. | Agree an explicit action allowlist and reviewed compensators. Exercise independent authorization, conflict and recovery for each additional action. | Phase 9 or later |
| DEFER-014 | R7, R9 | Phase 8.1 verified bounded exact lookups and a real search hit for the applied Saga. Earlier live suites saw delayed search visibility. | Measure exact-read and index visibility under sustained concurrent replays. Keep sampled-out and delayed results explicit. | Phase 11 |

## Phase 8 checkpoint

DEFER-002 has a measured two-service pilot, including localized failure and Collector recovery.
Sustained multi-service capacity acceptance stays open. DEFER-014 now has bounded exact-ID
fallback for replay evidence with explicit search gaps. Concurrent replay and production-like
search-delay acceptance remain open. DEFER-001 and DEFER-006 remain open for external backfill
and native exemplar acceptance. DEFER-008 now has a confirmed-cause grouping projection and a unit case with separate controls. The full Scenario O fixture and notification consolidation remain open.

| ID | Requirement | Remaining work | Acceptance | Target |
|---|---|---|---|---|
| DEFER-015 | R13, R15, R16 | Actual implemented-stage, tool, provider and safety traces passed locally. Full SLO history, per-database-call drilldowns, broader refusal metrics and external alert delivery remain open. | Measure a complete availability window. Verify useful database and refusal dimensions, external notification routing and recovery from a real transport interruption. | Phase 11 |
| DEFER-016 | R5, R17, Section 14A | The mandatory Part II replica-loss test and isolated compatible application-image rollback passed. The broader use of a controller-native R5 deployment and rollback path for the application is pending. | A scoped, disposable release controller and an approved application-image action and compensator. Verify the same approved GitOps path handles an application release and rollback while incident, action, outbox and schema state remain available. | Phase 11 |

See [Phase 8.1 validation](verification/phase-8.1-validation.md) for the targeted closure.
Full Scenario O, the remaining A–R variants, and the organizer fixture suite stay open.

## Phase 9 Ultimate Edition checkpoint

The 17-route operator console, interactive Service Topology, Evidence Explorer, Distributed Trace Waterfall, Approval Inbox, Recovery Verification, immutable Audit History, and Learning & Calibration views are live and verified against `specification-derived` development fixtures (see [Phase 9 validation](verification/phase-9-validation.md)). All underlying external/production deferral items remain open: official organizer fixtures (`DEFER-004`, `DEFER-009`), live backend exemplars (`DEFER-006`), real GitHub PR / controller-native GitOps (`DEFER-010`, `DEFER-016`), sustained multi-service load (`DEFER-002`), pure-Groq budget optimization, and external alert routing (`DEFER-015`).

## Phase 10 checkpoint

R14 operational learning (versioned `operational_knowledge`, anti-poisoning correction validation, bounded cross-incident retrieval, `retrieve_operational_knowledge` agent tool, recovery outcome reuse, deterministic `kolapata-eval-v1` evaluation, Tempo `pipeline.learn` / `learn.*` spans, Prometheus `prohori_learning_*` metrics, `Post-Incident Review`, and upgraded `#learning` + `#incidents/{id}` UI) is implemented and verified against `specification-derived` fixtures (`No model retraining performed`; see [Phase 10 validation](verification/phase-10-validation.md)). All underlying external/scale/statistical-probability deferral items (`DEFER-001` through `DEFER-016`, plus large-sample probability calibration beyond small-sample heuristic guardrails and official organizer Scenario A–R fixtures) remain open.

## Phase 11 closure & external boundary register

See [Phase 11 validation](verification/phase-11-validation.md) and [R1–R17 final acceptance](verification/requirements-final-acceptance.md):

- **Closed internally (`specification-derived` / development verification complete):**
  - **`DEFER-001` (External 72h Prometheus Backfill):** Verified live via `scripts/verify_external_72h_backfill.py` (`prom/prometheus:v3.16.0` TSDB blocks, `4,321` samples/series, counter resets, `>5m` scrape gaps, all 4 burn tiers, healthy `SLI=1` control).
  - **`DEFER-003` / `DEFER-005` / `DEFER-007` / `DEFER-008` / `DEFER-011` / `DEFER-013` (Variant Matrix, Shared-Cause Grouping & Metastability):** Verified via `test_specification_variants.py` (19 independent oracle tests) + live `18/18` A–R acceptance (`55/55` checks).
  - **`DEFER-006` (Live Exemplars & Tempo Join):** Verified live via `scripts/verify_live_exemplars.py` (`GET /api/v1/telemetry/exemplars` -> Prometheus exemplar `8707533aa7393436446f337ce7554e84` -> Tempo `trace_available=True`, plus missing-trace handling).
  - **`DEFER-012` / `DEFER-014` / `DEFER-015` (Development Scope):** Verified live via `test_monitoring_autonomy.py`, `test_monitoring_history.py`, 4-service live OTLP pilot (`720` observations across `gateway-edge`, `payments-api`, `kyc-service`, `fx-rates-service`), `test_webhook_notification.py` (real `127.0.0.1` webhook receiver), `promtool check rules` / `test rules`, `otelcol-contrib validate`, and HA replica failover (`20/20`).
- **Remains honestly open / externally blocked:**
  - **`DEFER-004`, `DEFER-009`:** Official organizer competition fixture pack (absent in workspace).
  - **`DEFER-010`, `DEFER-016`:** Live remote GitHub PR test repo credentials & controller-native Kubernetes / Argo CD cluster (`kind`/`k3d`/`argocd` unavailable in workspace; HTTP adapter & isolated Git contracts verified).
  - **`DEFER-002`, `DEFER-015` (External Production Scope):** Sustained multi-service production-scale load, live external Slack/Discord/email webhook delivery credentials, and 30-day multi-node platform SLO history.
  - **Pure-Groq Full 8-Turn Overflow & Large-Sample Calibration:** Constrained by Groq free-tier (`8,000 TPM / 12,000 total_tokens`) reservation budget (`agent-4eff1c5942834fdba6e123b16328a5e7`) and ordinal small-sample evaluation (`No model retraining performed`).
