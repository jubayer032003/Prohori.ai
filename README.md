# PROHORI.AI

**Observe. Reason. Protect.**

PROHORI.AI investigates service incidents in the fictional Kolapata Pay mesh. The local stack ingests telemetry, evaluates reliability and supports deterministic causal investigation with operator review.

## What exists

- Python 3.12 FastAPI API and separate worker from one hexagonal modular monolith.
- Framework-free domain, ten mandatory ports, eight-stage pipeline contracts and exact incident lifecycle.
- PostgreSQL/Alembic foundation with event stream, CQRS projection, transactional outbox and idempotency records.
- Repeatable seed for eight documented services.
- 17-route React/Vite/strict TypeScript/Tailwind operational console (Overview, Scenario Lab, Unified Incident Workspace, Service Topology, Reliability, Evidence Explorer, Investigation, Agent Runtime, Distributed Traces, Safety, Approval Inbox, Remediation, Recovery Verification, Platform Health, Audit History, Learning, Settings) with Dark/Light themes, bundled Inter & JetBrains Mono variable fonts, and `Ctrl+K` Command Palette using live API data.
- Real Collector, Prometheus, Loki and Tempo with OTLP replay and bounded live queries.
- Validated fixture provenance, durable checkpoints, exact correlation and explicit evidence gaps.
- Durable investigations, four-source change coverage, structured configuration diffs, ranked causes and explicit abstention.
- Bounded custom Python agent runtime with typed tool execution gateway, independent authorization, human checkpoints, and durable execution trajectories.
- Evidence-grounded operational learning and calibration (`R14`, Alembic `20261205_0012`): versioned `operational_knowledge`, anti-poisoning correction validation, bounded cross-incident retrieval, `retrieve_operational_knowledge` read-only tool, recovery outcome reuse, deterministic `kolapata-eval-v1` attribution evaluation, and `Post-Incident Review` generation with **`No model retraining performed`**.
- Groq Cloud (`openai/gpt-oss-120b`) OpenAI-compatible LLM integration with free-tier token optimization, progressive evidence disclosure, shared rate limiting, and deterministic rules fallback.
- Architecture, unit, contract and opt-in PostgreSQL integration tests.
- Phase 12 customer-integration checkpoint: session authentication, isolated workspaces/projects,
  one-time ingestion keys, authenticated OTLP/HTTP metrics/logs/traces, trusted scope stamping,
  automatic service discovery and short-window customer incident evaluation, a customer console,
  and an independent OpenTelemetry-instrumented DemoShop. Live Docker/PostgreSQL/backend and
  customer-agent acceptance remains explicitly pending on this checkpoint.

See `docs/requirements-matrix.md` and `docs/phase-status.md` for honest requirement status, along with [Phase 10 Specification](docs/specifications/phase-10.md), [Learning Engine](docs/learning-engine.md), [Operational Knowledge](docs/operational-knowledge.md), [Attribution Evaluation](docs/attribution-evaluation.md), [Calibration](docs/calibration.md), [Phase 10 Validation](docs/verification/phase-10-validation.md), [Phase 9 Specification](docs/specifications/phase-09.md), [Design System](docs/design-system.md), [Frontend Architecture](docs/frontend-architecture.md), [Frontend API Contracts](docs/frontend-api-contracts.md), and [Operator Guide](docs/operator-guide.md).

## Customer Application Quick Start (Phase 12 checkpoint)

With Docker Compose available, run `scripts/start-customer-demo.ps1`, open
<http://localhost:5173/#applications>, register, create a project, and copy the ingestion key once.
Then configure `examples/demoshop` using [the customer integration guide](docs/customer-integration-guide.md).
The public local OTLP endpoint is <http://localhost:8000>; Collector and telemetry backend ports
remain private development infrastructure. See [Phase 12 validation](docs/verification/phase-12-integration-validation.md)
for the verified and pending boundaries.

## Demonstration Quick Start (Scenario Lab A–R)

