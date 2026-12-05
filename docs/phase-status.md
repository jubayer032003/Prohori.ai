# Phase Status

## External Application Integration (minimal backward-compatible extension) — implemented

Verified on 2026-12-05 (UTC+6). Replaced the experimental Phase 12 multi-tenant SaaS checkpoint with a minimal, backward-compatible external application integration layer layered cleanly onto the existing PROHORI.AI hexagonal monolith and single-operator console (Alembic migration `20261205_0014`, database schema `20261205_0014`):

- **Simple Operator Workflow (`#integrations` & `#overview`)**: Click **Connect Application**, enter an application name, service name, environment, and runtime (`nodejs`, `python`, `generic-otlp`), generate a unique one-time `ph_live_...` API key (SHA-256 hashed at rest), and obtain the local OTLP/HTTP ingestion endpoint (`http://localhost:8000/v1/{metrics,logs,traces}`) plus copyable SDK config.
- **Authenticated OTLP Gateway & Isolation (`application/otlp_gateway.py`, `api/integrations.py`)**: Accepts OTLP/HTTP protobuf/JSON/gzip payloads (`<= 1 MiB` compressed, `<= 4 MiB` decompressed), strips forged `prohori.*` claims, stamps trusted application/service identity (`canonical_app_service_id`), forwards to the OpenTelemetry Collector into Prometheus, Loki, and Tempo before returning HTTP 200 (HTTP 503 on Collector outage), and extracts bounded HTTP request & contiguous coverage observations without deriving availability from sampled traces.
- **Auto-Discovery, Monitoring, AI & Recovery**: Connected apps auto-register in `services`, share `Monitor` (`dynamic_services`) and `ReliabilityService` evaluations (preserving official 4-tier burn policies plus explicit opt-in `short_window_error_rate_threshold`), open incidents automatically linked to `application_id` and `evaluation_id`, run existing `AgentRuntime` AI investigations (`openai/gpt-oss-120b` + deterministic `rules` fallback), and verify observed telemetry recovery cleanly without premature closure or source-code cause fabrication.
- **Live End-to-End Verification (`examples/demoshop`)**: Verified against the restored 11-container HA stack and the independent Node.js Express DemoShop (`http://localhost:3001` in `examples/demoshop`; `F:\DemoShop` does not exist on this host), including all three signals in Prometheus/Loki/Tempo, automatic incident creation, live Groq AI tool-calling investigation (with honest abstention when git change history is absent), controlled fault clearance + consecutive healthy `sli=1.0` windows, security/isolation gates, full Playwright browser audit, and `9/9` flagship scenario acceptance.

## Phase 11 — verified (comprehensive internal specification acceptance; external boundaries preserved)

Verified on 2026-12-05 (UTC+6). Closes every internally achievable R1–R17 acceptance gap without rebuilding the hexagonal monolith or redesigning the UI (`No model retraining performed`):

- **Learning Quality & Attribution Root Fixes (`kolapata-eval-v2`)**: Fixed `correlate()` same-service reporter linking and `rank()` non-change completeness (`domain/attribution/investigation.py`); expanded evaluation benchmark to 14 independent cases (`eval-f1a3e872540039ea6c194f02`, Tempo `e21f55e74d08d317c33b4067ef52be3a`, `10/10` exact, `1.0` precision, `1` intentional pre-learning tie, `model_retraining=false`).
- **Full Scenario A–R & Variant Matrix**: Executed `18 / 18` live A–R scenarios (`55 / 55` checks) + Scenario `B` repeatability (`run-b-087af4c77b2c4faf`) and added `test_specification_variants.py` (19 oracle tests).
- **External 72h Backfill, Live Exemplars, Adapters & Opt-In Suites**: Added and verified `query_counter_history` (`scripts/verify_external_72h_backfill.py`, real Prometheus `v3.16.0` TSDB blocks), `query_exemplars` + `/api/v1/telemetry/exemplars` (`scripts/verify_live_exemplars.py`), `WebhookNotificationAdapter`, and `GitHubPullRequestAdapter` contracts. All opt-in live integration suites (`TELEMETRY_INTEGRATION=1`, `MONITORING_HISTORY=1`, `MONITORING_INTEGRATION=1`) and a 4-service live monitoring pilot passed.
- **HA Chaos, Configs & Live Browser Audit**: API replica failover (`20/20`), worker restart recovery, `promtool check config/rules/test rules`, `otelcol-contrib validate`, controlled Live AI Groq run (`agent-4eff1c5942834fdba6e123b16328a5e7`), and 17-route + Journey A–I browser verification passed cleanly with `L0` and default simulator disabled preserved.
- See [Phase 11 Validation](verification/phase-11-validation.md), [Requirements Final Acceptance](verification/requirements-final-acceptance.md), [Scenario Acceptance Results](verification/scenario-acceptance-results.md), [Chaos Final Acceptance](verification/chaos-final-acceptance.md), and [Learning Final Evaluation](verification/learning-final-evaluation.md).

