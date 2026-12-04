# Phase 8 validation

This record describes the Phase 8 baseline. The linked traces, cross-replica authorized
remediation and compatible image rollback were later verified in
[Phase 8.1](phase-8.1-validation.md).

## Requirement mapping

| Requirement | Implementation | Acceptance |
|---|---|---|
| R13, Section 14B | Independent probe, durable heartbeat, API metrics, worker and API OTLP, three rules and platform panel | Partial. Local alerts and probe measured. Detailed tool/provider/database tracing and external notification remain open. |
| R17, Section 14A | Two FastAPI replicas, readiness-aware HAProxy, separate worker, shared PostgreSQL, maintenance migration | Partial. Live failover, recovery, shared reads and concurrent replay commands verified. Cross-replica remediation replay during replica loss and application rollback remain open. |
| R1, R8 | Existing monitor schedules gateway-edge and payments-api independently | Two-service development pilot observed. Sustained load and historical external-store acceptance remain open. |
| R9 | Tempo service search with a bounded exact-ID fallback for known replay evidence | Preserves the search gap and fixture provenance. External exemplars and sustained concurrent acceptance remain open. |
| R3, R15, R16 | Conservative confirmed-cause grouping, existing incident, agent and safety contracts | Grouping unit case and deployed provider fault verified. Full Scenario O remains open. |

## Runtime topology and preservation

Starting commit 28a5da1e7ed4b1b2e04e5e75e332da518fb4d080. The HA overlay retains the
normal API and frontend ports. PostgreSQL, Loki, Tempo and Collector kept their existing
containers and volumes. The main inventory has ten running services, including two
healthy API replicas and healthy PostgreSQL. The separate simulator project remained
independent. Alembic advanced 0009 to 20261204_0010 in the main, test and demo databases.
The catalog still has eight services and the previously confirmed incident
incident-d20697637e2349b4858488ff7ba82c0a remains readable. Default remediation stays disabled.

## Measured API replica outage

The client made successive requests to the preserved incident through localhost:8000,
concurrency one, approximately 9–10 requests per second, with a two-second client timeout.
Both replicas returned the same incident ID. The baseline lasted four seconds. During the
ten-second transition Docker stopped API A and HAProxy marked it down after a one-second
Layer 4 timeout. Active health checks restored it after successful readiness checks.

| Window | A HTTP 200 | B HTTP 200 | Other results | Client median | Client p95 |
|---|---:|---:|---|---:|---:|
| Baseline, 4 s | 16 | 19 | 0 | 7.04 ms | 8.94 ms |
| Stop transition, 10 s | 4 | 65 | 3 HTTP 503, 1 disconnect | 6.74 ms | 8.87 ms |
| B only, 3 s | 0 | 27 | 0 | 6.81 ms | 8.28 ms |
| Recovered, 3 s | 12 | 15 | 0 | 6.66 ms | 8.06 ms |

Concurrent same-key requests landed on different replicas and returned the same replay ID
replay-ddd9cd00aaad468fb8eb76fa38ddc2dc. PostgreSQL had one matching row. A different scenario
with that key returned 409. This specifically verifies cross-replica replay submission.
The existing Saga and approval invariants retain their own PostgreSQL tests.

One local snapshot recorded 12 connections to the main database, approximately 78 MiB per
API, 106 MiB for the worker, 22 MiB for HAProxy and 443 MiB for PostgreSQL. Container CPU in
that snapshot was 0.28–1.37% across those five components. This was a local sample.

## Worker, collector and alert checks

Stopping the worker left both APIs readable. The frontend API reported degraded worker
health at 50.0 seconds heartbeat age. Prometheus fired ProhoriWorkerStalledOrActionQueueOld
and returned it to inactive after the worker came back. A replay accepted while the worker
was down completed under the same durable ID after restart. Active notification dispatch
interruption was not exercised in that outage.

