# Phase 8.1 validation

Verified on 2026-12-04 and 2026-12-05 in Bangladesh Standard Time. Starting commit
`be01d2848c9058e4e78de8d10ad2196d6d6477ba` carried `phase-8-reliability-checkpoint`.

**READY_FOR_PHASE_9** for frontend work on the verified core. Full Phase 8 acceptance
remains partial. The [Phase 8.1 master specification](../specifications/phase-08.1.md)
defines this checkpoint's scope.

## Official requirement mapping

| Requirement | Evidence | Status |
|---|---|---|
| R17, Part II §18 | Two load-balanced, readiness-checked API replicas and a separate worker. The same authorized request crossed replicas during an outage and applied one mutation through the shared PostgreSQL store. | implemented |
| Application release and rollback, §14A and Phase 8.1 §10 | Rolling compatible app images and a failed-candidate rollback in the isolated project. The restored API read the exact persisted incident on the same schema. | implemented for the isolated image procedure |
| R13, Part II §18 and §14B | Seven real pipeline stages, tools, provider calls, own health and SLO metrics, worker heartbeat, and three alert rules. | partial pending Learn, sustained SLO coverage and external notification |
| R4, R5, R15, R16 | Exact target, ordered safety checks, human approvals, current revision, control version, provider budgets and runtime fallback. PostgreSQL and controller observations support the outcomes below. | partial for broader action and external control-plane acceptance |

The official PDF's Part II makes the load-balanced instances in §14A mandatory for R17.
§14A's wider release-controller demonstration asks for the same code path as R5. The
compatible-image check used Docker Compose release restoration. The R5 workflow used the
independent safety authority and the existing Saga to restore the exact DestinationRule
fields in the isolated simulator. Controller-native application deployment through that
R5 path requires a scoped release controller and is tracked in DEFER-016. See the
[deferred acceptance register](../deferred-acceptance.md).

## Cross-replica authorized remediation

| Record | Observed identity |
|---|---|
| Incident | `incident-fd08c95366c14c1ba1f88a265b0cfe3f` |
| Evaluation | `slo-005ad72a98b41beab1800dafc1a6097b` |
| Investigation | `inv-4290cd6b77ba4c0095eb8aa42a1a0c9b` |
| Authorized proposal | `safe-49833e94f90f421ebcdd718da395b222` |
| Approval | `approve-d09e918247bc41359110dfe422dd81ef` |
| Authorization action digest | `3983e6f8fae00342dca6b35bd9ba6b2179bfe4ec76f6c7023cedc4bf4cffe825` |
| Saga | `saga-4dbac48fa6f94a5d92538d82f49bebdb` |
| Target | `DestinationRule/payments/ledger-service` |
| Approved base revision | `97d771e4aba42d744dcbe5c37531e08d5e5d5230` |
| Desired and applied revision | `c67c3f1195463084e3edb995b388a0605cc98a95ef10e2fbd92b311f602396ee` |

1. Actual OTLP signals led to a persisted incident. The fault provider returned
   `unavailable`. Rules executed seven authorized tools. The operator used source-backed
   mechanism evidence to review a supported correction. The selected proposal passed
   all 13 safety checks after approval.
2. Two separate control proposals exercised a stale authorization and the emergency stop.
   An independent revision change caused `authoritative_revision_changed` and HTTP 409
   from replica B. Activating the stop through A forced effective L0 and replica B
   refused execution with HTTP 409. The execution case received its own fresh authorization.
3. A and B each returned HTTP 202 for the same request key and Saga. B returned HTTP
   409 for the same key with a different dry-run value. The experiment stopped A and
   used HAProxy to reach B. B returned the same incident and authorization, served a
   repeat execution request, and accepted the independent Saga review. The same worker
   continued with one applied mutation. The target's exact desired and applied documents
   agreed with the reviewed baseline. TCP `maxConnections` moved from 20 to 200 and
   HTTP `http1MaxPendingRequests` from 10 to 100.
