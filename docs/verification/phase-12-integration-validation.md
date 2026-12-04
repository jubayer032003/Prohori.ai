# Phase 12 Real Application Integration Validation

Verified on 2026-12-05 (UTC+6) as a code and protocol checkpoint.

## Executive verdict

- `REAL_APPLICATION_INTEGRATION_PARTIAL`
- `MULTI_TENANT_ISOLATION_FAILED_OR_UNVERIFIED`
- `DEMO_PARTIAL`

## Implemented

- User registration/login/logout/current-session flows use Argon2 password hashes, an HttpOnly
  session cookie, CSRF tokens, expiry, and database-backed authentication throttling.
- Workspaces, memberships, projects, environments, scoped service identities, one-time ingestion
  secrets, digest-only key storage, listing, revocation, and rotation are represented by additive
  Alembic revision `20261205_0013`.
- `/v1/metrics`, `/v1/logs`, and `/v1/traces` accept standard OTLP JSON or protobuf with bearer
  authentication, bounded gzip expansion and payload sizes, data sanitization, authoritative scope
  replacement, canonical persistence, protocol-compatible responses, and sanitized forwarding to
  the private Collector endpoint.
- Customer APIs expose integration readiness, discovered services, telemetry, errors, live-window
  reliability, incidents, queued investigation, and telemetry-only recovery assessment.
- The worker evaluates discovered customer services and creates deduplicated, separately labeled
  immediate operational error-rate/latency incidents. It does not claim a complete monthly SLO.
- The React customer application route implements auth, project/key setup, project switching,
  connection state, signal/service/reliability/error/incident views, and investigation initiation.
- Independent `examples/demoshop` uses standard Node OpenTelemetry exporters for protobuf metrics,
  logs, and traces with development-only protected failure controls.

## Executed quality gates

- Backend Ruff format: passed across 153 files.
- Backend Ruff lint: passed.
- Backend architecture + unit + contract: **170 passed, 0 failed**. Deprecation warnings: 263.
- Frontend: strict TypeScript passed, ESLint passed, **17 passed, 0 failed**, production build passed
  (2,945 modules).
- DemoShop: syntax passed, **4 passed, 0 failed, 0 skipped**; the mock gateway observed non-empty
  authenticated protobuf requests on all three OTLP paths.
- Alembic: a single head, `20261205_0013`; migration source compiled. It was not applied to a live DB.
- FastAPI/OpenAPI construction: passed with 91 paths.
- PowerShell customer launcher syntax and repository whitespace checks: passed.

Total executed tests: **191 passed, 0 failed**. Database integration suites and live opt-in suites
were not run because Docker/PostgreSQL and the telemetry stack were unavailable.

## Unverified acceptance gates

- Docker/HA runtime, coordinated migration job, two API replicas, shared key revocation, and worker.
- Live Collector export and Prometheus/Loki/Tempo retrieval/counts.
- Two independent users/projects using the same `payment-api` name across metrics, logs, traces,
  incidents, investigations, learning, usage, and credentials.
- Browser rendering, console audit, screenshots, and the complete frontend workflow.
- Actual customer incident creation/recovery using live traffic.
- Actual bounded Groq customer-incident investigation. The route checks project membership and
  incident ownership, but the existing investigation runtime still expects the legacy reliability
  evaluation contract; therefore project-scoped customer evidence execution is blocked/unverified.
- Python example was created previously but was not executed in this checkpoint. Browser SDK,
  website monitoring, and new GitHub onboarding were not implemented.

## Runtime addresses when the local stack is available

- Frontend: `http://localhost:5173/#applications`
- API and OTLP gateway: `http://localhost:8000`
- DemoShop: `http://localhost:3001`
- Launcher: `powershell -ExecutionPolicy Bypass -File scripts/start-customer-demo.ps1`

No full ingestion secret is recorded in this report.
