# Operational runbooks

## ProhoriPageBurn

Inspect the workload's short and long windows and signal coverage. Open the affected
incident and preserve the recorded exclusion and budget data. The alert clears when
the fresh evaluation no longer crosses a page threshold or its result becomes stale.
Check the monitoring freshness separately if the alert clears through staleness.

## ProhoriWorkerStalledOrActionQueueOld

Check the platform health endpoint for heartbeat age, evaluation backlog and the oldest
action. Inspect worker and PostgreSQL logs. After restoring the worker, verify the
heartbeat, alert state and original queued command identity before retrying a request.

## ProhoriControllerRevertedAction

Inspect the Saga's applied revision, desired revision and controller evidence. Keep
the audit history and use the existing safety authority for any new platform action.
For the isolated simulator only, the segregated controller demonstration command
can replay and clear a recorded local reversion using the Saga ID and exact applied revision.