## Phase 10 — implemented (specification-derived operational learning & R14 verification)

Verified on 2026-12-05 (UTC+6). Completes the eighth lifecycle stage (**Learn**) for `R14` with evidence-grounded operational learning, bounded cross-incident knowledge reuse, attribution evaluation, and **zero model retraining** (`model_retraining=false`):

- **Pure-Domain Learning & Anti-Poisoning Engine**: Added versioned `OperationalKnowledge`, `LearningRetrievalRecord`, `AttributionEvaluationResult`, `CalibrationSummary`, `PostIncidentReview`, `detect_suspicious_rationale`, `evaluate_correction_eligibility`, `build_operational_knowledge`, `build_recovery_knowledge`, `extract_incident_features`, `retrieve_operational_knowledge`, `evaluate_evidence_path`, `evaluate_attribution_quality`, and `generate_post_incident_review` in `backend/src/prohori/domain/learning.py`, plus strictly equal-score tie-breaking in `domain/attribution/investigation.py` (`eligible` and `evidence_ids` never modified by historical memory).
- **Schema & Durable Persistence**: Forward-only Alembic migration `20261205_0012_operational_learning.py` adding `operational_knowledge`, `learning_retrievals`, and `learning_evaluations`, transactional supersession, operator invalidation, idempotency, and cross-replica persistence via `SqlLearningStore`.
- **Pipeline, Agent Tool & Telemetry Integration**: Wired `LearningService` (`application/learning.py`) across investigation (`_correlate_and_attribute`, `review`), remediation verification (`_verify`), read-only `retrieve_operational_knowledge` agent tool (`evidence_ids=()`), compact `learning_advisories` reasoning context, Scenario Lab Stage 8 status, Prometheus `prohori_learning_*` metrics, and Tempo spans (`pipeline.learn`, `learn.validate_correction`, `learn.create_knowledge`, `learn.retrieve_knowledge`, `learn.revalidate_applicability`, `learn.record_recovery_outcome`, `learn.evaluate_dataset`).
- **Evaluation, Console & Live Cross-Incident Reuse**: Added deterministic `kolapata-eval-v1` benchmark (`attribution_precision: 1.0`, `abstention_rate: 0.5`, `unsupported_attribution_rate: 0.0`, `evidence_path_completeness_rate: 0.75`, Before/After learning tie-break gain verified), upgraded `#learning` (4 tabs + Knowledge Drawer + Recharts chart) and `#incidents/{id}` (Historical Operational Knowledge + R14 Post-Incident Review), verified across both HAProxy replicas (`api-a`, `api-b`) and Playwright E2E browser checks with `L0` and Emergency Stop OFF preserved.
- See [Phase 10 Validation](verification/phase-10-validation.md), [Phase 10 Specification](specifications/phase-10.md), [Learning Engine](learning-engine.md), [Operational Knowledge](operational-knowledge.md), [Attribution Evaluation](attribution-evaluation.md), and [Calibration](calibration.md).

## Phase 9 (Ultimate Edition) — implemented (specification-derived product & UI verification)

Verified on 2026-12-05 (UTC+6). Upgrades the Phase 9 Demo-First console into the full 17-route PROHORI.AI operational intelligence console while preserving the Phase 8 HA core, safety authority, remediation Saga, recovery verification, and all 18 `specification-derived` scenarios:

