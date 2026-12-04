# Controlled failure experiments

Run only against the local development Compose projects. Save client response counts,
timestamps and component status before stopping a replica, worker or collector. Restore
each component before starting the next experiment. Keep the application databases and
volumes. Use explicit development-only provider and controller faults.

See [measured Phase 8 results](verification/phase-8-validation.md) for the tested routes,
failure windows, recovery observations and remaining cases.

The Phase 8.1 replica experiment used the separate `prohori-phase81` project. It
accepted one authorized Saga through two identified replicas, stopped replica A,
continued from B, and restarted the worker during the recovery hold. Application
rollback restored a previous compatible image after a failed readiness check. Capture
the exact image, schema, response counts, replica identity and persisted incident
before and after a release experiment. See [Phase 8.1 evidence](verification/phase-8.1-validation.md).