Launch the local HA demonstration console (PostgreSQL, 2 FastAPI replicas + HAProxy, independent worker, Collector/Prometheus/Loki/Tempo, React frontend, isolated demo simulator):

```powershell
powershell -ExecutionPolicy Bypass -File scripts/start-demo.ps1
```

Open <http://localhost:5173/#scenario-lab> and unlock operator controls with the local token written to `tmp/demo/operator-token`. Run the automated **A–R** acceptance suite against the running stack:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run-scenarios.ps1 -Suite all -Mode deterministic
```

See [Demonstration Guide](docs/DEMO-GUIDE.md) and [Scenario A–R Acceptance Report](docs/SCENARIO-ACCEPTANCE.md) for the flagship walkthrough, contrasting cases, and verified run records. Note that bundled Scenario A–R fixtures are explicitly labeled `specification-derived`; official organizer fixtures remain absent.

The Reliability console evaluates stored canonical observations and pairs of one-minute counters.
Replay `reliability-gray`, select the completed replay in Reliability, set the minimum to 10 and
evaluate. The fixture has 20 eligible requests, of which 15 satisfy the default 250 ms objective.
Read [the evaluation contract](docs/slo-engine.md) and
[verification record](docs/verification/phase-3-validation.md) for supported inputs and limitations.

For unattended monitoring, set `PROHORI_SLO_LIVE_INGESTION=true` and
`PROHORI_SLO_SCHEDULED_SERVICES=["gateway-edge"]`, then recreate the backend and worker.
The Reliability page polls ingestion progress, scheduled evaluations, incidents and the
local notification inbox. See [the Phase 3.1 acceptance audit](docs/verification/phase-3.1-acceptance.md).

Use **Investigations** in the console to queue or inspect an incident. For a local development run,
replay `attribution-overflow` or `attribution-blind-spot`, set the minimum to 10 and record the
evaluation before selecting the resulting incident. See [Attribution engine](docs/attribution-engine.md)
and [Phase 4 verification](docs/verification/phase-4-validation.md).

Use **AI Agent** to follow bounded investigation sessions and review their proposals. Groq Cloud
(`REASONING_PROVIDER=groq`, `LLM_MODEL=openai/gpt-oss-120b`, private `GROQ_API_KEY`) powers live
multi-step tool-calling investigations with deterministic `rules` fallback. Rules reasoning also
works offline without credentials, and OpenAI (`PROHORI_REASONING_PROVIDER=openai`, `OPENAI_API_KEY`)
remains supported. Configure a private `PROHORI_INVESTIGATION_DEMO_TOKEN` for the development
operator controls. See [Reasoning providers](docs/reasoning-providers.md),
[Agent operations](docs/agent-operations.md), and
[Phase 5.1 Groq validation](docs/verification/phase-5.1-groq-validation.md).

## Docker setup

Requirements: Docker with Compose v2.

```bash
cp .env.example .env
docker compose up -d postgres
docker compose run --rm backend alembic upgrade head
docker compose run --rm backend python -m prohori.adapters.persistence.seed
docker compose up --build -d
```

Open the console at <http://localhost:5173>, API docs at <http://localhost:8000/docs>, health at <http://localhost:8000/health>, and telemetry status at <http://localhost:8000/api/v1/telemetry/status>.

Verify the running stack:

```bash
docker compose ps
curl http://localhost:8000/ready
curl http://localhost:8000/api/v1/services
curl http://localhost:5173/api/v1/system/status
curl http://localhost:8000/api/v1/telemetry/status
```

Shutdown:

```bash
docker compose down
```

The named PostgreSQL volume is retained. Use `docker compose down -v` only when you intentionally want to delete local database data.

## Native development

Backend:

```bash
cd backend
python -m venv .venv
.venv/Scripts/activate
python -m pip install -e ".[dev]"
alembic upgrade head
python -m prohori.adapters.persistence.seed
uvicorn prohori.api.app:create_app --factory --reload
```

On macOS/Linux activate with `source .venv/bin/activate`. Start the worker separately with `python -m prohori.worker.main`.

Frontend:

```bash
cd frontend
pnpm install
pnpm dev
```

Make shortcuts are `make setup`, `make dev`, `make migrate`, `make seed`, `make test`, `make lint`, `make build` and `make down`. The commands above are their Windows-friendly equivalents.

## Environment

Copy `.env.example` to `.env`. `PROHORI_DATABASE_URL` is required outside the Compose default. `PROHORI_CORS_ORIGINS`, `PROHORI_AUTONOMY_LEVEL` and `PROHORI_ADAPTER_MODE` are safe configuration boundaries. Never commit real credentials. The API never returns the database URL or secrets.

## Verification

The **Operational safety** panel evaluates a confirmed incident attribution and records a separate
operator decision. The default configuration withholds authorization when target state is missing.
See [Safety engine](docs/safety-engine.md) and [Operational authorization](docs/operational-authorization.md).

For isolated development remediation, enable the simulator in the backend and worker and use the
**Remediation** panel to queue an approved action. See [Infrastructure simulation](docs/infrastructure-simulation.md).

```bash
cd backend
pytest -m "not integration"
ruff check .
ruff format --check .

