# Phase 3.1 acceptance audit

Baseline `f5797f4`. All eight Compose services were running and Alembic reported
`20261204_0004`. Previous test evidence is recorded in phase-3-validation.md.
Authority is the official specification, especially Part II §§17–19.

| Criterion | Baseline status | Implementation and baseline evidence | Corrective action |
|---|---|---|---|
| R1 logical SLI, configurable exclusions, overlaps, counterfactuals | IMPLEMENTED_AND_VERIFIED | domain/slo/evaluator.py, test_reliability.py and replay API | Keep math and exercise it through autonomous acquisition |
| R1 window coverage, four AND decisions, exact arithmetic | IMPLEMENTED_AND_VERIFIED | evaluator.py and counters.py, mathematical tests | Verify all tiers with stored historical data |
| R1 complete rolling budget and recomputation | PARTIALLY_IMPLEMENTED | evaluator.py, full-history unit and live replay policy tests | Run complete observed coverage in stack |
| R1 continuous live canonical acquisition and paging | NOT_IMPLEMENTED | replay and manual evaluation only | Add typed Collector-to-Loki acquisition and durable worker scheduling |
| R3 internal vs external errors and retry amplification | IMPLEMENTED_AND_VERIFIED | evaluator.py and corrected D regression | Preserve input-driven ratios |
| R3 exact directional service, route and merchant scope | IMPLEMENTED_AND_VERIFIED | evaluator.py, detection.py and unit checks | Exercise through persisted observations |
| R3 six replicas, exact failing replica and uncertainty | PARTIALLY_IMPLEMENTED | pod identity only, detection.py | Require observed replica coverage for healthy labels |
| R8 counter resets, gaps, missing samples, 72-hour history | PARTIALLY_IMPLEMENTED | counters.py, small live replay plus 72-hour unit test | Run real historical application path |
| R8 no-data, latency and traffic guards, merchant visibility | PARTIALLY_IMPLEMENTED | detection.py, gray replay and merchant unit test | Distinguish zero traffic and backend availability in operation |
| R8 occurrences, timeslices and Prometheus export | PARTIALLY_IMPLEMENTED | evaluator.py and export adapter, incomplete-budget test and promtool | Verify positive full-history timeslice budget |
| Durable scheduling, retries, worker recovery | PARTIALLY_IMPLEMENTED | worker/main.py opt-in loop | Add unique leased jobs, bounded retry and runtime status |
| Atomic incident and notification delivery | PARTIALLY_IMPLEMENTED | persistence/reliability.py, transactional outbox and idempotency tests | Dispatch through Notification port and test recovery |
| Official fixtures | EXTERNALLY_BLOCKED | fixtures contain development datasets only | Verify labeled development scenarios, retain fixture limitation |

## Executed acceptance

Runtime on 2026-12-04 used the existing Compose stack and PostgreSQL volume, upgraded to
`20261204_0005`.

