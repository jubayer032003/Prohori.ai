# Phase 11 Chaos, HA Failover & Platform Config Acceptance

## 1. Configuration Validation (`promtool` & OpenTelemetry Collector)

- **Compose Specifications (`config --quiet`):**
  - `compose.yaml` + `infrastructure/compose.ha.yaml` (default `L0`, simulator disabled): Passed cleanly.
  - `compose.yaml` + `infrastructure/compose.ha.yaml` + `infrastructure/compose.demo.yaml`: Passed cleanly.
- **Prometheus Config & Alert Rules (`prom/prometheus:v3.16.0`):**
  - `promtool check config /etc/prometheus/prometheus.yml`: `SUCCESS: 1 rule files found`.
  - `promtool check rules /etc/prometheus/platform.rules.yml`: `SUCCESS: 6 rules found`.
  - `promtool test rules /etc/prometheus/platform.rules.test.yml`: `SUCCESS` (`ProhoriPageBurn`, `ProhoriWorkerStalledOrActionQueueOld`, `ProhoriControllerRevertedAction` firing and recovery assertions).
- **OTel Collector:**
  - `/otelcol-contrib validate --config=/etc/otelcol-contrib/config.yaml`: Passed (`exit 0`).

## 2. Live HA Replica Failover & Worker Restart Tests

- **API Replica Interruption (`docker stop prohori-ai-backend-b-1`):**
  - Sent `20` HTTP requests through HAProxy `http://localhost:8000/api/v1/services` while `backend-b` was stopped: **20 / 20 HTTP 200** (`0` failed), all served by `api-a` (`{"api-a": 20}`).
  - Restarted `prohori-ai-backend-b-1`, waited for `healthy` status, and sent `20` HTTP requests through HAProxy: **20 / 20 HTTP 200** (`0` failed) distributed cleanly across both replicas (`{"api-a": 10, "api-b": 10}`).
- **Worker Interruption (`docker restart prohori-ai-worker-1`):**
  - Following restart, `/api/v1/platform/health` confirmed `worker.status = "healthy"` (`heartbeat_age_seconds = 2.94`), `replicas = {"api-a": "healthy", "api-b": "healthy"}`, all 4 telemetry stores `ready (200)`, and live Prometheus `/api/v1/alerts` actively evaluating `ProhoriPageBurn` (firing on `gateway-edge` & `kyc-service` from the live pilot) while `ProhoriWorkerStalledOrActionQueueOld` and `ProhoriControllerRevertedAction` stayed `inactive`.
- **Control Safety State:** Live controls verified intact at `autonomy = "L0"`, `effective_autonomy = "L0"`, `stopped = false`.
- **Honest Infrastructure Boundary:** PostgreSQL in local Compose remains a single instance (`prohori-db`); multi-node database HA is not claimed.
