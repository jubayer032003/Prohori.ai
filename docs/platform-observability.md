# Platform observability

The platform endpoint at /api/v1/platform/health reports PostgreSQL readiness, HAProxy
probes, per-replica health, the worker heartbeat and queue observations, telemetry state,
and development simulator configuration. It shows Prometheus alert state where the HA
overlay enables it. Provider configuration and the timestamp of the last persisted provider observation are visible without requesting inference. The frontend polls through its normal API origin.

API counters and latency histograms use bounded route templates. Both API replicas are
scraped individually by Prometheus. The API and worker emit operational spans and linked
logs through the existing Collector using a bounded buffer and batch size. Export failure
drops the affected telemetry instead of blocking incident work. Worker poll spans cover
ingestion, evaluation, investigation, agent, safety expiry, remediation and notifications
where those functions are enabled. Actual pipeline work, safety decisions, agent tool
attempts and reasoning calls emit correlated spans. Internal database call drilldowns
remain open. See [distributed tracing](distributed-tracing.md) for context links, sampling,
exact trace lookup and the allowed fields.

The worker writes a database heartbeat every five seconds in HA mode. The independently
scraped timestamp lets Prometheus detect stale or missing heartbeat. Platform availability
comes from an independent HTTP probe through the same HAProxy path as clients. A complete
local host or Prometheus outage requires an external watcher.