4. A returned to readiness and both replicas returned identical Saga state. The
   early close request returned HTTP 409. After a controlled worker restart, the applied
   revision remained readable and the 300-second hold completed on 125 eligible,
   125 successful, zero failed requests. The operator closed the Saga through B and
   both replicas showed `completed`. The incident reached `RESOLVED`.
5. PostgreSQL recorded one approved proposal, one Saga, one command receipt, one applied
   event, one mutation outbox entry, and one matching local notification receipt. Six
   Saga history events each had a corresponding transactional outbox record. The result
   verifies duplicate prevention in the shared store and scoped simulator. External
   delivery has at-least-once semantics with deduplication. The later authorization
   expiry retained the original approval and trace in history.

## Application rollout and rollback

| Observation | Result |
|---|---|
| Initial and restored image | `sha256:6e4733c75e6a92d1334bd97673a829f1949343156c2f7534cb6884a4813a83ba` |
| Failed candidate image | `sha256:d44130416cd40c33db4f8d96ece2c557598bb316fb6cfe0cd35093d844720d22` |
| Failed candidate readiness | HTTP 500. HAProxy marked B unavailable. All 20 sampled client reads returned HTTP 200 from A after removal. |
| Restored readiness | HTTP 200. After rejoining, A served 13 reads and B served 11, all HTTP 200. |
| Isolated persisted data | Identical incident JSON for `incident-bf96ac4d55844dd1bee4454b93b802be` on schema `20261204_0010`. |
| Final main app image | `sha256:5e944902893548c467b153d4df7e6021997cf9db329ffe0a16fe650428e7326d` |

Both candidate and baseline used FastAPI 0.165.1. The failed candidate selected
OpenTelemetry API 1.46.0, which changed the logger call signature used by FastAPI's
native telemetry. The fixed build constrains OpenTelemetry API to the compatible 1.45
series starting at 1.45.3. The corrected release rolled through both APIs and the
independent worker. The main HA endpoint returned HTTP 200 after each update. The
earlier Phase 8 outage measured failed in-flight responses during detection. This run's
20 successful reads describe the interval after HAProxy had already excluded the
unhealthy candidate.

## Distributed tracing

Exact retrieval from the live Collector and Tempo pipeline succeeded through
`GET /api/v1/platform/traces/{identity}` and the `LiveTraceQuery` adapter.

| Observed trace in Tempo | Span evidence |
|---|---|
| `f2c423d2fb9beacc5a1b114fa32d1885` | `pipeline.collect` under the ingestion worker. |
| `b2911228f20e982785ef65e331e4695b` | API `pipeline.observe` linked to actual collection with 180 evidence items. |
| `395a98f986feed02955bb66afab6d770` | `investigation.run` linked to Observe, with `pipeline.correlate` and `pipeline.attribute` children. |
| `9c33dcd89b32ad7360c117b4880f2199` | Worker `agent.step`, `gen_ai.chat` in error with `unavailable`, and successful `agent.fallback`. |
| `afb01c96e9b2410a6a7fff261d689248` | Rules `gen_ai.chat` and authorized `agent.tool` execution of `query_metrics`. Six more authorized tool spans were read by exact ID. |
| `235571045e4d4eb2433f4a462c920d6d` | `pipeline.decide` and `safety.evaluate` with all 13 ordered guard results. |
| `ca8c3c9af45f34664e0390a40aae4d38` | `safety.revalidate` explicitly refused the stale target revision with a successful guard-execution status. |
| `4b9725260a9cb5e8d6aae70c14354380` | API A retained the supplied W3C parent and recorded `pipeline.remediate.plan`. |
| `b4983a5b52314e3e1d003cbdfa4b9686` | API B served the same command via HAProxy while A was stopped. |
| `25fa6b3d9b432f6788a64d6414dc06a6` | `pipeline.remediate` with `remediate.stage_desired` and authorization revalidation. |
| `52471cc47f47c6e97be500906dcc6110` | `pipeline.remediate` linked to A's enqueue and B's Saga review, with `remediate.sync` recording the applied revision. |
| `2e2e2f9b807d889a9f2710ec558f5825` | After the worker restart, `pipeline.verify` linked to sync, with `verify.hold`, `verify.cause_removal` and `verify.symptom_resolution`. |
| `1703053259bce9debe6134202d70e528` | `verify.closure_eligibility` returned `eligible` for B's operator closure. The early attempt recorded `refused`. |
| `71087c16de8a4b69987d7def3b84ffab` | Edge sent a dry-run Observe command through Nginx and HAProxy while A was stopped. B returned HTTP 200 and Tempo retained the browser's W3C parent. |

