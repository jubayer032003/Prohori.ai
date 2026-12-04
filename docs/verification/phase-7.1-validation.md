# Phase 7.1 deployed remediation verification

## Checkpoint recovery

Phase 7 started from 566a64183e3b8cd3c30c867dda41a08678629d26. The interrupted implementation
and verified console changes were recovered and pushed as 95918d68e757d267618d241a7ef8250201dc1b29
on main. The interrupted all-options run finished with 146 passing tests, including all six
live regressions. It took 234.80 seconds. The existing main-stack database remained on Alembic
20261204_0009 with eight catalog services and incident incident-d20697637e2349b4858488ff7ba82c0a.
The API, proxy, Collector, Prometheus, Loki and Tempo all answered their health or status checks.


## Regression results

The final all-options run passed 146 tests and failed one without skips. The three-signal
test's Tempo service search returned no results during its 15-second polling window. Later
read-back for that exact trace, 6f4c7e96c2ac3ea40c2918d2e552ff8d, returned HTTP 200 and the trace
appeared in a bounded service search. The three targeted telemetry and reliability checks
then passed in 3.85 seconds. This leaves a transient search-availability limitation and
no confirmed ingestion loss. The test deadlines and assertions were kept.

From backend, the all-options command was

~~~powershell
$env:TELEMETRY_INTEGRATION = '1'
$env:MONITORING_HISTORY = '1'
$env:MONITORING_INTEGRATION = '1'
.venv/Scripts/python.exe -m pytest -q --disable-warnings
~~~

TEST_DATABASE_URL pointed to the migrated isolated test database for both runs. The targeted
rerun used tests/integration/test_telemetry_pipeline.py and
tests/integration/test_reliability_pipeline.py. The eight focused Saga cases passed.
Ruff lint and formatting, ESLint, strict TypeScript, Vite, both Compose configurations, and
backend, worker and frontend image builds passed. No tests were skipped in the all-options run.

## Deployed development run

The two Compose projects used separate databases and telemetry volumes. The opt-in project ran
the real API, worker, and console with the rules provider and an ephemeral development operator.
The default project retained the Groq configuration, L0, and a disabled simulator. The run
made no Groq inference requests and executed no external infrastructure changes.

| Evidence | Recorded value |
|---|---|
| Before evaluation | slo-98b2321510ae1f27bc2b0aa9b2bb83c3 |
| Detected incident | incident-e2c3916212494a188c62791f5b5c1435 |
| Investigation and reviewed candidate | inv-08ccbcdbe69847c2a7281a1aecc98c2b / d98e0cedcb44417d4064f2f37353ef44 |
| Metric, log and trace evidence | prometheus-dd32ca3e380aca3d24259ea09fe26881 / loki-38c90fa7464ad65bfb210094e620eef1 / tempo-94767fce7397351bde5ce4136cfef04f |
| Proposal and safety evaluation | safe-d2026b39907e42df9dc7a5a509ea6785 |
| Approval | approve-6e79b0c851ad4e2d9ee530193985ccd0 |
| Authorized action digest | a3d5049239c7ceaf1dbbbb8a9dc45a4ef651e15bb34691dfe681bd6041e9a368 |
| Desired and applied base | 248e9c18ca4af0605f4fe25756d6440abeca7973 |
| Known-good Git baseline | 4a03860b0a58fc131a14a442666b634e37164526 |
| Saga | saga-82fb91038f5f46ddb4468d59290dedda |
| Final desired and applied revision | b59eb522a552acff32363a2c1d14ac9e08b3eb4735b25ab1a8bb199d39fdd26a |
| Verification event | Saga version 5, 22:44:30 BST |
| Closure | Saga version 6, 22:44:32 BST, completed / RESOLVED |

The real OTel path and reliability engine detected SEV-1 availability burn from 120 failed
out of 120 eligible development requests. Investigation returned one eligible candidate and
abstained from automatic selection. The development operator recorded a correction using the
existing attribution API after reviewing the exact Git change, joined overflow metric, source
proxy log and caller trace. All 13 persisted guards passed after scope, L2 and approval checks.
An unauthenticated execution request returned 403. An extra caller-supplied approval field
returned 422. The worker rechecked authorization in the same transaction as each mutation.