| Criterion | Command / evidence | Observed result | Status |
|---|---|---|---|
| R1 real acquisition and true healthy window | `MONITORING_INTEGRATION=1 pytest -s tests/integration/test_monitoring_autonomy.py`, `slo-87d89fbb2d03b00ce2fc9a19fb045a90` | 120 eligible, no failures, 300 s of verified short-window coverage, Tier 1 false, no incident | IMPLEMENTED_AND_VERIFIED |
| R1 live automatic burn and deduplication | Same test. `slo-1853b9f9e72a021cbad11bff3ede378d`, `slo-4179631d6293a6582af1344024764bf7` | 100/240 then 200/360 failed, Tier 1 true, same SEV-1 incident `incident-cb78d526065a409788cb4049a35d559b`. The second and third OTLP batches were each sent twice | IMPLEMENTED_AND_VERIFIED |
| R1 corrected A/B/D, exclusion overlaps and target invariance | `pytest tests/unit/test_reliability.py` | Scenario arithmetic and metamorphic checks passed. Explicit history and low-traffic guards preserved | IMPLEMENTED_AND_VERIFIED |
| R8 persisted 72-hour history | `MONITORING_HISTORY=1 pytest -s tests/integration/test_monitoring_history.py`, `replay-ddbdd6adb93c4368af754540c50fce7a` | 4,321 canonical counter samples, all four AND decisions true at 20×, 432,000 requests for tier 4. 22.47 s from replay submission through retrieval | IMPLEMENTED_AND_VERIFIED for canonical replay |
| R1/R8 complete and incomplete budgets | Same historical check. `replay-2799d4375f7e493e8f58eae7add0bf18` | 30 days, 2 bad / 720 occurrences or slices. 0.72 allowed, −1.28 remaining and exhausted. Short replay integration returns unavailable 30-day allowance | IMPLEMENTED_AND_VERIFIED |
| R3 merchant, replica and severity | `pytest tests/unit/test_reliability.py` | Localized merchant failure, exact six-replica classification plus unknown replica, and stronger evidence elevating a localized pod to SEV-1 | IMPLEMENTED_AND_VERIFIED at domain boundary |
| R8 counter gaps, resets, zero and low traffic | `pytest tests/unit/test_reliability.py tests/integration/test_reliability_pipeline.py` | Missing or reset counter intervals produce gaps, complete zero distinct from no data, low traffic suppresses paging | IMPLEMENTED_AND_VERIFIED for evaluated observations |
| Durable job recovery, concurrent claim and retry | `pytest tests/integration/test_monitoring_recovery.py`, plus `docker compose restart worker` during the live demonstration | One competing claim won, expired lease reclaimed, stale owner rejected, runtime scan resumed and next incident evaluation reused the incident | IMPLEMENTED_AND_VERIFIED |
| Notification | Same lease test, live demonstration and Chromium | Retry persisted then delivered in PostgreSQL. Live receipt `incident-cb78d526065a409788cb4049a35d559b:1` delivered at 17:12:16 BST in one attempt and appeared in the operator inbox | IMPLEMENTED_AND_VERIFIED |
| Collector outage | 90-second stop/start with monitoring and incident API probes | `CollectorUnavailable` reported, existing 540 evidence links available, scan watermark advanced after restart | IMPLEMENTED_AND_VERIFIED for outage detection and cursor recovery |
| Loki and PostgreSQL interruption | Separate targeted Compose stop/start, `/api/v1/telemetry/status` and `/ready` | Loki unavailable while Tempo stayed ready. Ingestion reported a connection timeout and recovered. PostgreSQL readiness changed 200 → 503 → 200 and the same incident remained readable | IMPLEMENTED_AND_VERIFIED |
| Six-replica runtime scope | `MONITORING_HISTORY=1 pytest -s tests/integration/test_monitoring_history.py` | Replay `replay-a405a253496c48b6b2a82aab1430b64a` gave five covered healthy replicas, one affected replica and SEV-2. Evaluation `slo-0a07d93a31c025a6b97d620eac07d15b` had 1 / 6 failures and an undetermined Tier 1 | IMPLEMENTED_AND_VERIFIED |
| Live policy recalculation | Same `evaluated_at` with `target=0.99` via `POST /api/v1/slo/evaluate` | SLI stayed at 58.3333%. Burn changed from 416.6667× to 41.6667×. Stored `slo-1853b9f9e72a021cbad11bff3ede378d` retained the earlier result | IMPLEMENTED_AND_VERIFIED |
| Phase 2 three-signal regression | `TELEMETRY_INTEGRATION=1 pytest -s -q` | Initial Tempo lookup missed a reused fixture trace. Scoped emitted replay trace IDs by session and retained original IDs. Final regression run retrieved all three signals | IMPLEMENTED_AND_VERIFIED |

The three live demonstration batches each carried 120 request and 60 explicit coverage logs
through OTLP, Collector and Loki. The two failing batches were resent for deduplication.
These were controlled local development inputs. The 72-hour and 30-day datasets used the
synthetic replay clock and stored canonical observations. They did not backfill 72 hours or
30 days into external telemetry backends.

The final regression run recorded 58 passing tests with the autonomy test selected separately.
That opt-in test passed again on the rebuilt backend, using scheduled evaluations
`slo-fb96207ee2eafc0d5d25d372ffeec3ff` and `slo-152e2efd90346c217f77b92b94dca872`.
The notification test also verified that the durable outbox retains the failed attempt after a
successful retry. Ruff, ESLint, strict TypeScript, Vite, Compose configuration, Chromium smoke
checks and the four exported Prometheus rules passed.

## Open gates

- The live acquisition scan is bounded and replay history is verified through PostgreSQL.
  A long-history backfill through external stores and performance under sustained concurrent
  production-scale load remain unverified.
- The Collector outage verifies degradation and recovery for telemetry already accepted by
  the supported stream. Production agent buffering and upstream delivery during the outage
  are separate producer responsibilities.
- The milestone remains gated on the complete set of internally testable scenario variants
  and failure acceptance. Official organizer fixtures remain unavailable.