- **17-Route Operational Console & Unified Incident Workspace**: Four-group collapsible sidebar (`Overview`, `Scenario Lab`, `Incidents`, `Service Topology`, `Reliability`, `Evidence Explorer`, `AI Investigation`, `Agent Runtime`, `Distributed Traces`, `Safety & Controls`, `Approval Inbox`, `Remediation`, `Recovery Verification`, `Platform Health`, `Audit History`, `Learning & Calibration`, `Settings`) plus `#incidents/{id}` 8-tab Incident Workspace, `#scenario-lab/run/{id}` Execution Detail, and `Ctrl+K` Command Palette.
- **Design System & Visual Architecture**: Custom protective-shield SVG identity ([ProhoriLogo.tsx](../frontend/src/components/brand/ProhoriLogo.tsx)), semantic Dark/Light theme tokens, bundled `@fontsource-variable/inter` and `@fontsource-variable/jetbrains-mono` local fonts, `@xyflow/react` interactive Service Topology (`/api/v1/services/topology`), Recharts reliability/agent/verification visualizations, Distributed Trace Waterfall, and immutable Audit History (`/api/v1/platform/audit-events`).
- **Frontend Verification & Live Browser Journeys**: Vitest suite (`12 passed, 0 failed`), TypeScript/ESLint/Vite code-split production build, multi-viewport browser audits (`1920x1080`, `1440x900`, `1280x800`, `390x844`) with Dark/Light themes and zero console/HTTP errors, plus live UI Journeys **A** (`RESOLVED`), **F** (blocked), **P** (`NEEDS_REVIEW`), **H** (`ESCALATED`), and **Q** (guardrail protection).
- See [Phase 9 Validation](verification/phase-9-validation.md), [Design System](design-system.md), [Frontend Architecture](frontend-architecture.md), and [Operator Guide](operator-guide.md).

## Phase 9 (Demo-First Release) — implemented (specification-derived development acceptance)

Verified on 2026-12-05 (UTC+6). Preserves the Phase 8 HA monolith, safety authority, remediation Saga, and verification core while delivering a functional Scenario Lab demonstration release:

- **Scenario Registry & Lab Orchestrator**: Pure-domain registry covering all 18 scenarios **A–R** (`backend/src/prohori/domain/scenarios.py`), durable `scenario_runs` table (Alembic migration `20261205_0011`), worker orchestration, and `/api/v1/scenario-lab/*` APIs.
- **Specification-Derived Fixtures (A–R)**: Checksum-validated development fixtures (`fixtures/scenario-a-flagship` .. `fixtures/scenario-r-faulty-model`) replayed through the shared engines with zero hardcoded outcomes. All 18 scenarios passed automated acceptance (**18 / 18 PASS**, `55 / 55` checks) in deterministic mode; Scenario **I** also passed **3 / 3** in Live AI (`groq / openai/gpt-oss-120b`) mode.
- **Minimal Learn Stage (R14 Vertical Slice)**: Pure-domain correction matching and calibration (`domain/learning.py`), PostgreSQL store (`adapters/persistence/learning.py`), advisory-only prior-correction retrieval during investigation (`pipeline.learn` trace span), and `/api/v1/learning/{corrections,summary}` endpoints (`model_retraining=false`).
- **Simple Functional Web Console**: Nine-route React/TypeScript UI (`Overview`, `Scenario Lab`, `Incidents`, `Reliability`, `AI Investigation`, `Safety`, `Remediation`, `Platform Health`, `Settings`), live global header (`PROHORI.AI`, environment badge, Current Provider, Current Autonomy, Platform Health, Emergency Stop), Demonstration Readiness Panel, and **Scenario Execution Detail** view with 8-stage timeline and acceptance panel. Browser E2E verification passed across all 9 views, Emergency Stop toggle, and live UI flows for **A** (`RESOLVED`), **F** (blocked), **P** (`NEEDS_REVIEW`), **H** (`ESCALATED`), and **Q** (guardrail protection) with zero console or HTTP `>= 400` errors.
- **Reproducible Demo Launchers**: Isolated demo overlay (`infrastructure/compose.demo.yaml`), `scripts/start-demo.ps1`, `scripts/stop-demo.ps1`, and `scripts/run-scenarios.ps1`.
- See [Demo Guide](DEMO-GUIDE.md) and [Scenario Acceptance Report](SCENARIO-ACCEPTANCE.md). Official organizer fixtures and external production control planes remain open in [deferred acceptance](deferred-acceptance.md).

## Phase 8 — partial

The Phase 8 core is verified for Phase 9 development. Phase 8.1 exercised authorized
remediation through both API replicas while one replica was stopped, a compatible
application-image rollback, and real Collector and Tempo traces for the seven
implemented pipeline stages. The local availability SLO, worker dead-man's switch and
three Section 14B alert rules remain available. The all-options regression passed.

Full internal acceptance remains open. Learn is planned for Phase 10. The native
release-controller rollback path, full SLO window and external notification delivery are
tracked in the [deferred acceptance register](deferred-acceptance.md).
See the [Phase 8.1 validation and handoff](verification/phase-8.1-validation.md) and
[Phase 8 baseline results](verification/phase-8-validation.md).

## Phase 7.1 — partial

The preservation checkpoint and the deployed development workflow are captured in
[Phase 7.1 validation](verification/phase-7.1-validation.md). The main stack defaults to L0
with remediation disabled. The local demonstration runs in a separate Compose project.
Remote GitOps and full official scenario acceptance remain tracked.