The simulated review, CI, desired staging and applied sync advanced through persisted events.
Sync updated only the two authorized fields of payments/DestinationRule/ledger-service,
restoring maxConnections from 20 to 200 and http1MaxPendingRequests from 10 to 100. The desired
and applied documents were read directly from PostgreSQL and matched the known-good Git baseline.
Unrelated host and load-balancer configuration survived. Duplicate submission returned the same
Saga and the same applied revision. The rebuilt packaged API and worker recovered the completed
Saga after restart. A subsequent duplicate kept the same Saga version and applied revision.
PostgreSQL retained six Saga events and six matching outbox entries. The hold was still pending when a closure request returned 409.

## Recovery

The hold uses a closed minute boundary after the configured observation-lateness interval,
so records near wall clock do not leave a permanent uncovered tail. The hold remains 300 seconds.
Part II R12 requires independent cause and symptom results with a hold. The 300-second value is
the repository's configured development policy. The effective hold covered 22:39–22:44 BST.

Exact applied configuration and revision established the configuration cause-removal result.
Actual synthetic request telemetry passed through Collector and Loki before the SLO evaluator
read 125 eligible requests, zero failures, 25 ms latency, full 300-second coverage and zero burn.
The synthetic producer derives post-sync traffic outcomes from the persisted connection pool.
Prometheus returned a pre-change overflow reading of 19 and post-change readings of 0. These
are development mechanism observations. Native controller telemetry acceptance remains open.
The separately recorded human closure moved the incident to RESOLVED after both checks passed.
The demo controls returned to L0 afterward.

The PostgreSQL regression cases retain stale revision, emergency stop, controller-failure
compensation, worker restart, missing-evidence escalation, continuing retry failures, and
latency-only failure. The recovery demo checks these boundaries through the approved APIs,
versioned commands and PostgreSQL state without inserting a finished Saga or incident state.
Edge rendered the six application panels and the real Saga and incident responses on the
separate console. It showed simulated provenance, approval, exact diff, applied revision,
synchronization, recovery coverage and the resolved state.

## Reproduce the isolated demonstration

Run from the repository root in a configured development workspace. The commands below use
PowerShell and a fresh demo project. The simulated mutation and operator decisions are part
of this authorized demonstration. The scripts are bound to loopback demo ports and the
separately named demo containers. Reuse a completed environment for inspection, with its
existing database and evidence preserved.

~~~powershell
docker compose build backend worker frontend
New-Item -ItemType Directory -Force tmp/phase71/changes | Out-Null
backend/.venv/Scripts/python.exe -c 'from secrets import token_urlsafe; from pathlib import Path; Path("tmp/phase71/operator-token").write_text(token_urlsafe(32))'
$env:PHASE71_OPERATOR_TOKEN = Get-Content tmp/phase71/operator-token
$demo = @('-p', 'prohori-phase71', '-f', 'compose.yaml', '-f', 'infrastructure/compose.remediation-demo.yaml')
docker compose @demo config --quiet
docker compose @demo up -d --wait postgres
docker compose @demo run --rm --no-deps backend alembic upgrade head
docker compose @demo run --rm --no-deps backend python -m prohori.adapters.persistence.seed
docker compose @demo up -d --wait
backend/.venv/Scripts/python.exe scripts/remediation_demo/prepare.py
backend/.venv/Scripts/python.exe scripts/remediation_demo/detect.py
backend/.venv/Scripts/python.exe scripts/remediation_demo/verify.py
~~~

Open [the demo console](http://127.0.0.1:15173/#remediation) and select the recorded Saga.
The runner writes its evidence summary under ignored tmp/phase71/acceptance.json. The default
console is on port 5173. Running the demo creates separate persistent volumes.

## Acceptance boundary and handoff

R6 and R12 have deployed development evidence. R11 has the simulated review, CI and sync Saga
plus a separate actual local Git review-ref contract. Remote infrastructure PRs, controller-native
sync, broader action types, and advanced or organizer scenario acceptance remain open in the
[deferred acceptance register](../deferred-acceptance.md). Phase 8 can consume the verified
development boundary without claiming full Part II acceptance.

- Durable execution, duplicate protection and verification: backend/src/prohori/adapters/persistence/remediation.py.
- Worker coordination: backend/src/prohori/worker/main.py.
- Applied and desired simulator state: backend/src/prohori/adapters/persistence/simulated_targets.py.
- Recovery decision: backend/src/prohori/domain/remediation.py.
- Authorization: backend/src/prohori/adapters/persistence/safety.py and backend/src/prohori/domain/safety/authorization.py.
- Event/outbox persistence: backend/src/prohori/adapters/persistence/reliability.py.
- Operational telemetry: backend/src/prohori/application/monitoring.py, backend/src/prohori/api/app.py and infrastructure/otel/collector.yaml.
