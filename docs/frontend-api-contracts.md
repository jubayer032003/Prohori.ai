# Frontend–Backend API Contracts

All API calls flow through `frontend/src/api/client.ts` against `/api/v1` (via Vite dev proxy in development or Nginx -> HAProxy in Docker). Mutating commands attach `"Idempotency-Key": crypto.randomUUID()` and `"X-Operator-Token"` headers.

## 1. Error Classification (`ApiError`)

- **HTTP `409 Conflict` (`isConflict`)**: Control version mismatch, stale target revision, expired approval, or premature incident closure. Surfaced verbatim without automatic mutation retry.
- **HTTP `503 Service Unavailable` (`isUnavailable`)**: HA replica transition, database unavailability, or telemetry backend outage. Surfaces retry controls without overwriting cached read views as healthy.
- **HTTP `401 / 403` (`isUnauthorized`)**: Missing or invalid operator token.
- **Network error (`isNetwork`, `status: 0`)**: Connectivity loss with retry option.

## 2. Endpoints Consumed by Phase 9 Console

| Domain | Method & Path | Consumer Pages |
|---|---|---|
| Health & Replicas | `GET /ready`, `GET /api/v1/platform/health`, `GET /api/v1/system/status` | `AppShell`, `Overview`, `Platform`, `Settings` |
| Service Topology *(new read-only)* | `GET /api/v1/services/topology`, `GET /api/v1/services` | `ServiceTopology`, `Overview`, `CommandPalette` |
| Audit Event Store *(new read-only)* | `GET /api/v1/platform/audit-events?limit=&aggregate_id=&event_type=` | `AuditHistory`, `IncidentWorkspace`, `Overview` |
| Alert Groups | `GET /api/v1/platform/alert-groups` | `Incidents`, `Platform` |
| Distributed Traces | `GET /api/v1/platform/traces/{identity}` | `DistributedTraces`, `ScenarioRunDetail`, `Agent`, `Remediation` |
| Scenario Lab | `GET /api/v1/scenario-lab/{catalog,readiness,runs,runs/{id}}`, `POST /api/v1/scenario-lab/runs` | `ScenarioLab`, `ScenarioRunDetail`, `Overview` |
| Reliability & SLO | `GET/PUT /api/v1/slo/policies/{service}`, `GET /api/v1/slo/{evaluations,monitoring,counters/{service}}`, `POST /api/v1/slo/evaluate`, `GET /api/v1/replay` | `Reliability`, `Overview`, `ServiceTopology` |
| Evidence & Telemetry | `GET /api/v1/evidence`, `GET /api/v1/evidence/{id}`, `GET /api/v1/telemetry/{metrics,logs,traces,status}` | `EvidenceExplorer`, `IncidentWorkspace` |
| Incidents & Attribution | `GET /api/v1/incidents`, `GET /api/v1/incidents/{id}`, `GET /api/v1/incidents/{id}/investigations`, `POST /api/v1/incidents/{id}/investigate`, `POST /api/v1/incidents/{id}/attribution/{action}` | `Incidents`, `IncidentWorkspace`, `Investigation` |
| Bounded Agent & Controls | `GET /api/v1/agent/{status,sessions,tools,autonomy,providers}`, `GET /api/v1/agent/sessions/{id}/trajectory`, `PUT /api/v1/agent/autonomy`, `POST /api/v1/agent/kill-switch/{activate,deactivate}`, `POST /api/v1/agent/checkpoints/{id}/respond` | `AppShell`, `Agent`, `ApprovalInbox`, `Settings` |
| Safety & Authorization | `GET /api/v1/safety/{policies,evaluations,evaluations/{id}}`, `POST /api/v1/incidents/{id}/remediation-proposals`, `POST /api/v1/remediation-proposals/{id}/{evaluate,approval}` | `Safety`, `ApprovalInbox`, `IncidentWorkspace` |
| Remediation & Verification | `GET /api/v1/remediation/{status,sagas,sagas/{id}}`, `POST /api/v1/remediation/authorizations/{id}/execute`, `POST /api/v1/remediation/sagas/{id}/review` | `Remediation`, `RecoveryVerification`, `ApprovalInbox` |
| Learning (`R14`) | `GET /api/v1/learning/{summary,corrections,knowledge,knowledge/{id},retrievals,evaluations,evaluations/{id},metrics,incidents/{id}/post-incident-review}`, `POST /api/v1/learning/{knowledge/{id}/invalidate,evaluations}` | `Learning`, `IncidentWorkspace`, `Overview`, `ScenarioRunDetail` |