## Phase 7 — partial

The opt-in PostgreSQL remediation Saga enforces current Phase 6 authority between local review,
simulated CI, desired-state staging and conditional sync. It records recovery and requires separate
human closure. A local Git contract test verifies real review ref preparation. Remote PR, native
GitOps and the full recovery matrix remain open. See [Phase 7 verification](verification/phase-7-validation.md).

## Phase 6 — partial

Operational safety evaluates a confirmed attribution against exact target state, runs the ordered
guard chain and binds a named operator's approval to the digested action. PostgreSQL persists
evaluations, decisions and revocations. The current target-state source is development-only.
See [Phase 6 validation](verification/phase-6-validation.md) for the acceptance boundary.

## Phase 5.1 — implemented (internal acceptance verified)

Groq Cloud (`openai/gpt-oss-120b`, `reasoning_effort=low`, `include_reasoning=false`) is integrated
behind the domain-owned `Reasoning` port with approved-host validation, multi-turn tool-call/result
messages, accurate token accounting (separating request bytes, estimated tokens, reserved tokens,
and provider-reported input/output/reasoning tokens), compact tool schemas, deterministic log
compaction, request-driven scoped evidence refresh (`refresh: true`), durable PostgreSQL rate
limiting (`RPM`/`RPD`/`TPM`/`TPD` + `x-ratelimit-*` / `retry-after`), and controlled `rules`
fallback. Live Groq authentication, minimal inference, tool calling, overflow investigation with
checkpoint approval, blind-spot abstention/review, and browser verification passed on the deployed
stack. See [Phase 5.1 Groq validation](verification/phase-5.1-groq-validation.md).

## Phase 5 — partial

The bounded agent runs as a durable worker, reads scoped Phase 4 evidence and records tool calls,
guard decisions and operator checkpoints. Groq, OpenAI, deterministic rules and development fault
providers are selectable. See [Phase 5 validation](verification/phase-5-validation.md) and
[Phase 5.1 Groq validation](verification/phase-5.1-groq-validation.md) for tested boundaries.

## Phase 4 — partial

The deterministic investigation workflow consumes persisted reliability evaluations. It records
change coverage, structured diffs, exact joins, evidence gaps, competing causes, proposals and
operator review decisions. The development overflow replay produced a supported attribution,
and its blind-spot counterpart abstained. See [the validation record](verification/phase-4-validation.md)
for the run IDs, regression results and remaining internal acceptance gates.

## Phase 3 — Core functionality verified; advanced acceptance deferred

The reliability engine evaluates stored canonical requests and paired counters. It exposes coverage,
counterfactuals, burn tiers, independent latency and merchant results, budget methods, and an
incident inbox. Evaluation snapshots and event/outbox records are persisted with evidence links.
Phase 3.1 adds continuous acquisition, durable automatic evaluations and local notification
delivery verified end to end. Stored 72-hour and 30-day development history also passed.
The organizer pack is unavailable. External-store historical backfill and the full set of
internal acceptance variants remain open.
See [Phase 3 validation](verification/phase-3-validation.md).
See [Phase 3.1 acceptance](verification/phase-3.1-acceptance.md) for runtime evidence.
Phase 4 development is authorized using the verified core. Full Phase 3 acceptance remains open.
Follow the [deferred acceptance register](deferred-acceptance.md) and the
[Phase 4 handoff](phase-4-handoff.md).

## Phase 2 — implemented

Verified on 2026-12-04 with Docker Desktop 4.101.0 / Engine 29.10.1.

- Real Collector 0.165.0, Prometheus 3.16.0, Loki 3.7.8 and Tempo 3.1.1 are running with
  named volumes and localhost-only management ports.
- Checksum-validated, explicitly `specification-derived` Scenario A data replays through OTLP with
  durable sessions, stable evidence IDs, checkpoints, deterministic time rebasing and deduplication.
- Independent live/fixture query-port adapters are selected per signal in `bootstrap.py`. Queries
  are bounded, semantic normalization stays outside the domain, and failures return evidence gaps
  without synthetic fallback.
- A live replay emitted and retrieved metrics, logs and traces from their separate stores. Exact
  request, trace and span IDs survived ingestion and the correlation endpoint returned no gaps.
- A controlled Loki outage reported it unavailable while other stores remained accessible. After
  restart, the persisted log was retrieved and Loki returned ready.
- Alembic reached `20261204_0002`; 33 unit/architecture/contract tests and 4 live integration tests
  passed. Ruff, ESLint, strict TypeScript and the Vite production build passed.
