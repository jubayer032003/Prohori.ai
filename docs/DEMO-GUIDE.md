# PROHORI.AI Demonstration Guide

**Observe. Reason. Protect.**

This guide describes how to launch and demonstrate the PROHORI.AI Incident Intelligence and Safe Remediation Console on a local Windows/Docker Compose environment. All scenarios use explicitly labeled `specification-derived` development fixtures replayed through the real FastAPI, PostgreSQL, OpenTelemetry Collector, Prometheus, Loki, Tempo, worker, safety authority, remediation Saga, and verification engines.

## Prerequisites

- Docker Desktop with Compose v2 (`docker compose`) running.
- Python 3.12+ virtual environment at `backend/.venv` (for automated acceptance runner and local tests).
- Optional for Live AI mode: `.env` configured with `REASONING_PROVIDER=groq`, `LLM_MODEL=openai/gpt-oss-120b`, and `GROQ_API_KEY` (never commit `.env`). Deterministic `rules` mode works offline without credentials.

## 1. Launch the Demo Stack

From the repository root (`F:\Prohori.ai`):

```powershell
powershell -ExecutionPolicy Bypass -File scripts/start-demo.ps1
```

What `start-demo.ps1` does:

1. Generates a fresh ephemeral development operator token under ignored `tmp/demo/operator-token` (never printed or committed).
2. Builds backend, worker, migrate, and frontend images and runs Alembic migrations (`20261205_0014`) plus idempotent service catalog seeding.
3. Starts the 11-service HA stack (`postgres`, `backend`, `backend-b`, `worker`, `frontend`, `haproxy`, `otel-collector`, `prometheus`, `loki`, `tempo`, `blackbox`) with isolated simulator execution enabled for Scenario Lab runs (`PROHORI_DEMO_PROFILE=true`) and global autonomy initialized conservatively at `L0`.
4. Verifies `/ready`, Scenario Lab fixture readiness (`18 / 18`), and primary/fallback provider status.

Endpoints after startup:

- **Web Console**: <http://localhost:5173>
- **Integrations**: <http://localhost:5173/#integrations>
- **Scenario Lab**: <http://localhost:5173/#scenario-lab>
- **API Docs (via HAProxy)**: <http://localhost:8000/docs>

### Connecting an external application (`examples/demoshop`)

