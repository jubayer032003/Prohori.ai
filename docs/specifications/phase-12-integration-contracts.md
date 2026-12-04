# Phase 12 Shared Integration Contracts

**Authority:** Single source of truth for all Phase 12 parallel workstreams (Identity, OTLP Gateway, Customer Monitoring, DemoShop, and Frontend).

## 1. Ownership & Canonical Identity

```
User (usr_<hex>) -> Workspace (ws_<hex>) -> Project (proj_<hex>) -> Environment (str) -> Canonical Service (p-<proj8>-<env4>-<slug>)
```

- **Canonical Service ID:** `p-{project_id[5:13]}-{env_slug[:4]}-{service_slug}` (max 100 chars). Two distinct projects both reporting `service.name = "payment-api"` receive distinct canonical IDs while preserving `logical_name = "payment-api"`.
- **Legacy / Scenario Lab Scope:** `project_id IS NULL` represents the built-in Kolapata Pay / Scenario Lab demonstration catalog and must never appear inside real customer project queries or dashboards.

## 2. API Key & Auth Semantics

- **User Session:** `HttpOnly` cookie `prohori_session` + CSRF token returned on `/api/v1/auth/{register,login,me}` and validated via `X-CSRF-Token` header on state-changing `/api/v1/auth/*` and `/api/v1/projects/*` calls.
- **Ingestion Key Format:** `ph_live_<32-byte urlsafe secret>`. Only `sha256` hash + 14-char prefix are persisted (`project_api_keys`). Full secret is returned **once** at creation.
- **Ingestion Key Scope:** `telemetry:ingest` ONLY (`Authorization: Bearer <API_KEY>`). Rejected (`401`/`403`) on all dashboard, project, safety, approval, or agent routes.

## 3. Authenticated OTLP Gateway & Trusted Attributes

- **Endpoints (via HAProxy):** `POST /v1/metrics`, `POST /v1/logs`, `POST /v1/traces` (`application/x-protobuf` or `application/json`, optional `Content-Encoding: gzip`).
- **Limits:** Compressed body `<= 1 MiB`, decompressed body `<= 4 MiB`, bounded attributes (`max 64` attrs/item, `max 512` chars/value), stripped/redacted secrets (`authorization`, `cookie`, `password`, `api_key`, `token`, card/payment keys, private raw bodies).
- **Trusted Scope Overwrite:** Gateway unconditionally deletes any caller-supplied `prohori.*` attribute/header and injects:
  - `prohori.workspace.id`
  - `prohori.project.id`
  - `prohori.environment.id`
  - `prohori.canonical_service_id`
  - `prohori.provenance = "customer-otlp"`

## 4. Connection Readiness States

Derived strictly from persisted signal telemetry (not API key existence):
- `waiting_for_telemetry`: zero accepted signals recorded.
- `partially_connected`: 1 or 2 of (`metrics`, `logs`, `traces`) received within active window (`<= 15m`).
- `connected`: all 3 (`metrics`, `logs`, `traces`) received recently (`<= 15m`).
- `stale`: last accepted signal older than `15m`.
- `disabled`: project has zero active (non-revoked) keys.

## 5. REST API Contracts

- `POST /api/v1/auth/register` (`{email, password, display_name, workspace_name?}`) -> `{user, workspace, csrf_token}`
- `POST /api/v1/auth/login` (`{email, password}`) -> `{user, workspace, csrf_token}`
- `POST /api/v1/auth/logout` -> `{ok: true}`
- `GET /api/v1/auth/me` -> `{user, workspaces, csrf_token}`
- `GET /api/v1/projects` -> `{items: ProjectSummary[]}`
- `POST /api/v1/projects` (`{name, workspace_id?, default_environment?, technology?}`) -> `{project, api_key?}`
- `GET /api/v1/projects/{id}` -> `{project, limits}`
- `GET /api/v1/projects/{id}/keys` -> `{items: MaskedApiKey[]}`
- `POST /api/v1/projects/{id}/keys` (`{name, environment?}`) -> `{key: MaskedApiKey, secret: "ph_live_..."}`
- `POST /api/v1/projects/{id}/keys/{key_id}/revoke` -> `{key: MaskedApiKey}`
- `POST /api/v1/projects/{id}/keys/{key_id}/rotate` -> `{revoked_key, key, secret}`
- `GET /api/v1/projects/{id}/integration-status` -> `{readiness, signals: {metrics, logs, traces}, active_keys, otlp_endpoint, last_received_at}`
- `GET /api/v1/projects/{id}/services` -> `{items: DiscoveredService[]}`
- `GET /api/v1/projects/{id}/reliability` (`?minutes=60&service_id=`) -> `{window, latency, slo_target, services, evaluations, series, incomplete_long_window_note}`
- `GET /api/v1/projects/{id}/errors` (`?service_id=&limit=50`) -> `{items: ProjectErrorGroup[]}`
- `GET /api/v1/projects/{id}/telemetry` (`?signal=metrics|logs|traces&service_id=&limit=50`) -> `{signal, items, gaps}`
- `GET /api/v1/projects/{id}/incidents` -> `{items: ProjectIncident[]}`
- `POST /api/v1/projects/{id}/incidents/{incident_id}/investigate` (`{reasoning_mode?: "auto"|"groq"|"deterministic"}`) -> `{investigation, session, diagnosis, recommendations, recovery}`
- `POST /api/v1/projects/{id}/incidents/{incident_id}/verify-recovery` -> `{recovery_status, symptoms_recovered, cause_removal_verified, reason, post_fix_sli}`