- The actual-health topology, signal explorer, replay controls and evidence gaps are visible in the
  frontend.

The official fixture pack remains absent. Scenario A is not official scenario acceptance; B-D
fixture packs and Phase 3 business calculations remain pending. A five-minute replay does not prove
a one-hour evidence window.

## Phase 1

Phase 1.1 runtime stabilization is complete. The Compose stack was verified on Docker Desktop 4.101.0 with Docker Engine 29.10.1 on 2026-12-04.

## Completed

- Hexagonal modular-monolith package boundaries and composition root.
- Framework-free domain entities/value objects covering the required vocabulary.
- Ten mandatory ports and typed eight-stage pipeline result contracts.
- Exact Section 9 lifecycle transitions, including verification/closure and reopen guards.
- Conservative autonomy, safety, SLO, low-traffic, recovery-ladder and agent-budget configuration foundations.
- PostgreSQL models and initial Alembic migration for catalog, observations, evidence, changes, incidents, projections, event stream, attribution, plans, actions, approvals, trajectories, corrections, outbox and idempotency.
- Repeatable PostgreSQL upsert seed for the eight documented services and documented relationships.
- Health/readiness/status/services/SLO API surface and a separate graceful worker entry point.
- Dark-first React overview shell consuming typed live endpoints with explicit unavailable/empty states.
- Architecture, lifecycle, domain, seed, pipeline and API contract tests.
- ADR 001, proposed ADR backlog and Mermaid context/container diagrams.
- Live Compose runtime verification for PostgreSQL, API, worker and frontend.
- Live Alembic migration, repeatable seed, database constraints and atomic state/event/outbox verification.

## Partial requirements

R1-R6, R8-R9, R11-R12 and R14-R17 have only the Phase 1 contracts, policy or persistence portions described in the requirements matrix. No telemetry evaluation, attribution, remediation, bounded-agent loop, recovery verification, calibration or HA deployment is claimed.

## Remaining requirements

All runtime behavior for R1-R17 and scenarios A-R beyond the Phase 1 foundation remains for later phases. See `docs/requirements-matrix.md` for ownership and sequence.

## Known blockers

- The official fixture directories referenced by the specification were not present. The Phase 2
  Scenario A data is clearly labeled specification-derived.
- No critical Phase 1 runtime blocker remains. Phase 2 must not infer that missing telemetry fixtures or later-phase adapters are implemented.

## Verification record

- Docker: daemon, Compose and `hello-world` container execution passed.
- PostgreSQL: `postgres:17-alpine` started healthy; migration `20261204_0001` is at Alembic head.
- Seed: executed twice; the database retained exactly 8 rows and 8 distinct service IDs, plus 5 documented dependencies.
- Database: idempotency-key uniqueness, aggregate-version uniqueness, rollback atomicity and committed incident/event/outbox atomicity passed against `prohori_test`. The three integration tests passed twice consecutively.
- Backend: all 31 architecture, contract, integration and unit tests passed.
- Backend: Ruff lint and format checks passed across 54 Python files.
- API: `/health` returned `alive`; `/ready` returned database `ready`; system status and services both reported 8 persisted services; SLO target was 0.999 with four burn tiers.
- Worker: started separately and now dispatches durable Phase 2 replay sessions.
- Frontend: Nginx returned 200 and its `/api` reverse proxy returned database `ready` plus all 8 services.
- Frontend: ESLint, strict TypeScript checking and the Vite production build passed.

## Technical debt

- The initial migration intentionally mirrors SQLAlchemy metadata; replace it with explicit Alembic operations before schema divergence makes that harder.
- Add a transactional application Unit of Work when the first incident command writes aggregate events and outbox records.
- Add repository interfaces only when their first application use case exists; do not create speculative CRUD layers.
- Add generated TypeScript API types after the endpoint surface expands.
- Remove the current Starlette TestClient/httpx and Python 3.14 pytest-asyncio deprecation warnings during the next dependency maintenance pass; they do not affect the Python 3.12 container runtime.

## Phase 3 integration contract

1. Consume canonical request observations through the existing query ports; do not parse backend
   response formats in domain logic.
2. Preserve actual-zero versus unavailable semantics when computing availability, latency,
   exclusions, budgets and burn rates.
3. Keep Part II corrected Scenario B-D arithmetic authoritative and add distinct provenance for any
   new non-official fixtures.
4. Carry evidence IDs and exact correlation identifiers into every calculated result.
5. Do not silently widen query windows or exceed the configured result/time bounds.
6. Keep Phase 3 calculations independent of fixture/live provider selection.