All asserted spans had positive duration and the expected API or worker service resource.
A direct exact Tempo lookup and a separate TraceQL search both returned the sync trace.
The successful Saga exercised the conditional sync path. The failed-controller
compensation case passed independently in PostgreSQL regression with a
`remediate.compensate` span and a linked Saga event. The live provider
exercise used the fault and rules adapters. Contract and integration tests checked
provider-reported token data over mocked OpenAI-compatible transport, tool refusal,
safe outcome classification and removal of injected secret and private input fields.
Prior live Groq verification is recorded in [Phase 5.1 validation](phase-5.1-groq-validation.md).
Phase 8.1 consumed zero Groq inference calls. Learn remains planned for Phase 10.

## Regression and runtime

| Check | Observed result |
|---|---|
| `python -m pytest -q --disable-warnings` in `backend` with `TEST_DATABASE_URL`, `TELEMETRY_INTEGRATION=1`, `MONITORING_HISTORY=1`, `MONITORING_INTEGRATION=1` | 151 passed, 0 failed, 0 skipped, 488 warnings, 265.49 seconds. The run included live PostgreSQL, metrics/logs/traces, historical and scheduled monitoring, authorization, controller compensation, alerts and new tracing checks. |
| `ruff check backend scripts/remediation_demo`, `ruff format --check backend scripts/remediation_demo` | Passed. |
| `pnpm lint`, `pnpm typecheck`, `pnpm build` in `frontend` | ESLint, strict TypeScript and production Vite passed. |
| `docker build`, `docker compose ... build frontend`, `docker compose ... config --quiet`, Collector `validate --config` | Backend and frontend images built; HA Compose configurations and Collector config validated. |
| `promtool check config /rules/ha.yml`, `promtool test rules /rules/platform.rules.test.yml` | Both passed with six rules loaded. Page burn, worker stall or queue age, and controller reversion are exposed by the running API. |
| Headless Edge, main and isolated consoles | Main rendered both replicas, the worker, observation freshness, alert state, SLO coverage and alert grouping through Nginx and HAProxy. With isolated replica A stopped, the console rendered the completed Saga, resolved incident and 300 seconds of measured recovery with zero failures through B. Same-origin requests for incident, investigation, agent trajectory, safety, Saga and exact trace returned 200. Replica A returned to readiness afterward. |

The final main project had 11 running services. Both API replicas, HAProxy, the worker
heartbeat and PostgreSQL reported healthy. Alembic stayed at `20261204_0010`. Eight
catalog entries and the existing incident
`incident-cb78d526065a409788cb4049a35d559b` were preserved. The main API reported L0
and the simulator disabled. The main database and telemetry volumes were preserved.
The separate Phase 7.1 deployment returned readiness 200 and its original Saga remained
readable as completed. The Phase 8.1 isolated project's shared controls returned to L0
after the experiment. A sampled main SLO response had 330 eligible probes and 91.67%
one-hour coverage. The broader SLO acceptance remains open.

## Reproduction

From a configured development workspace, start a fresh dedicated project on the Phase
8.1 loopback ports. To use the existing completed project, skip directly to the read-only
trace verifier. The demo makes reviewed edits only to its disposable simulator, and its
recovery test takes at least five measured minutes.

