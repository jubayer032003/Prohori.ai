# Incident detection

Deterministic evaluation can yield a confirmed burn, localized latency, merchant, pod or canary
finding, or a no-data finding. Confirmed tiers 1 and 2 qualify for SEV-1. Localized findings are
SEV-2 and the no-data finding is SEV-3. Coverage and minimum-traffic checks gate availability
paging. Dependency traversal lists potential caller impact. Only observations confirm affected
services, routes, merchant identities and pods.

Dry runs are the default. Recording an evaluation writes its evidence references and, when
applicable, a DETECTED incident, its projection, the append-only event and pending outbox record
in one database transaction. Repeated evaluation with identical evidence and policy returns the
same evaluation. Ongoing incident scope includes service, route, replay and condition. No
detection path performs a lifecycle transition or automatically closes or attributes an incident.

Phase 4 can load `GET /api/v1/incidents/{id}` to obtain the triggering evaluation and follow
`GET /api/v1/evidence/{id}` for the original record. The application exposes the existing typed
Observe-stage handler through the composition root. Downstream dispatch remains outside this slice.
