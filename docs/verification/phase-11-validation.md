# Phase 11 Validation Record

**Verified:** 2026-12-05 (UTC+6)
**Base Checkpoint:** `phase-10-learning-verified` (`9ab8ba21fdb20f67a6625d950f1326489625ced1`)
**Model Retraining:** **None (`model_retraining=false`)**

---

## 1. Automated Backend, Variant & Frontend Suites

- **Normal + PostgreSQL Backend Regression (`TEST_DATABASE_URL`)**: `192 passed, 6 skipped, 0 failed` (`ruff check backend scripts` clean; `ruff format --check backend scripts` across `171` files clean).
- **Opt-In Live Telemetry & History Integration (`TELEMETRY_INTEGRATION=1`, `MONITORING_HISTORY=1`, `TEST_DATABASE_URL`)**:
  - `test_monitoring_history.py`, `test_telemetry_pipeline.py`, `test_reliability_pipeline.py`: **5 passed, 0 failed** (`22.53s`), covering `replay-ba5b373028ff4e2798831076f58a0fe0` (`4,321` samples in `4.48s`), `30d` occurrence & timeslice budget replays (`-1.28`), 6-replica replay (`incident-c2a1d1f70eae42089eedc3c72ca9fe96`), live 3-signal Collector/Prometheus/Loki/Tempo replay, and `/api/v1/slo/evaluate`.
- **Opt-In Standalone Monitoring Autonomy (`MONITORING_INTEGRATION=1`, `TEST_DATABASE_URL`)**:
  - After `monitoring_cursor` caught up naturally to wall clock (`lag=2.9s`), `test_monitoring_autonomy.py` **1 passed, 0 failed** (`173.75s`): `slo-4fd73aec00cd3e02c999dc3a76de1460` (`100` failures -> `incident-cb78d526065a409788cb4049a35d559b`), `slo-b6d78ee45aaf90bea254d5861cc1bbde` (`200` failures deduplicated), notification delivery `incident-cb78d526065a409788cb4049a35d559b:1`.
- **Specification Variant Matrix & New Adapter Contracts**:
  - `test_specification_variants.py` (19 tests covering corrected Scenario B `4242`/`18`/`25758`/`30000` math, Scenario D `32400`/`3600`/`30000`/`1200` math, Scenario C policy vs non-policy `429`, 5m vs 1h Tier-1 windows, E/N replicas & latency, `UH`/`UT`/ambient/`kubernetes_audit`, grouping, 10 safety variants, metastability recovery, `counter_reset` & `scrape_gap`), `test_telemetry_exemplars_and_backfill.py`, `test_webhook_notification.py` (live `127.0.0.1` loopback receiver), and `test_github_pr_adapter.py`: **all passing**.
- **Frontend (`frontend/`)**: Vitest **4 files / 14 passed**, `tsc -b` **0 errors**, `eslint . --max-warnings 0` **0 warnings**, Vite production build clean.

## 2. Live Infrastructure, Backfill, Exemplars & Multi-Service Pilot

- **External 72-Hour Prometheus TSDB Backfill (`scripts/verify_external_72h_backfill.py`)**:
  - Real `prom/prometheus:v3.16.0` blocks generated via `promtool tsdb create-blocks-from openmetrics` and queried live over `TelemetryGateway.query_counter_history`:
  - `gateway-edge` (`4,321` samples): Tier 1–4 burn `[True, True, True, True]` (`40.0x`, `40.0x`, `13.362x`, `4.924x`, SLI `0.995076`).
  - `payments-api` (`4,321` samples): Tier 1–4 burn `[False, False, False, False]`, `518,400` eligible, SLI `1`.
  - `checkout-api` (`4,315` samples, 10m scrape outage + reset): exact `scrape_gap`, `counter_reset`, and `no_data_alert=True`.
- **Live Metric Exemplar Retrieval (`scripts/verify_live_exemplars.py`)**:
  - Real OTLP trace + counter exemplar exported via `otel-collector:8889` -> scraped by Prometheus -> queried via `GET /api/v1/telemetry/exemplars`: returned `trace_id=8707533aa7393436446f337ce7554e84`, `span_id=e09616cbc3435615`, `trace_available=True`, `tempo_locator=/api/traces/8707533aa7393436446f337ce7554e84`.
- **Controlled 4-Service OTLP Pilot (`scripts/verify_multiservice_monitoring.py`)**:
  - `720` observations injected across 4 `edge_path=true` services (`scheduled_boundary=2026-12-04T22:43:00+00:00`):
    - `fx-rates-service` (`240` eligible, `0` failed, `lag=15.69s`)
    - `gateway-edge` (`360` eligible, `100` failed, deduplicated to `incident-cb78d526065a409788cb4049a35d559b`, `lag=18.95s`)
    - `kyc-service` (`120` eligible, `90` failed, isolated `SEV-1 availability_burn` `incident-f92bd807677c49108b0603291161e339`, `lag=21.02s`)
    - `payments-api` (`240` eligible, `0` failed, `lag=23.19s`)
  - Default `PROHORI_SLO_LIVE_INGESTION=false` and `PROHORI_SLO_SCHEDULED_SERVICES=[]` restored afterward.

## 3. Scenario A–R, Learning `kolapata-eval-v2`, Groq & Browser Verification

- **Scenarios A–R (`scripts/run-scenarios.ps1 -Suite all -Mode deterministic`)**: **18 / 18 PASS (`55 / 55` checks)**; repeatability run on Scenario `B` (`run-b-087af4c77b2c4faf`) also passed `3/3` without deleting prior incidents. See [Scenario Acceptance Results](scenario-acceptance-results.md).
- **Learning Evaluation (`kolapata-eval-v2`, `eval-f1a3e872540039ea6c194f02`, Tempo trace `e21f55e74d08d317c33b4067ef52be3a`)**: `14` cases, `10` exact/correct, `0` incorrect, `3` appropriate abstentions, `1` intentional pre-learning tie (`attribution_precision=1.0`, `correct_abstention_rate=1.0`, `unsupported_attribution_rate=0.0`, `evidence_path_completeness_rate=0.7857`, `model_retraining=false`). See [Learning Final Evaluation](learning-final-evaluation.md).
- **Controlled Live AI (Groq `openai/gpt-oss-120b`)**: Scenario `I` (`run-i-53b57fba00594561`, `PASS 3/3`): `agent-4eff1c5942834fdba6e123b16328a5e7` executed 4 non-duplicate Groq tool steps (`7,306` actual total tokens, `using_fallback=false`) before halting safely at `provider_token_reservation_limit`.
- **HA Chaos & Config Checks**: See [Chaos Final Acceptance](chaos-final-acceptance.md).
- **Live Browser Audit (`http://localhost:5173`)**: All 17 routes + Journeys A–I audited with **0 console errors**, **0 HTTP >= 400 across all 17 routes & active workspaces**, Dark/Light theme switching, and mobile `390x844` zero horizontal overflow (`bodyWidth=380`, `maxChildRight=364`). Two minor UX items spotted during the audit (`safety_authorized_with_approval` post-TTL check for already-completed `Scenario A` runs and `DistributedTraces` `initialTraceId` hash sync) were fixed and verified before final commit.
