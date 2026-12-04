# Phase 3 validation

## Arithmetic

The deterministic tests construct observations from the documented numerical inputs. These
checks do not constitute acceptance of the organizer's fixture pack.

| Case | Evaluated result |
|---|---|
| A, short window | 142 / 1,000 errors gives 14.2% and 142× at 99.9% |
| A, hour with clean preceding traffic | 142 / 12,000 errors gives 11.8333×. Tier 1 is below threshold |
| A, preceding data absent | Short window exceeds 14.4×. Long comparison and Tier 1 decision are undefined |
| B, canary removed | 18 / 25,758 stable errors gives 99.9301% availability and approximately 0.699×. With the canary included, 4,260 / 30,000 failed |
| D, retries | 3,600 / 32,400 failed attempts, 1,200 / 30,000 failed logical requests, 3 attempts per failed request, 1.08× load |
| Objective recomputation | A short-window availability stays at 85.8%, while burn changes from 142× to 14.2× when the target changes to 99% |
| Gray latency replay | 20 / 20 succeeded and 15 / 20 met 250 ms. p95 and p99 were 450 ms |
| Localized merchant | M-1007 failed 5 / 5 while the aggregate succeeded 5,995 / 6,000 |
| Full counter history in unit test | 4,321 samples yielded 432,000 eligible requests over 72 hours at 20× burn. A removed sample made Tier 4 undetermined |

## Run the live checks

```powershell
Set-Location F:\Prohori.ai
docker compose build backend worker frontend
docker compose run --rm backend alembic upgrade head
docker compose up -d
docker compose ps
Invoke-RestMethod http://localhost:8000/api/v1/telemetry/status

Set-Location backend
$env:TELEMETRY_INTEGRATION = '1'
# Point TEST_DATABASE_URL at the isolated local PostgreSQL test database.
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/python.exe -m ruff check src tests
.venv/Scripts/python.exe -m ruff format --check src tests
Set-Location ../frontend
npm run lint
npm run typecheck
npm run build
```

Replay `reliability-gray` for a request evaluation and `reliability-counters` for the paired
counter endpoint. In the console, use a minimum of 10 requests for the gray scenario and the
route `edge-payment` for the counter scenario. Tests verify replay, lookup of original
evidence, immutable objective recomputation, explicit long-window gaps and incident deduplication.

## Recorded verification

- PostgreSQL reached Alembic `20261204_0004`. All eight Compose services were running and all
  four telemetry readiness probes passed.
- Pytest passed 51 tests with both PostgreSQL and telemetry integration enabled. The suite
  includes six live integration tests and all 37 Phase 2 regressions.
- A recorded replay produced a SEV-2 `DETECTED` latency incident with 21 evidence references.
  Repeating the same recorded evaluation returned the same incident and evaluation IDs.
- The browser rendered the replay's 75% latency SLI and the undetermined burn decisions from
  the running API. The service policy preview also completed in the browser.
- Ruff lint and format checks, frontend ESLint, strict TypeScript, Vite build and Prometheus
  validation of four generated rules passed. The rules were syntax- and lint-checked with
  `promtool check rules --lint-fatal`. There is no live alert delivery claim.

## Coverage limits

The local system evaluates persisted inputs on demand. There is no continuous producer for
live canonical requests and coverage, no live scheduler acceptance test, and no complete
full-history stack test. Expanded replay fixtures and replica-level incident validation remain
open. Stored per-service defaults can be overridden per evaluation. The counter contract is
independent of occurrence replay and currently cannot source
raw production metrics or provide their counterfactuals. The histogram helper is unit-tested,
while the console uses exact per-request durations.