Stopping Collector for 90 seconds produced CollectorUnavailable and held the ingestion
watermark. Both replicas remained available. After restart the watermark advanced and the
error cleared. The deployment exports API and worker OTLP logs and traces. Collector export
requests returned 200. Existing simulation safety and recovery integration tests exercise
controller conflict, stale authorization, duplicate Saga protection, compensation and closure.

The isolated controller demonstration changed a real persisted simulated target from its
applied revision to the prior revision. An isolated Prometheus instance observed
ProhoriControllerRevertedAction transition inactive → firing → inactive after controller
convergence. This test used the existing Phase 7.1 Saga, with no main-stack simulator enablement.
Promtool also passed deterministic activation and recovery tests for all three alert rules.

The two-service pilot observed a healthy boundary at 120/120 successful on each service.
The following boundary recorded 100/240 failures on gateway-edge and 0/240 on payments-api.
The worker raised SEV-1 incident incident-cb78d526065a409788cb4049a35d559b for gateway-edge;
payments-api remained without a detection. Four observed evaluation lags ranged from
16.93 to 19.77 seconds. ProhoriPageBurn fired for gateway-edge tier 1 at 23:08:25 BST and later cleared after
the fresh page condition fell away. A database snapshot counted 14 completed scheduled
evaluations per service after 23:00 BST. This is a short local pilot.

The isolated worker ran the existing unavailable reasoning fault profile. For incident
incident-06011bde0bf14d36b82261b78db1be3c, session agent-88b414c9607141b8bffa9792f449a21a
recorded the provider failure and rules fallback. It abstained and left the incident in
NEEDS_REVIEW. The isolated stack returned to rules and L0. The experiment used no Groq
calls and did not terminate a real provider process.

A bounded six-minute backend read returned 10 API traces and 10 worker traces from Tempo,
and 10 log records for each from Loki. Ten was the per-query sample cap.

## Regression results

An all-options run from backend enabled TELEMETRY_INTEGRATION, MONITORING_HISTORY,
and MONITORING_INTEGRATION and ran .venv/Scripts/python.exe -m pytest -q --disable-warnings
against the migrated isolated TEST_DATABASE_URL. All 148 passed in 248.87 seconds.
After adding the confirmed-cause projection and provider status display, the PostgreSQL
regression passed 143 tests and explicitly skipped the six opt-in live checks already
covered in the all-options run. The local suite includes strict schema readiness, alert
grouping, controller reversion and the existing authorization and closure cases. Ruff
lint/format, ESLint, strict TypeScript, production Vite, container builds and promtool
checks passed.

## Alert grouping and historical acceptance

The bounded grouping projection retains original incident identities and evidence. It
requires a reviewed compatible mechanism, the same configuration change, a declared path
to the exact upstream, and onset within a one-minute grouping window. The unit case
included related symptoms, independent and missing topology cases, and a later recurrence.
The deployed read returned six separate recent incidents and no confirmed group. The full
15-of-22 Scenario O development fixture and consolidated notification behavior remain open.
External-store 72-hour backfill and native live exemplars were not verified in this checkpoint.
The existing 24-hour Prometheus retention is insufficient for the full backfill acceptance.

## Platform SLO and frontend

A sampled availability observation recorded 50 good readiness probes of 51 eligible,
98.04% measured availability and 14.17% of a one-hour window covered. Budget remaining
was unavailable pending complete history. A short development experiment cannot
establish monthly reliability. Edge rendered the actual platform health endpoint through
Nginx and HAProxy, including both replica identities, alert state, and valid SLO samples.

## Handoff

Platform health and grouping are served at /api/v1/platform/health and /api/v1/platform/alert-groups. Scheduled work, ingestion freshness
and notifications remain on /api/v1/slo/monitoring. Incident details, investigation evidence,
agent trajectories, safety evaluations and remediation Saga history keep their existing
routes and views. Phase 9 can consume these APIs. The full internal Phase 8 definition of
done still requires the open acceptance items listed in the deferred register.
