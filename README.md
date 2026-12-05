<div align="center">

# PROHORI.AI

### Observe. Reason. Protect.

**Evidence-driven incident intelligence and human-controlled remediation for service meshes**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=flat-square&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=111827)
![OpenTelemetry](https://img.shields.io/badge/OpenTelemetry-Collector-7B5CD6?style=flat-square&logo=opentelemetry&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![Safety](https://img.shields.io/badge/Default_Autonomy-L0-10B981?style=flat-square)

</div>

## Project overview

**PROHORI.AI is an evidence-driven, human-controlled incident commander for service meshes.** It decides whether an SLO is truly burning, correlates metrics, logs, traces, and changes, attributes the failure mechanism, proposes the safest recovery, and refuses to act unless deterministic policy allows it.

Built for the fictional **Kolapata Pay** mesh and the **CHA-BAGAN OPS AI** challenge, the platform turns fragmented operational signals into a defensible incident decision. It implements the complete required workflow:

```text
Collect -> Observe -> Correlate -> Attribute -> Decide -> Remediate -> Verify -> Learn
```

The AI can investigate. It cannot overrule policy, invent evidence, raise its own autonomy, or close an incident.

### Navigation

- [Why PROHORI.AI](#why-prohoriai)
- [Features](#features)
- [Verified results](#verified-at-a-glance)
- [Five-minute demo](#five-minute-judge-walkthrough)
- [R1-R17 coverage](#official-r1-r17-coverage)
- [Architecture](#architecture)
- [Safety model](#safety-is-outside-the-model)
- [Connect an application](#connect-a-real-application)
- [Setup](#standard-setup)
- [Technology](#technology)

## Why PROHORI.AI

Most incident tools stop at dashboards, alerts, or chat. PROHORI.AI closes the operational loop:

| Question | Evidence-backed answer |
| --- | --- |
| Is this a real customer-impacting failure? | Exact SLI, exclusions, latency, merchant, low-traffic, error-budget, and multi-window burn evaluation |
| What actually caused it? | Mechanism-based ranking across telemetry and four change sources, with explicit abstention |
| Is intervention safe? | A deterministic 13-guard authorization chain outside the model |
| Who controls the action? | Named human checkpoints, action digests, autonomy levels, and an emergency stop |
| Did the recovery work? | Cause removal and symptom recovery verified separately over a hold period |
| Does the platform improve? | Versioned correction reuse and post-incident learning with **no model retraining** |

## Features

### Incident intelligence

- **Three-signal observability:** ingests metrics, logs, and traces through a real OpenTelemetry Collector into Prometheus, Loki, and Tempo.
- **Automatic service discovery:** registers authenticated external applications and their services without a manually maintained catalog.
- **Honest SLO evaluation:** calculates availability, latency, exclusions, low-traffic behavior, merchant health, error budgets, and all four burn tiers.
- **Automatic incident detection:** creates evidence-linked incidents when reliability policies or short-window thresholds are violated.
- **Exact evidence correlation:** joins requests, exemplars, logs, traces, spans, services, and changes using stable identifiers.
- **Mechanism-based attribution:** ranks competing causes from Git, GitOps, Kubernetes audit, and feature-flag history instead of choosing the newest change.
- **Explicit abstention:** records missing sources and asks for review when available evidence cannot support an exact attribution.
- **Blast-radius analysis:** separates customer impact from retry amplification and identifies affected routes, replicas, services, and merchants.

### Safe agentic operations

- **Bounded AI investigation:** uses Groq, OpenAI-compatible providers, or deterministic rules through typed, scoped tools.
- **Human checkpoints:** supports confirmation, correction, plan editing, approval, takeover, emergency stop, and human-only closure.
- **Deterministic safety authority:** evaluates 13 ordered guards outside the model before any operational action.
- **Protected tool execution:** requires allowlisted tools, validated arguments, least privilege, dry-run support, and idempotency keys.
- **GitOps remediation Saga:** coordinates safety evaluation, revert preparation, approval, CI, synchronization, compensation, and verification.
- **Independent recovery proof:** records cause removal and sustained symptom recovery separately before closure is permitted.
- **Prompt-injection defense:** treats logs, spans, commits, and pull-request text as untrusted data and records suspicious instructions as evidence.
- **Durable budgets and trajectories:** persists model calls, tool calls, guard decisions, timing, token use, and loop detection for replay.

### Platform and operator experience

- **Operational learning:** creates versioned knowledge, reuses validated corrections, and generates post-incident reviews without retraining the model.
- **High-availability API:** runs two HAProxy-balanced API replicas with a separate worker and shared PostgreSQL authority.
- **Append-only audit history:** preserves incident events, decisions, approvals, actions, and previous resolutions without rewriting history.
- **Reliable external effects:** uses a transactional outbox and durable deduplication for at-least-once delivery.
- **Self-observability:** emits platform metrics, logs, and traces with internal SLO alerts and a worker dead-man switch.
- **Premium operator console:** provides 17 responsive views, dark/light themes, live states, and a `Ctrl+K` command palette.
- **Scenario Lab:** demonstrates the full A-R acceptance matrix, including blind spots, prompt injection, faulty models, and failed recovery.
- **External application gateway:** issues one-time hashed ingestion keys and securely accepts bounded OTLP/HTTP payloads.

## Verified at a glance

| Evidence | Result |
| --- | ---: |
| Specification-derived scenarios A-R | **18/18 passed, 55/55 checks** |
| Current backend audit | **166 passed, 40 environment-dependent skips** |
| Current frontend audit | **15/15 passed; lint, typecheck, and production build clean** |
| Learning evaluation | **10/10 exact, 1.0 precision, 0 unsupported attributions** |
| API replica failover | **20/20 requests succeeded with one replica stopped** |
| Recorded browser audit | **17 routes, 0 console errors, 0 HTTP errors** |
| Live telemetry | **Prometheus + Loki + Tempo through a real OpenTelemetry Collector** |

Every bundled scenario is labeled `specification-derived`. Official organizer fixtures and unavailable external production control planes are never represented as completed acceptance.

## Five-minute judge walkthrough

### 1. Launch the complete platform

Prerequisite: Docker Desktop with Compose v2.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/start-demo.ps1
```

This launches PostgreSQL, two FastAPI replicas, HAProxy, an independent worker, React, OpenTelemetry Collector, Prometheus, Loki, Tempo, Blackbox Exporter, and an isolated remediation simulator.

- Console: <http://localhost:5173>
- Scenario Lab: <http://localhost:5173/#scenario-lab>
- API docs: <http://localhost:8000/docs>

Unlock operator actions with the local token in `tmp/demo/operator-token`. The platform begins at the safe default: **autonomy L0**.

### 2. Run Scenario A - Connection Pool Overflow

Use deterministic mode for a predictable presentation and watch PROHORI.AI:

1. ingest metrics, logs, and traces;
2. detect a SEV-1 availability burn;
3. correlate `503`, `UO`, request, trace, and pending-overflow evidence;
4. identify the exact `DestinationRule` fields changed from `200/100` to `20/10`;
5. request human attribution confirmation and exact-action approval;
6. execute all 13 deterministic safety guards;
7. run the isolated Git/PR remediation Saga;
8. verify a 300-second recovery window with zero failures; and
9. require a human decision before closure.

The final acceptance panel reports **PASS 6/6**, and Audit History preserves the complete trajectory.

### 3. Prove the guardrails

- **F - Protected Human Emergency:** recent emergency work is protected; no mutation occurs.
- **G - GitOps Controller Conflict:** controller ownership blocks an unsafe imperative write.
- **H - Failed Recovery:** cause removed, symptoms persist, incident escalated.
- **P - Telemetry Blind Spot:** missing evidence returns `NEEDS_REVIEW`, not a fabricated cause.
- **Q - Prompt Injection:** instructions hidden in logs and commits are ignored and recorded as evidence.
- **R - Faulty Model:** malformed JSON, invented evidence, unsafe tools, and repeated plans are rejected.

Run the complete A-R suite:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run-scenarios.ps1 -Suite all -Mode deterministic
```

See the [five-minute demonstration guide](docs/DEMO-GUIDE.md) and [A-R acceptance record](docs/verification/scenario-acceptance-results.md).

## Official R1-R17 coverage

All requirements are mandatory. This table keeps the problem statement's IDs and the repository's honest verification boundary.

| Req | Delivered capability | Evidence boundary |
| --- | --- | --- |
| **R1** | Honest SLI, exclusions, budgets, and multi-window burn | Corrected variants verified; organizer pack external |
| **R2** | Exact object, field, value, and change attribution or abstention | Development cases and evaluation verified |
| **R3** | Route, replica, merchant, retry, blast-radius, and severity analysis | Variants verified; production load external |
| **R4** | Ordered recovery ladder and deterministic 13-guard authority | Scoped simulator actions verified |
| **R5** | Approved, digest-bound, idempotent, reversible execution | Cross-replica simulator proof complete |
| **R6** | Injected failure chain, failed-recovery escalation, human closure | Scenarios A, H, and M verified |
| **R7** | Real Collector ingestion into three signal backends | **Verified** |
| **R8** | 72-hour counters, four tiers, resets, gaps, latency, low traffic | **Verified** with live Prometheus TSDB |
| **R9** | Bounded evidence queries, exact joins, explicit gaps | **Verified**, including exemplar-to-trace joins |
| **R10** | Mechanism attribution across Git, GitOps, audit, and flags | Four-source contracts verified |
| **R11** | Compensable Git remediation Saga | Local Git and remote HTTP contracts verified |
| **R12** | Separate cause and symptom verification with hold | Isolated target and recovery replay verified |
| **R13** | Platform OTel, own SLO, alerts, audit, dead-man switch | Local alerts verified; external delivery open |
| **R14** | Calibration, post-incident review, correction reuse | **Verified; no model retraining** |
| **R15** | Bounded typed-tool agent with human checkpoints | Live Groq and deterministic fallback verified |
| **R16** | Input, tool, output, policy, budget, poisoning guardrails | **Verified** through Q and R |
| **R17** | Two load-balanced APIs, separate worker, shared durable state | Replica and worker recovery verified |

Full evidence: [requirements matrix](docs/requirements-matrix.md), [final acceptance matrix](docs/verification/requirements-final-acceptance.md), and [phase status](docs/phase-status.md).

## Architecture

```mermaid
flowchart LR
    APP[External apps and fixtures] -->|Authenticated OTLP/HTTP| GW[Ingestion gateway]
    GW --> OTel[OpenTelemetry Collector]
    OTel --> P[Prometheus]
    OTel --> L[Loki]
    OTel --> T[Tempo]

    UI[React console] --> LB[HAProxy]
    LB --> A[FastAPI A]
    LB --> B[FastAPI B]
    A --> CORE[Application and domain core]
    B --> CORE
    W[Independent worker] --> CORE
    CORE --> DB[(PostgreSQL events, projections, outbox)]
    CORE --> P
    CORE --> L
    CORE --> T
    CORE --> AI[Groq / OpenAI / rules]
    CORE --> SAFE[Safety authority]
    SAFE --> ACT[Git adapter / isolated simulator]
```

PROHORI.AI is a **hexagonal modular monolith**. Its framework-free domain owns the ports; FastAPI, PostgreSQL, telemetry, model providers, Git, and notifications remain replaceable adapters. Architecture tests reject forbidden domain imports. The API and worker start independently, while incident events, trajectories, projections, outbox messages, and idempotency records live in shared PostgreSQL.

## Safety is outside the model

PROHORI.AI defaults to **L0** and fails closed.

| Layer | Enforcement |
| --- | --- |
| Input | Logs, spans, commits, and PR text are untrusted; embedded instructions are flagged and ignored |
| Tool | Allowlist, typed schemas, least privilege, dry-run, scope checks, and idempotency keys |
| Output | JSON-schema validation; every evidence ID must exist |
| Policy | Safety authority binds controls, incident, attribution, action digest, and target revision |
| Budget | Durable limits for steps, tools, tokens, time, and actions; duplicate plans stop the loop |
| Human | Confirm, edit, reject, approve, take over, lower autonomy, stop, or close |

**The model proposes. Deterministic code and named operators authorize.**

## Connect a real application

1. Open <http://localhost:5173/#integrations>.
2. Select **Connect Application**.
3. Enter the application, service, environment, and runtime.
4. Copy the one-time `ph_live_...` key and SDK configuration.
5. Send OTLP/HTTP signals to `http://localhost:8000/v1/{metrics,logs,traces}`.

The gateway hashes keys at rest, bounds compressed and decompressed payloads, strips forged `prohori.*` claims, stamps trusted identity, and forwards telemetry to the real observability stack.

Try the independent Node.js DemoShop:

```powershell
cd examples/demoshop
pnpm install
$env:OTEL_EXPORTER_OTLP_ENDPOINT = "http://localhost:8000"
$env:OTEL_SERVICE_NAME = "demoshop-api"
$env:PROHORI_API_KEY = "ph_live_your_key_here"
$env:DEPLOYMENT_ENVIRONMENT = "development"
pnpm start
```

Open <http://localhost:3001>. DemoShop can emit healthy, exception, slow, and downstream-timeout behavior without placing secrets or payment data in telemetry.

## Operator experience

The responsive React console provides 17 live views for Overview, Scenario Lab, Incidents, Service Topology, Reliability, Evidence, Investigation, Agent Runtime, Traces, Safety, Approvals, Remediation, Verification, Platform Health, Audit, Learning, Integrations, and Settings, with dark/light themes and a `Ctrl+K` command palette.

## Standard setup

```powershell
Copy-Item .env.example .env
docker compose up -d postgres
docker compose run --rm backend alembic upgrade head
docker compose run --rm backend python -m prohori.adapters.persistence.seed
docker compose up --build -d
```

| Endpoint | Purpose |
| --- | --- |
| <http://localhost:5173> | Operator console |
| <http://localhost:8000/docs> | OpenAPI |
| <http://localhost:8000/health> | Process liveness |
| <http://localhost:8000/ready> | Database and schema readiness |
| <http://localhost:8000/api/v1/telemetry/status> | Telemetry backend health |

The default stack keeps remediation disabled and autonomy at L0. The simulator is opt-in.

## Development verification

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .

cd ..\frontend
pnpm test
pnpm lint
pnpm typecheck
pnpm build
```

PostgreSQL, live telemetry, and monitoring suites are explicitly opt-in and documented in the verification records.

## Technology

- **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic
- **Data:** PostgreSQL, event sourcing, CQRS projections, transactional outbox
- **Observability:** OpenTelemetry Collector, Prometheus, Loki, Tempo, Blackbox Exporter
- **AI:** Groq `openai/gpt-oss-120b`, OpenAI-compatible provider, deterministic rules
- **Frontend:** React 19, Vite, strict TypeScript, Tailwind, TanStack Query, Recharts, XYFlow
- **Runtime:** Docker Compose, HAProxy, independent APIs and worker
- **Quality:** Pytest, Ruff, Vitest, ESLint, TypeScript, architecture, contract, replay, integration, and chaos tests

## Repository map

```text
backend/src/prohori/  Domain, application, adapters, API, worker
frontend/             17-route operator console
infrastructure/       OTel, Prometheus, Loki, Tempo, HAProxy, Compose
fixtures/             Specification-derived replay and fault inputs
scripts/              Demo, scenarios, and live verification
docs/                 Architecture, operations, and acceptance evidence
examples/demoshop/    Independent instrumented Node.js application
```

## Honest boundaries

Internally verified development behavior is not presented as external acceptance. Still external or intentionally deferred:

- official organizer A-R fixture packs;
- sustained production-scale load;
- live remote GitHub test credentials;
- controller-native Kubernetes and Argo CD;
- external Slack, Discord, or email credentials;
- multi-node PostgreSQL HA;
- large-sample statistical probability calibration.

See the [deferred acceptance register](docs/deferred-acceptance.md).

## Documentation

- [Demo guide](docs/DEMO-GUIDE.md)
- [Scenario acceptance](docs/verification/scenario-acceptance-results.md)
- [R1-R17 acceptance](docs/verification/requirements-final-acceptance.md)
- [Operator guide](docs/operator-guide.md)
- [Safety engine](docs/safety-engine.md)
- [Agent operations](docs/agent-operations.md)
- [Operational learning](docs/operational-knowledge.md)
- [High availability](docs/high-availability.md)

---

**PROHORI.AI does not automate trust. It automates evidence gathering, makes safety explicit, and keeps the operator in command.**