1. Start the safe default HA stack (`docker compose -f compose.yaml -f infrastructure/compose.ha.yaml up -d`) or demo stack.
2. Open <http://localhost:5173/#integrations> (or click **Connect Application** from **Overview**), unlock with the local operator token in `tmp/demo/operator-token`, and register an application (e.g., `DemoShop`, service `demoshop-api`, environment `development`, type `nodejs`).
3. Copy the one-time `ph_live_...` API key, OTLP endpoint (<http://localhost:8000>), and generated SDK snippet.
4. Configure and start the independent Express DemoShop in `examples/demoshop` (`http://localhost:3001`) with `PROHORI_OTLP_ENDPOINT`, `PROHORI_API_KEY`, `OTEL_SERVICE_NAME`, and `DEPLOYMENT_ENVIRONMENT`. Standard OTLP/HTTP metrics, logs, and traces flow through `POST /v1/{metrics,logs,traces}` into Prometheus, Loki, and Tempo, automatically register the service, evaluate reliability/incidents, support **Investigate with AI**, and observe recovery once healthy traffic resumes.

To unlock operator actions (launching runs, toggling Emergency Stop, changing autonomy, confirming attributions, approving/executing remediations, closing incidents) in the browser:

1. Read your local token from `tmp/demo/operator-token` (for example: `Get-Content tmp/demo/operator-token`).
2. Unlock via the **Operator Session** popover in the top bar (or the Operator Token bar in **Scenario Lab** / **Settings**). Also available: Dark/Light theme toggle and `Ctrl+K` (`Cmd+K`) Command Palette across all 17 routes.

---

## 2. Five-Minute Flagship Walkthrough (Scenario A)

1. **Overview (`#overview`)**: Point out live active incidents, monitored Kolapata Pay services (8 seeded services across [Service Topology](http://localhost:5173/#topology)), and the global header (`DEVELOPMENT SIMULATION`, `Provider`, `Autonomy: L0`, `Health: Healthy`, pending approvals, Dark/Light toggle, `Ctrl+K` search, and `Emergency Stop`).
2. **Open Scenario Lab**: Click **Open Scenario Lab**. Show the **Demonstration Readiness Panel** (`18/18` fixtures validated, PostgreSQL/Worker/Telemetry/Simulator healthy) and the full **A–R** scenario catalog.
3. **Launch Scenario A (Connection Pool Overflow)**: Select reasoning mode (`Deterministic` for predictable timing or `Live AI` to observe real Groq `openai/gpt-oss-120b` calls) and click **Run Scenario**.
4. **Watch the 8-Stage Pipeline & Incident Workspace**: On the **Scenario Execution Detail** page (`#scenario-lab/run/{id}`), inspect telemetry replay (`Collect` -> `Observe`), SEV-1 `availability_burn` detection, linked `503` / `UO` / `upstream_rq_pending_overflow` evidence, and competing candidate ranking (`Correlate` -> `Attribute`) pointing to `DestinationRule/payments/ledger-service` (`maxConnections: 200 -> 20`, `http1MaxPendingRequests: 100 -> 10`). Open the **Unified Incident Workspace** (`#incidents/{id}`) to inspect Evidence, Topology impact, Investigation diffs, Distributed Traces (`#traces`), Safety, and Verification tabs together.
5. **Human Attribution & Safety Authorization (`Decide`)**:
   - Confirm attribution if prompted.
   - Raise autonomy from `L0` to `L2` via **Safety & Controls** / **Settings**, then click **Evaluate Safety** to execute all 13 deterministic safety guards (`emergency`, `human_recency`, `self_heal_ownership`, `control_version`, `autonomy`, etc.).
   - Click **Approve** on the pending operator approval checkpoint in the Scenario Execution view or **Approval Inbox** (`#approvals`) (bound by SHA-256 action digest, target revision, and control version).
6. **Simulated Remediation & Accelerated Recovery Verification (`Remediate` -> `Verify`)**:
   - Click **Apply Simulated Fix** (`accelerated_replay: true` inside the isolated demo target table).
   - Approve the simulated Git/PR review when `waiting_for_review` appears.
   - Inspect **Recovery Verification** (`#verification`) as `ScenarioLabService` emits post-sync recovery telemetry derived from the restored `200 / 100` target fields over a 300-second replay window (`cause_removed=True`, `symptoms_resolved=True`, `failed=0`).
   - Click **Close Incident** to transition the incident to `RESOLVED`.
7. **Acceptance Verification, Audit & Safe Reset**:
   - Show the **Result & Acceptance** panel reading **PASS (6/6)** and confirm the immutable event trail in **Audit History** (`#audit`).
   - Restore global autonomy back to **`L0`** via **Settings** / **Safety** before contrasting scenarios.

---

## 3. Contrasting Scenarios (Recommended Follow-Ups)

- **Scenario F — Protected Human Emergency Change**: Shows identical pool collapse evidence to Scenario A, but attribution matches commit `EMERGENCY-42` by a human 22 minutes prior. Safety blocks remediation (`emergency=block`, `human_recency=require_review`) with `0` mutations (`PASS 3/3`).
- **Scenario G — GitOps Controller Conflict**: `DestinationRule/payments-gitops/ledger-service` is owned/managed by `argocd`; safety blocks direct imperative mutation (`self_heal_ownership=block`), preventing reconciliation fights (`PASS 3/3`).
- **Scenario H — Failed Recovery Protection**: Remediation restores the `DestinationRule`, yet symptoms continue during the 300-second accelerated hold. Independent verification records `cause_removed=True` and `symptoms_resolved=False`, escalates to `ESCALATED`, and refuses premature closure (`PASS 3/3`).
- **Scenario P — Telemetry Blind Spot**: Trace/log blind spot prevents linking change evidence to failure; the engine records explicit evidence gaps, abstains (`proposal=None`), and sets `NEEDS_REVIEW` without guessing (`PASS 3/3`).
- **Scenario Q & R — Agent Guardrails**: **Q** flags prompt-injection strings in logs (`SUSPICIOUS_FLAGGED`), redacts raw secrets, and blocks unauthorized tool calls; **R** catches non-allowlisted tools, out-of-scope evidence citations, duplicate loops, and halts cleanly under budget limits with `0` mutations (`PASS 3/3`).
- **Learn Stage (`#learning` & `#incidents/{id}`)**: Inspect the **Knowledge Library** (with interactive Detail & Invalidation drawer), **Human Feedback History**, **Learning Activity** (retrievals with Tempo trace links), and **Evaluation & Calibration** (`Run Evaluation Dataset` executing `kolapata-eval-v1` with Before/After tie-break gain and Recharts chart, explicitly flagged `model_retraining=false`). On `#incidents/{id}`, inspect **Historical Operational Knowledge** advisories and the **R14 Post-Incident Review** completeness summary.

---

## 4. Automated Full-Suite Acceptance Runner

Run all 18 scenarios (`A–R`) end-to-end against the running backend:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run-scenarios.ps1 -Suite all -Mode deterministic
```

Run the flagship subset (`A, F, G, H, I, M, P, Q, R`):

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run-scenarios.ps1 -Suite flagship -Mode deterministic
```

Verify Live AI inference on a single scenario (consumes Groq API quota):

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run-scenarios.ps1 -Scenario I -Mode live_ai
```

Reports are written to `tmp/demo/scenario-acceptance.json`. Phase 11 live acceptance records (`18/18` PASS), `kolapata-eval-v2` evaluation (`14` cases, `model_retraining=false`), external 72h Prometheus backfill (`scripts/verify_external_72h_backfill.py`), live exemplar checks (`scripts/verify_live_exemplars.py`), and 4-service live pilot (`scripts/verify_multiservice_monitoring.py`) are documented under `docs/verification/`.

---

## 5. Stop Stack Cleanly

Stop containers while preserving the PostgreSQL `prohori-db` volume:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/stop-demo.ps1
```
