# Controlled failure experiments

Run only against the local development Compose projects. Save client response counts,
timestamps and component status before stopping a replica, worker or collector. Restore
each component before starting the next experiment. Keep the application databases and
volumes. Use explicit development-only provider and controller faults.

See [measured Phase 8 results](verification/phase-8-validation.md) for the tested routes,
failure windows, recovery observations and remaining cases.
