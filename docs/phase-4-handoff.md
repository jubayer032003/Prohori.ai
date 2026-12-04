# Phase 4 integration handoff

The verified Phase 3 core supports downstream development. The [deferred acceptance
register](deferred-acceptance.md) tracks the remaining Phase 3 acceptance gates.

| Input | Contract |
|---|---|
| Detected incident and impact | `GET /api/v1/incidents/{id}` returns the incident projection and persisted evaluation. Use the evaluation ID and preserve its window, timestamps, severity, confirmed and potential impact, and gaps. |
| Observe stage | `Container.observe_reliability` implements the existing stage boundary using `StageContext`, `StageResult` and `EvidenceReference`. |
| Durable evidence | Evaluation evidence IDs resolve via `GET /api/v1/evidence/{identity}`. Retain original identity, locator, provenance and the replay-scoped emitted trace IDs where present. |
| Actual signals | Use the existing MetricsQuery, LogQuery and TraceQuery ports and their configured live adapters. Scope to exact entities and the incident window, and preserve unavailable signals as gaps. |
| Service graph | Use exact catalog and dependency identifiers from `ServiceRow` and `ServiceDependencyRow`. The reliability store loads the directed graph and the persisted impact distinguishes measured from potential effects. |
| Start investigation | `Container.incident_command.handle(id, "begin_attribution", actor)` is an internal command. It uses the lifecycle guard for DETECTED → ATTRIBUTING, preserves pending attribution, and atomically records the projection, event and outbox entry. Concurrent repeats return the current state without a duplicate transition. |

The live read probe used incident `incident-cb78d526065a409788cb4049a35d559b` and evaluation
`slo-152e2efd90346c217f77b92b94dca872`. The lifecycle write was verified against the isolated
PostgreSQL test database. The existing live incident was left in DETECTED.