cd ../frontend
pnpm test
pnpm lint
pnpm typecheck
pnpm build
```

PostgreSQL constraint tests are explicitly separated:

```bash
set TEST_DATABASE_URL=postgresql+asyncpg://prohori:prohori@localhost:5432/prohori_test
pytest -m integration
```

For the real three-signal test, set `TELEMETRY_INTEGRATION=1` and keep Compose running. Queue a
replay with `python -m prohori.worker.replay_cli scenario-a` or use the console replay control.

Phase 1.1 was verified on Docker Desktop 4.101.0 / Engine 29.10.1: migrations reached head, the seed remained at exactly eight services after two executions, all 31 backend tests passed with PostgreSQL enabled, and the frontend reverse proxy returned live database-backed API responses.

## Architectural boundaries

`domain` imports no framework or infrastructure. The AST architecture test enforces this. API and future UI commands are driving adapters; PostgreSQL, telemetry, reasoning, Git and notification implementations are driven adapters behind domain-owned protocols. Concrete wiring belongs in `bootstrap.py`. Incident history is append-only, external effects use the outbox plus idempotency, and no model may bypass deterministic safety policy.

## Current limitations

Bundled scenario fixtures (`A–R`) are `specification-derived`. Internal Phase 11 verification ([requirements final acceptance](docs/verification/requirements-final-acceptance.md), [Phase 11 validation](docs/verification/phase-11-validation.md), [learning evaluation](docs/verification/learning-final-evaluation.md), and [chaos acceptance](docs/verification/chaos-final-acceptance.md)) verified external 72h Prometheus TSDB backfill (`scripts/verify_external_72h_backfill.py`), live exemplars (`/api/v1/telemetry/exemplars`), 18/18 A–R scenarios, allowlisted webhook & remote GitHub PR adapters, HA failover, and `kolapata-eval-v2` (`14` cases, `model_retraining=false`). External organizer fixtures, remote GitHub PR credentials, controller-native Kubernetes/Argo CD, external webhook secrets, and production-scale load remain tracked in the [deferred acceptance register](docs/deferred-acceptance.md).
`/ready` checks PostgreSQL and schema compatibility. `/health` reports process liveness.

### Deployed remediation demonstration

Use the separate Compose project documented in [Phase 7.1 validation](docs/verification/phase-7.1-validation.md). The main deployment keeps remediation disabled by default.

## Local high-availability deployment

Use the [HA Compose overlay](docs/high-availability.md) for two FastAPI replicas behind HAProxy
with one worker and shared PostgreSQL. Browse the Platform health panel on the existing
frontend. The local Phase 8.1 run verified one authorized simulated change across API
replicas, a compatible application-image rollback and linked traces for seven pipeline
stages. See the [Phase 8.1 validation](docs/verification/phase-8.1-validation.md),
[distributed tracing contract](docs/distributed-tracing.md) and
[deferred acceptance register](docs/deferred-acceptance.md).