~~~powershell
docker build -t prohori-phase81-backend:phase81 ./backend
docker build -t prohori-phase81-frontend:phase81 ./frontend
New-Item -ItemType Directory -Force tmp/phase81/changes | Out-Null
backend/.venv/Scripts/python.exe -c 'from secrets import token_urlsafe; from pathlib import Path; Path("tmp/phase81/operator-token").write_text(token_urlsafe(32))'
$env:PHASE81_OPERATOR_TOKEN = Get-Content tmp/phase81/operator-token
$env:PHASE81_API_IMAGE = 'prohori-phase81-backend:phase81'
$env:PHASE81_WORKER_IMAGE = $env:PHASE81_API_IMAGE
$env:PHASE81_FRONTEND_IMAGE = 'prohori-phase81-frontend:phase81'
$env:PROHORI_REMEDIATION_DEMO = 'phase81'
$demo = @('-p', 'prohori-phase81', '-f', 'compose.yaml', '-f', 'infrastructure/compose.ha.yaml', '-f', 'infrastructure/compose.ha-remediation-demo.yaml')
docker compose @demo config --quiet
docker compose @demo up -d --wait postgres
docker compose @demo run --rm --no-deps migrate
docker compose @demo run --rm --no-deps backend python -m prohori.adapters.persistence.seed
docker compose @demo up -d --wait
backend/.venv/Scripts/python.exe scripts/remediation_demo/prepare.py
backend/.venv/Scripts/python.exe scripts/remediation_demo/detect.py
backend/.venv/Scripts/python.exe scripts/remediation_demo/ha_acceptance.py
backend/.venv/Scripts/python.exe scripts/remediation_demo/trace_acceptance.py
~~~

The evidence and ephemeral operator token live under the ignored `tmp/phase81` directory.
Open [the isolated console](http://127.0.0.1:15273/#remediation) and select the recorded
Saga. For application rollback, use an independently prepared compatible image against
the existing demo schema. Change one replica's image through `PHASE81_API_A_IMAGE` or
`PHASE81_API_IMAGE`, verify direct readiness and proxy traffic, restore the known-good
image on that replica, and compare the previously captured incident JSON and schema.

## Phase 9 handoff

The existing React API client is `frontend/src/api/client.ts`. All paths below are
relative to `/api/v1`.

| Page or use | GET routes | TypeScript contracts |
|---|---|---|
| Platform | `/platform/health`, `/platform/alert-groups` | `PlatformHealth`, `AlertGroups` in `pages/Platform.tsx`. They cover replicas, worker, freshness, alert rules, SLO and coverage, and grouped or ungrouped incidents with exact evidence IDs. |
| Reliability | `/slo/monitoring`, `/slo/evaluations/{id}`, `/incidents`, `/incidents/{id}` | `Evaluation`, `CounterEvaluation`, `Incident` in `pages/Reliability.tsx`. Evaluations can carry `trace_id`. |
| Investigations | `/incidents/{id}/investigations`, `/evidence/{id}` | `Investigation`, `Candidate`, `Signal`, `Change`, `FieldChange` in `types/investigation.ts`. Use persisted evidence IDs and the investigation trace reference. |
| AI Agent | `/agent/status`, `/agent/tools`, `/agent/sessions`, `/agent/sessions/{id}/trajectory` | `AgentStatus`, `AgentSession`, `AgentEvent`, `AgentTool`, `AgentControl` in `types/agent.ts`. Step events can carry `trace_id`. |
| Safety | `/safety/evaluations`, `/safety/evaluations/{id}` | `SafetyEvaluation` in `types/safety.ts`. The stored decision and history carry ordered checks, approvals and trace references. |
| Remediation and Recovery verification | `/remediation/status`, `/remediation/sagas`, `/remediation/sagas/{id}` | `Saga` in `types/remediation.ts`, with authorization, applied revision, timeline `details.trace_id` and typed verification result and window. |
| Trace lookup | `/platform/traces/{identity}` | `OperationalTrace` in `types/api.ts`, with parent and linked span references. An absent trace has the sampling or backend semantics in [distributed tracing](../distributed-tracing.md). |

Use the existing named commands for proposal approval, authorized execution and Saga
review. Client execution retries should keep their original idempotency key. Trace
references are optional for data created before this release. Incident grouping keeps
the existing source incidents and evidence identities available. Backend-native evidence
navigation, sustained multi-service load, external backfill, full scenario variants and
organizer fixture acceptance remain tracked for later phases.
