# Phase 1 Status

Phase 1.1 runtime stabilization is complete. The Compose stack was verified on Docker Desktop 4.101.0 with Docker Engine 29.10.1 on 2026-12-04.

## Completed

- Hexagonal modular-monolith package boundaries and composition root.
- Framework-free domain entities/value objects covering the required vocabulary.
- Ten mandatory ports and typed eight-stage pipeline result contracts.
- Exact Section 9 lifecycle transitions, including verification/closure and reopen guards.
- Conservative autonomy, safety, SLO, low-traffic, recovery-ladder and agent-budget configuration foundations.
- PostgreSQL models and initial Alembic migration for catalog, observations, evidence, changes, incidents, projections, event stream, attribution, plans, actions, approvals, trajectories, corrections, outbox and idempotency.
- Repeatable PostgreSQL upsert seed for the eight documented services and documented relationships.
- Health/readiness/status/services/SLO API surface and a separate graceful worker entry point.
- Dark-first React overview shell consuming typed live endpoints with explicit unavailable/empty states.
- Architecture, lifecycle, domain, seed, pipeline and API contract tests.
- ADR 001, proposed ADR backlog and Mermaid context/container diagrams.
- Live Compose runtime verification for PostgreSQL, API, worker and frontend.
- Live Alembic migration, repeatable seed, database constraints and atomic state/event/outbox verification.

## Partial requirements

R1-R6, R8-R9, R11-R12 and R14-R17 have only the Phase 1 contracts, policy or persistence portions described in the requirements matrix. No telemetry evaluation, attribution, remediation, bounded-agent loop, recovery verification, calibration or HA deployment is claimed.

## Remaining requirements

All runtime behavior for R1-R17 and scenarios A-R beyond the Phase 1 foundation remains for later phases. See `docs/requirements-matrix.md` for ownership and sequence.

## Known blockers

- The official fixture directories referenced by the specification were not present in the empty repository.
- No critical Phase 1 runtime blocker remains. Phase 2 must not infer that missing telemetry fixtures or later-phase adapters are implemented.

## Verification record

- Docker: daemon, Compose and `hello-world` container execution passed.
- PostgreSQL: `postgres:17-alpine` started healthy; migration `20261204_0001` is at Alembic head.
- Seed: executed twice; the database retained exactly 8 rows and 8 distinct service IDs, plus 5 documented dependencies.
- Database: idempotency-key uniqueness, aggregate-version uniqueness, rollback atomicity and committed incident/event/outbox atomicity passed against `prohori_test`. The three integration tests passed twice consecutively.
- Backend: all 31 architecture, contract, integration and unit tests passed.
- Backend: Ruff lint and format checks passed across 54 Python files.
- API: `/health` returned `alive`; `/ready` returned database `ready`; system status and services both reported 8 persisted services; SLO target was 0.999 with four burn tiers.
- Worker: started separately and truthfully reported that Phase 1 does not dispatch pipeline work.
- Frontend: Nginx returned 200 and its `/api` reverse proxy returned database `ready` plus all 8 services.
- Frontend: ESLint, strict TypeScript checking and the Vite production build passed.

## Technical debt

- The initial migration intentionally mirrors SQLAlchemy metadata; replace it with explicit Alembic operations before schema divergence makes that harder.
- Add a transactional application Unit of Work when the first incident command writes aggregate events and outbox records.
- Add repository interfaces only when their first application use case exists; do not create speculative CRUD layers.
- Add generated TypeScript API types after the endpoint surface expands.
- Remove the current Starlette TestClient/httpx and Python 3.14 pytest-asyncio deprecation warnings during the next dependency maintenance pass; they do not affect the Python 3.12 container runtime.

## Phase 2 integration instructions

1. Implement fixture and live `MetricsQuery`, `LogQuery`, and `TraceQuery` adapters without changing domain signatures in `backend/src/prohori/domain/ports/contracts.py`.
2. Add Collector configuration under `infrastructure/otel/` using OTLP and Prometheus receivers plus memory limiter, resource, semantic-convention transform, tail sampling and batch processors.
3. Normalize vendor/old semantic attributes only inside telemetry adapters. Store raw payloads in `evidence.payload` and stable locators in `evidence.locator`.
4. Register adapters by `PROHORI_ADAPTER_MODE` in `backend/src/prohori/bootstrap.py`.
5. Return `EvidenceGap` for scrape gaps, sampled traces and unavailable backends. Never substitute empty evidence.
6. Emit one correlation ID across Collector ingestion, observation/event persistence and pipeline stage metadata.
