# PROHORI.AI — PHASE 8
## Platform Reliability, High Availability, Self-Observability, Distributed Coordination & Operational Resilience

---

## 1. Engineering Mission

Act as an elite principal software architect, Site Reliability Engineer, distributed systems engineer, platform engineer, observability specialist, PostgreSQL specialist, DevOps engineer and senior quality assurance engineer.

Continue the existing PROHORI.AI project.

Product:

    PROHORI.AI

Tagline:

    Observe. Reason. Protect.

The platform has successfully demonstrated its core closed-loop incident management workflow through the deployed application.

Your mission is to make PROHORI.AI itself operationally reliable, highly available at the API layer, observable, resilient to component failures and capable of sustained multi-service monitoring.

Implement the mandatory platform self-observability and high-availability requirements.

Close the specific reliability and infrastructure acceptance gaps deferred from previous phases.

Do not rebuild the existing monitoring, attribution, AI agent, safety or remediation engines.

Do not introduce unnecessary enterprise-scale complexity.

Deliver actual implementation, actual failover experiments, actual monitoring measurements and verifiable operational results.

---

## 2. Repository and Verified Baseline

Workspace:

    F:\Prohori.ai

Official specification:

    F:\CHA-BAGAN_OPS_AI_Cleaned.pdf

GitHub:

    https://github.com/jubayer032003/Prohori.ai.git

Branch:

    main

Starting commit:

    28a5da1e7ed4b1b2e04e5e75e332da518fb4d080

Preservation commit:

    95918d68e757d267618d241a7ef8250201dc1b29

Latest milestone:

    phase-7-remediation-checkpoint

Previous milestones:

    phase-6-safety-checkpoint

    phase-5-groq-verified

Current Alembic revision:

    20261204_0009

Frontend:

    http://localhost:5173

Backend:

    http://localhost:8000

Previous verification:

- 146 tests passed, including all six previously excluded live checks.
- A final full rerun reported one Tempo search timing failure.
- The exact affected trace was directly retrievable and subsequently appeared in search.
- All three targeted telemetry and reliability tests passed on rerun.
- Ruff, ESLint and strict TypeScript passed.
- Frontend and container builds passed.
- Docker Compose validation passed.
- Edge browser verified the deployed remediation Saga and resolved incident.
- All eight existing services running.
- Persistent volumes preserved.
- Existing incidents preserved.
- Simulator disabled in the default stack.
- Separate demonstration returned to autonomy L0.
- Working tree clean.
- Local and remote checkpoints synchronized.

Verify actual current state before modifying the repository.

Do not discard legitimate local changes.

---

## 3. Preserve the Verified Closed-Loop Workflow

The existing deployed demonstration successfully processed:

    incident-e2c3916212494a188c62791f5b5c1435

Saga:

    saga-82fb91038f5f46ddb4468d59290dedda

The development incident observed:

    120 failures / 120 eligible requests

The authorized simulated remediation restored:

    maxConnections: 20 → 200

    http1MaxPendingRequests: 10 → 100

PostgreSQL confirmed:

- Matching desired and applied revisions.
- Preservation of unrelated configuration.
- Stable Saga identity after duplicate submission.
- Stable applied revision after restart.

Recovery verification recorded:

    300-second hold

    125 eligible requests

    Zero failures

    100% availability

Cause removal and symptom resolution passed independently.

Early closure returned HTTP 409.

Subsequent authorized operator closure moved the incident to RESOLVED.

Six Saga events and six corresponding outbox entries were persisted.

Preserve this complete workflow.

Do not implement high availability in a way that weakens execution authorization, duplicate protection, incident lifecycle integrity or recovery verification.

---

## 4. Mandatory Context Recovery

Read:

    AGENTS.md

    README.md

    docs/requirements-matrix.md

    docs/phase-status.md

    docs/deferred-acceptance.md

    docs/monitoring.md

    docs/agent-architecture.md

    docs/agent-operations.md

    docs/agent-security.md

    docs/reasoning-providers.md

    docs/safety-engine.md

    docs/safety-policies.md

    docs/operational-authorization.md

    docs/remediation-engine.md

    docs/remediation-saga.md

    docs/recovery-verification.md

    docs/specifications/phase-07.md

    docs/specifications/phase-07.1.md

    docs/verification/phase-7-validation.md

    docs/verification/phase-7.1-validation.md

Inspect relevant ADRs, C4 diagrams, Docker Compose configuration, Nginx configuration, OpenTelemetry Collector configuration, Prometheus configuration, application settings, worker infrastructure and tests.

Read the official specification thoroughly.

Extract the exact requirements for:

- R13: Platform self-observability.
- R17: High availability.
- Section 14B: Mandatory platform alerts and dead-man's switch.
- Required platform SLO.
- Two API replicas.
- Active load-balancer health checks.
- Separate worker.
- Shared PostgreSQL persistence.
- Event sourcing.
- Transactional outbox.
- Idempotency.
- Required chaos experiments.
- Applicable R1, R8 and R9 deferred acceptance.
- Scenario O alert-storm behavior.
- Relevant resilience and architectural patterns.

Part II supersedes contradictory content in Part I.

The official specification takes precedence.

Do not invent mandatory thresholds or outage durations if the specification provides them.

Create a concise requirement-to-implementation matrix and then execute the work.

---

## 5. Phase Scope

Primary requirements:

- R13.
- R17.

Supporting requirements:

- R1 continuous multi-service observation.
- R8 historical evaluation.
- R9 evidence retrieval reliability.
- R3 operational impact and alert grouping.
- R15 durable agent execution.
- R16 independent safety enforcement.

Implement:

1. Two stateless API replicas.
2. HAProxy active health checking.
3. Shared durable persistence.
4. Multi-replica idempotency.
5. Independent durable worker.
6. Reliable worker leases and recovery.
7. Transactional-outbox reliability.
8. Platform self-observability.
9. Official self-monitoring alerts.
10. Dead-man's switch.
11. Platform SLO monitoring.
12. Controlled failure experiments.
13. Sustained multi-service monitoring.
14. External-store historical backfill acceptance where applicable.
15. Tempo retrieval consistency improvements.
16. Evidence-based alert grouping.
17. Operational health APIs.
18. Infrastructure health frontend.
19. Verified recovery and failover documentation.

Do not implement the full learning engine or comprehensive final scenario acceptance during this phase.

---

## 6. Architecture Preservation

Maintain the Hexagonal Modular Monolith.

Required dependency direction:

    Driving Adapters → Application → Domain

    Driven Adapters → Domain Ports

Preserve:

- Framework-free domain.
- Existing ten domain ports.
- Eight-stage incident pipeline.
- Existing command handlers.
- Lifecycle state machine.
- Event sourcing.
- CQRS.
- Transactional outbox.
- Existing PostgreSQL repositories.
- Existing worker.
- Deterministic reliability engine.
- Causal attribution engine.
- Groq reasoning adapter.
- Independent safety engine.
- Authorized remediation boundary.
- Recovery-verification engine.

Do not split the application into unnecessary microservices.

Do not introduce Kafka, Redis, RabbitMQ, Celery or another queueing system solely to implement local high availability.

Use the existing PostgreSQL infrastructure where suitable.

---

## 7. Target Deployment Architecture

Implement:

    Frontend / Nginx

        → HAProxy

            → API Replica A

            → API Replica B

        → Shared PostgreSQL

        → Independent Background Worker

        → OpenTelemetry Collector

        → Prometheus

        → Loki

        → Tempo

Use a free, locally deployable load balancer.

Preferred:

    HAProxy

Verify actual image availability and supported configuration.

Pin appropriate versions according to existing dependency practices.

Maintain backward-compatible frontend and backend access where practical.

Keep the public backend entry point stable, preferably:

    http://localhost:8000

The public API address should route through the load balancer rather than directly to one replica.

Do not expose unnecessary internal ports.

Document the final service topology.

---

## 8. Two Stateless FastAPI Replicas

Implement two independently running API instances using the same application code and shared database.

Both instances must be capable of serving equivalent API requests.

Do not rely on instance-local state for:

- Incident identity.
- Session state.
- Agent budgets.
- Safety decisions.
- Operator approval.
- Kill-switch state.
- Remediation authorization.
- Active Saga state.
- Background job ownership.
- Durable idempotency.

Inspect existing global variables and in-memory caches.

Retain local caches only where they do not compromise correctness.

Ensure both replicas receive appropriate configuration and secrets through existing mechanisms.

Do not expose API keys through environment inspection endpoints.

### Replica Identity

Expose a safe instance identifier for diagnostic verification.

For example:

    api-a

    api-b

Use an appropriate response header or health metadata.

Do not expose sensitive container information.

The identifier should help demonstrate actual load distribution and failover.

---

## 9. HAProxy Active Health Checks

Implement HAProxy configuration supporting:

- Two API backends.
- Active health checking.
- Appropriate connect timeout.
- Appropriate request timeout.
- Bounded queueing.
- Backend failure detection.
- Automatic removal of unhealthy replicas.
- Automatic reintegration of recovered replicas.
- Graceful error responses.

Use readiness-aware health checks.

Distinguish:

    Liveness

from:

    Readiness

A process may be alive but unable to serve operational requests safely.

### Liveness

Confirm that the application process is functioning.

### Readiness

Confirm required dependencies for the relevant service capabilities.

PostgreSQL unavailability should be reflected accurately.

Do not require every optional dependency to be healthy before serving all otherwise valid API requests.

For example, Groq unavailability should not necessarily make deterministic incident queries unavailable.

The readiness contract must remain explicit and documented.

### Acceptance

Demonstrate:

1. Both API replicas receive traffic.
2. Replica A becomes unavailable.
3. HAProxy removes it from routing.
4. Replica B continues serving requests.
5. Shared incident state remains accessible.
6. Replica A recovers.
7. HAProxy restores it to the healthy backend pool.

Record actual response results.

Do not claim zero downtime unless measured evidence establishes it.

---

## 10. Shared State and Distributed Idempotency

Audit all existing write endpoints.

Verify correctness when requests are sent to different API replicas.

Cover:

- Incident commands.
- Evaluation requests.
- Investigation initiation.
- Agent-session initiation.
- Human review.
- Safety proposals.
- Authorization.
- Remediation submission.
- Saga control.
- Incident closure.
- Notification intent.

Use durable identities and database constraints.

Do not rely solely on per-process locks.

### Acceptance

Send concurrent equivalent commands through different API replicas.

Verify:

- One intended incident transition.
- One intended investigation.
- One active agent session where applicable.
- One valid approval decision.
- One authorized remediation command.
- One remediation Saga.
- One relevant configuration mutation.
- No unintended duplicate notification.

Use actual database evidence.

Verify conflict behavior when two requests contain incompatible values.

Do not treat all conflicting requests as valid duplicates.

---

## 11. Database Migrations and Startup Coordination

Ensure database schema migration is not performed independently by every API replica during ordinary startup.

Use a supported coordinated migration mechanism.

Preserve existing Alembic history.

Do not modify applied migrations.

Verify:

- Clean startup.
- Existing database upgrade.
- Concurrent service startup.
- API readiness while migrations are pending.
- Worker readiness.
- Migration failure behavior.

A failed migration must not result in false readiness.

Do not delete or recreate the existing database.

Do not remove persistent volumes.

Single-node PostgreSQL is acceptable for the required local API high-availability architecture unless the official specification requires database replication.

Do not falsely describe a single PostgreSQL instance as highly available.

---

## 12. Independent Durable Worker

Preserve the worker as a separate execution component.

API replicas must not independently start duplicate background schedulers.

Verify that the worker owns appropriate asynchronous operations:

- Observation acquisition.
- Reliability scheduling.
- Investigation initiation.
- Agent execution.
- Safety notifications.
- Remediation Saga execution.
- Recovery verification.
- Approval expiration.
- Transactional-outbox delivery.

Audit:

- Job acquisition.
- Lease ownership.
- Lease expiration.
- Retry limits.
- Durable checkpoints.
- Cancellation.
- Graceful shutdown.
- Recovery.

Avoid unbounded background task creation.

The API must remain available while the worker is temporarily unavailable, where supported.

Expose accurate degraded operational status.

---

## 13. Worker Lease and Recovery Hardening

Verify actual worker interruption behavior for:

- Scheduled reliability evaluation.
- Agent execution.
- Notification dispatch.
- Remediation Saga.
- Recovery verification.

Use stable work identities.

Ensure uncertain external calls are conservatively accounted for.

Preserve existing Groq budget accounting.

Do not allow worker restart to reset consumed agent budgets.

Do not allow restart to invalidate required human approvals silently.

Do not allow restart to duplicate infrastructure mutation.

### Lease Semantics

Document:

- Acquisition method.
- Lease duration.
- Renewal behavior.
- Expiration behavior.
- Ownership verification.
- Recovery behavior.
- Idempotency guarantees.

If multiple workers are introduced for testing, demonstrate safe competition.

The mandatory production-like deployment may retain one worker if that satisfies the official specification.

Do not add unnecessary worker replicas.

---

## 14. Transactional Outbox Reliability

Audit the existing transactional outbox.

Verify:

- Domain state and outbox intent committed atomically.
- Durable pending messages.
- Bounded retry.
- Message identity.
- Dispatch status.
- Failure tracking.
- Recovery after worker restart.
- Duplicate delivery protection where supported.
- Failed-delivery visibility.

Support meaningful operational metrics:

- Pending messages.
- Oldest pending age.
- Successful deliveries.
- Failed deliveries.
- Retry count.
- Exhausted messages.

Use an explicit terminal or operator-review state for repeatedly failing delivery.

Do not claim exactly-once external delivery where only at-least-once delivery with idempotent consumers is supported.

### Acceptance

Interrupt dispatch after durable intent exists.

Restart the worker.

Verify the message is delivered or explicitly retained for retry without losing the original intent.

Preserve related event history.

---

## 15. Platform Self-Observability

Implement the mandatory R13 self-observability requirements.

PROHORI.AI must emit its own operational telemetry through the existing OpenTelemetry infrastructure.

Instrument:

- API requests.
- API errors.
- API latency.
- Worker activity.
- Background job duration.
- Job failures.
- Observation ingestion.
- Reliability evaluation.
- Agent execution.
- Provider calls.
- Safety evaluations.
- Guard failures.
- Remediation Saga operations.
- Recovery verification.
- Database interaction.
- Outbox dispatch.
- Telemetry backend queries.

Use existing OpenTelemetry conventions.

Avoid unnecessary high-cardinality metric labels.

Detailed incident, investigation, session and Saga identifiers belong in structured logs and traces.

Do not include credentials in telemetry.

---

## 16. Mandatory Platform Alerts

Read Section 14B of the official specification.

Implement all three required platform alerts exactly as specified.

For each alert define:

- Alert name.
- Metric source.
- Expression.
- Threshold.
- Evaluation window.
- Hold duration where required.
- Severity.
- Notification behavior.
- Operator runbook.
- Recovery condition.

Do not invent replacements for the official alert definitions.

Use Prometheus-compatible rule files.

Validate them with promtool.

Ensure alert conditions are based on real self-observability signals rather than hardcoded dashboard indicators.

### Acceptance

For each required alert:

1. Establish a healthy baseline.
2. Introduce a controlled failure.
3. Verify actual alert expression becomes true.
4. Verify the required firing behavior.
5. Record the alert.
6. Restore the component.
7. Verify alert recovery.

Where deterministic rule tests are appropriate, use them alongside real runtime evidence.

Clearly distinguish rule-unit-test success from actual runtime alert firing.

If the specification requires actual notification delivery, integrate the existing Notification port or an appropriate supported alert receiver.

Do not claim external notification delivery without verification.

---

## 17. Dead-Man's Switch

Implement the official dead-man's switch requirement.

The platform must detect prolonged absence of expected monitoring signals or worker heartbeat.

Use a meaningful heartbeat mechanism.

Potential signals include:

- Worker heartbeat.
- Monitoring-cycle completion.
- Collector telemetry freshness.
- Evaluation freshness.
- Outbox-dispatch activity where relevant.

Use the exact official conditions.

### Independence

A failed component cannot be the sole authority responsible for detecting its own absence.

Where practical, use an external Prometheus observation or equivalent independent checker.

Document the limitations when the entire local deployment is unavailable.

Do not claim the local system can notify an operator during complete host power loss without an external monitoring mechanism.

### Acceptance

Interrupt the monitored heartbeat.

Verify:

- Heartbeat absence is detected.
- Appropriate platform alert fires.
- The frontend does not falsely display healthy status.
- Existing incidents remain preserved.
- Heartbeat resumes after recovery.
- Alert state clears according to policy.

---

## 18. Platform SLO

Implement the required SLO for PROHORI.AI itself.

Read the exact official objective, indicator and window definitions.

Measure actual platform behavior.

Potential indicators include:

- API availability.
- API latency.
- Successful monitoring-cycle completion.
- Evaluation freshness.
- Operational request success.
- Job-processing reliability.

Use the official requirements rather than selecting arbitrary indicators.

Reuse the deterministic SLO evaluation engine where appropriate.

Keep platform SLOs separate from monitored workload SLOs.

Do not count synthetic workload requests as PROHORI.AI API availability measurements.

Display actual:

- Objective.
- Measured SLI.
- Eligible observations.
- Coverage.
- Error budget.
- Burn rate where applicable.
- Current alert state.

Insufficient history must remain explicit.

Do not claim a complete monthly SLO from a short local experiment.

---

## 19. Component Health Model

Implement a coherent platform health model.

Track relevant components:

- HAProxy.
- API replica A.
- API replica B.
- Worker.
- PostgreSQL.
- Collector.
- Prometheus.
- Loki.
- Tempo.
- Groq provider.
- Notification dispatcher.
- Remediation simulator where enabled.

Distinguish:

    HEALTHY

    DEGRADED

    UNAVAILABLE

    UNKNOWN

    DISABLED

    NOT_CONFIGURED

Adapt terminology to existing conventions.

Do not report disabled optional components as failures.

Do not mark a component healthy merely because a container process exists.

Where appropriate expose:

- Last successful observation.
- Last failure.
- Response duration.
- Dependency status.
- Data freshness.
- Failure reason.
- Recovery timestamp.

Bound health-check execution.

Avoid excessive repeated provider calls.

Groq health monitoring must not consume unnecessary inference quota.

---

## 20. Resolve Recurring Tempo Search Timing Failure

Investigate the repeatedly reported Tempo integration failure.

Previous evidence:

- The exact trace was retrievable.
- Search did not return the trace within 15 seconds.
- The trace subsequently appeared in bounded search.
- Targeted tests passed on rerun.

Do not immediately classify this as lost telemetry.

Distinguish:

- OTLP ingestion completion.
- Collector export completion.
- Exact trace retrieval availability.
- Search-index or search-block availability.
- Query-window correctness.
- Trace ID scoping.
- Timestamp ordering.
- Concurrent replay interference.
- Backend eventual consistency.

### Required Corrective Work

Inspect:

- Collector configuration.
- Tempo configuration.
- Replay-session trace identity.
- Search time ranges.
- Backend response behavior.
- Integration-test synchronization.
- Retry limits.

Implement a bounded, explicit readiness or eventual-consistency strategy where justified.

Prefer condition-based polling over arbitrary sleep durations.

Preserve query deadlines and explicit evidence gaps.

Do not hide genuine missing traces behind indefinite retries.

Do not make the production application assume search consistency that the backend does not guarantee.

### Acceptance

Execute repeated relevant live integration tests under:

- Isolated replay.
- Concurrent replay.
- Distinct replay-session identities.
- Exact trace retrieval.
- Bounded search retrieval.

Record actual observed behavior.

Do not claim a permanent fix solely because one rerun passes.

If a legitimate backend eventual-consistency limitation remains, document it accurately and ensure the application handles it safely.

---

## 21. Sustained Multi-Service Autonomous Monitoring

Close the previously deferred multi-service reliability acceptance item.

Use the existing service catalog and dependency graph.

Identify which services legitimately support:

- User-facing availability objectives.
- Internal service indicators.
- Latency objectives.
- Merchant impact.
- Replica impact.

Do not assign invented user-facing SLOs to internal-only services.

Enable appropriate monitoring policies for multiple services.

### Workload

Generate deterministic, clearly labeled development traffic covering:

- Healthy user-facing service.
- Degraded user-facing service.
- Internal-only degradation.
- Localized replica failure.
- Merchant-specific failure.
- Canary exclusion.
- Retry amplification.
- Gray latency degradation.

Feed actual supported telemetry through the existing acquisition pipeline.

Do not manually insert final reliability results.

### Acceptance

Verify:

1. Independent service scheduling.
2. Independent observation checkpoints.
3. Automatic evaluation.
4. Correct service isolation.
5. Correct user-facing versus internal failure accounting.
6. No unjustified incident propagation.
7. Correct incident deduplication.
8. Bounded notifications.
9. Worker restart recovery.
10. Continued evaluation when an unrelated backend query fails.

Measure actual:

- Observation volume.
- Service count.
- Evaluation count.
- Evaluation lag.
- Processing duration.
- Failures.
- Duplicates.
- Incident count.
- Notification count.

Use a justified development workload.

Do not invent production-scale benchmark claims.

---

## 22. External-Store Historical Backfill

Address the previously deferred historical acceptance item where applicable to the specification.

The 72-hour canonical PostgreSQL replay is already verified.

The outstanding gap is external telemetry store acquisition and normalization.

Inspect existing backend capabilities and historical ingestion mechanisms.

Support an appropriate path:

    Historical development observations

        → Supported external-store ingestion

        → Actual telemetry backend

        → Live query adapter

        → Canonical normalization

        → Reliability evaluation

        → Burn-tier results

        → Evidence references

At minimum verify the external metrics-store path relevant to the historical counter requirement.

Use appropriate supported ingestion methods.

Do not assume standard OTLP collection supports every historical backfill operation.

Document backend-specific limitations.

### Historical Data

Use a deterministic dataset with:

- 72 hours of one-minute samples.
- Variable traffic.
- Sustained degradation.
- Counter resets.
- Missing samples.
- Multiple service identities.
- Explicit provenance.

Verify:

- Actual sample count.
- Query range.
- Correct timestamps.
- Counter resets.
- Scrape gaps.
- Data completeness.
- All four burn-rate tiers.
- Request-volume weighting.
- Stable evidence references.

Do not treat an in-memory calculation as external-store verification.

Do not wait 72 real hours.

Where external historical ingestion cannot be completed through a supported mechanism, document the exact limitation and keep the acceptance item open.

Do not falsely close it.

---

## 23. Live Exemplar Retrieval

Investigate the deferred live exemplar requirement.

Where supported by the actual deployed telemetry infrastructure, retrieve metric exemplars and associated trace identifiers.

Verify:

- Actual exemplar retrieval.
- Valid trace ID.
- Correct observation context.
- Correct service identity.
- Trace availability.
- Stable evidence reference.
- Explicit missing or sampled-out traces.

Do not fabricate exemplars.

Do not substitute ordinary timestamp correlation and label it an exemplar join.

Preserve exact request-ID and trace-ID correlation paths.

If backend configuration changes are required, preserve existing telemetry data and compatibility.

Document actual limitations and leave unsupported acceptance open.

---

## 24. Scenario O — Alert Storm and Incident Grouping

Implement or complete evidence-driven alert grouping.

Read the official Scenario O requirements.

Generate the applicable development workload using the existing topology and supported expanded fixtures.

Group related alerts based on:

- Shared causal evidence.
- Exact dependency relationships.
- Compatible failure mechanisms.
- Relevant time relationships.
- Affected service identities.
- Common causal configuration or dependency.

Do not group incidents solely because they happened at similar times.

Do not group unrelated symptoms merely because they share a namespace.

Distinguish:

- Primary incident.
- Related symptoms.
- Independent incidents.
- Confirmed shared cause.
- Potential association.
- Unknown association.

Preserve original incident identities.

Do not delete original alerts.

Do not suppress independent severe incidents.

### Acceptance

Demonstrate:

- Multiple related alerts with a supported shared cause.
- Consolidated operational presentation.
- Preservation of original evidence.
- Independent unrelated alert remains separate.
- No unsupported grouping when causal information is missing.
- Bounded notification delivery.

Use actual input-driven behavior.

Do not hardcode Scenario O outcomes.

---

## 25. Safety-Specific Self-Monitoring

Complete previously deferred operational safety metrics and alerts.

Instrument relevant:

- Guard evaluations.
- Guard failures.
- Unknown safety state.
- Authorization refusals.
- Emergency protection.
- Controller conflict.
- Expired approvals.
- Revoked approvals.
- Kill-switch activation.
- Stale authorization.
- Remediation revalidation failure.
- Compensation failure.

Use bounded metric labels.

Preserve detailed references in logs, traces and audit records.

Do not turn every ordinary safe refusal into a platform outage alert.

Distinguish expected protective decisions from internal policy-engine failures.

A failure in the safety engine must remain fail-closed.

Do not allow availability goals to weaken authorization checks.

---

## 26. Resilience Patterns Audit

Audit existing implementation of:

- Circuit breaker.
- Bulkhead isolation.
- Timeout.
- Retry budget.
- Bounded concurrency.
- Backoff.
- Idempotency.
- Transactional outbox.
- Durable leases.
- Graceful degradation.

Verify these patterns are applied to actual relevant external dependencies.

Avoid decorative abstractions that are never used.

Ensure:

- Loki failure does not unnecessarily disable Prometheus queries.
- Tempo failure does not erase existing evidence.
- Groq failure does not stop deterministic detection.
- Notification failure does not roll back an already committed incident.
- API replica failure does not duplicate worker execution.
- Database failure does not create false successful mutation.

Keep resilience policies explicit and testable.

---

## 27. Mandatory Chaos Experiment: API Replica Failure

Perform controlled local failover.

Procedure:

1. Establish both API replicas healthy.
2. Generate repeated API requests through HAProxy.
3. Record actual instance distribution.
4. Stop or interrupt one API replica.
5. Continue sending valid requests.
6. Observe health-check transition.
7. Verify remaining replica serves traffic.
8. Verify shared incident state remains accessible.
9. Submit an eligible idempotent request.
10. Verify no unintended duplicates.
11. Restore failed replica.
12. Verify reintegration.

Measure actual:

- Successful requests.
- Failed requests.
- Failure-detection interval.
- Recovery behavior.
- Response duration where relevant.

Do not claim zero downtime without evidence.

Restore both replicas afterward.

---

## 28. Mandatory Chaos Experiment: Worker Failure

Read the official required interruption conditions.

Interrupt the worker during a controlled durable operation.

Verify:

- API remains available where supported.
- Durable job intent remains.
- Worker heartbeat absence is detected.
- Platform alert fires according to policy.
- No false successful execution is recorded.
- Lease expires or work is recovered according to policy.
- Worker restarts.
- Pending work resumes safely.
- No duplicate incident or Saga is created.
- Consumed agent budgets remain preserved.

Record actual persistence and monitoring evidence.

Restore normal operation.

---

## 29. Mandatory Chaos Experiment: Collector Failure

Read the official required Collector interruption interval.

The earlier phase demonstrated a 90-second Collector outage.

Use the actual specification's required test duration.

Verify:

- Ingestion interruption is detected.
- Observation freshness becomes stale.
- Existing telemetry remains queryable where supported.
- Missing intervals do not appear healthy.
- Reliability evaluations expose incomplete coverage.
- Self-monitoring detects the interruption.
- Collector resumes.
- Ingestion watermark advances.
- Duplicate observations remain controlled.

Do not claim recovery of telemetry that was genuinely lost during an outage.

Document actual delivery guarantees and any irrecoverable gaps.

---

## 30. Mandatory Chaos Experiment: Reasoning Provider Failure

Use the existing fault adapter or a controlled approved provider failure simulation.

Do not unnecessarily consume Groq quota.

Verify:

- Autonomous monitoring continues.
- Incident detection continues.
- Existing evidence remains available.
- Provider failure is observable.
- Agent state becomes degraded or uses configured fallback.
- Session budget remains enforced.
- Unsafe proposals remain blocked.
- Safety authorization remains operational.
- No raw model output bypasses guards.

Restore normal provider configuration.

The application must not depend on external LLM availability for deterministic reliability monitoring.

---

## 31. Additional Controlled Failure Experiments

Where relevant, verify:

### PostgreSQL interruption

- Readiness becomes degraded.
- No false successful persistent action.
- Shared API behavior remains accurate.
- Recovery after database restoration.
- Existing data preserved.

### Loki interruption

- Explicit log-evidence gap.
- Other signal backends remain usable.

### Tempo interruption

- Explicit missing trace evidence.
- Independent attribution validation remains protective.

### Notification failure

- Durable retry intent preserved.
- Incident remains accessible.

### Safety failure

- Authorization withheld.
- No infrastructure mutation.

Do not delete volumes.

Do not run destructive fault experiments against unrelated infrastructure.

Restore all services afterward.

---

## 32. Operational Health APIs

Extend existing FastAPI conventions.

Suggested endpoints:

    GET /health/live

    GET /health/ready

    GET /api/v1/platform/health

    GET /api/v1/platform/components

    GET /api/v1/platform/replicas

    GET /api/v1/platform/slo

    GET /api/v1/platform/alerts

    GET /api/v1/platform/worker

    GET /api/v1/platform/outbox

    GET /api/v1/platform/telemetry

    GET /api/v1/platform/monitoring

Adapt endpoints to existing conventions.

Requirements:

- Typed responses.
- Accurate freshness.
- Explicit degraded states.
- Bounded data retrieval.
- No credential exposure.
- Appropriate operator authorization.
- Stable existing API compatibility.

Do not expose Docker control, arbitrary process termination or unrestricted operational shell execution through the application.

---

## 33. Platform Reliability Command Center

Extend the existing frontend.

Do not begin the full Phase 9 visual redesign.

Provide an operational infrastructure page using actual API data.

### Platform Overview

Show:

- Overall health.
- API replica health.
- Load-balancer status.
- Worker status.
- Database readiness.
- Telemetry backend health.
- Groq provider health.
- Active platform alerts.

### Service Topology

Display actual deployed components and their dependencies.

Differentiate:

- Healthy.
- Degraded.
- Unavailable.
- Disabled.
- Unknown.

Do not show fake green status indicators.

### Worker and Job Health

Display:

- Heartbeat freshness.
- Pending jobs.
- Running jobs.
- Evaluation lag.
- Failed jobs.
- Retry status.
- Oldest pending work.

### Transactional Outbox

Display:

- Pending messages.
- Delivered messages.
- Failed messages.
- Oldest pending age.
- Retry behavior.

### Platform SLO

Display:

- Official objective.
- Actual measured indicator.
- Coverage.
- Error budget.
- Burn rate where applicable.
- Current alert state.

### Self-Observability Alerts

Display the three required platform alerts.

Show:

- Actual alert state.
- Trigger reason.
- First observed time.
- Relevant metric.
- Runbook reference.
- Recovery state.

### Monitoring Freshness

Display:

- Latest successful observation.
- Latest scheduled evaluation.
- Ingestion lag.
- Data watermark.
- Stale data.
- Missing signal coverage.

### Alert Grouping

Where implemented, display:

- Primary incident.
- Related symptoms.
- Shared evidence.
- Original individual alerts.
- Independent incidents.

Use actual grouped records.

---

## 34. Deployment and Configuration Management

Update Docker Compose to support the new deployment architecture.

Preserve persistent volumes.

Retain compatible development workflows.

Consider an explicit development or demonstration profile where justified.

Support:

- Correct service startup ordering.
- Health checks.
- Shared environment configuration.
- Coordinated migration.
- Internal networking.
- Stable frontend routing.
- Stable backend routing.
- Optional simulated remediation.
- Safe default autonomy.
- Provider configuration.

Do not enable live infrastructure mutation by default.

Do not silently enable the simulator in the default deployment.

Do not expose unnecessary services publicly.

Keep the local demonstration reproducible.

Document any newly required setup commands.

---

## 35. Performance and Resource Measurement

Measure actual local behavior.

Include:

- API response duration.
- API request distribution.
- Failover behavior.
- Worker evaluation lag.
- Multi-service observation processing.
- Outbox backlog.
- Database connection usage where available.
- Container CPU and memory where available.

Use bounded, justified development workloads.

Avoid excessive load that damages the local environment.

Do not claim enterprise scalability or production throughput from a laptop-based development benchmark.

Optimize genuine bottlenecks only when supported by measurements.

Avoid:

- Unbounded database connections.
- N+1 queries.
- Unnecessary repeated telemetry retrieval.
- Excessive polling.
- Unbounded background tasks.
- High-cardinality telemetry.

---

## 36. Required Testing

Preserve all previous regression tests.

Inspect actual current test inventory.

Add meaningful tests for:

### High Availability

- Two-replica startup.
- Active health checking.
- API routing.
- Replica failure.
- Replica recovery.
- Shared read consistency.
- Concurrent idempotent writes.
- Configuration consistency.

### Persistence

- Concurrent command handling.
- Atomic domain events and outbox.
- Durable job ownership.
- Lease recovery.
- Duplicate execution prevention.
- Database unavailability.

### Self-Observability

- Platform metrics.
- Worker heartbeat.
- Evaluation freshness.
- Required alert expressions.
- Alert firing and recovery.
- Dead-man's switch.
- Platform SLO coverage.

### Telemetry Reliability

- Exact trace retrieval.
- Bounded eventual-consistency search.
- Replay-session isolation.
- Concurrent replay.
- Missing signal handling.
- External-store historical acquisition.
- Live exemplars where supported.

### Multi-Service Monitoring

- Independent service policies.
- Service isolation.
- Automatic scheduling.
- Internal versus user-facing accounting.
- Localized failure.
- Notification deduplication.

### Alert Grouping

- Shared supported cause.
- Independent incident isolation.
- Incomplete evidence.
- Original alert preservation.

### Safety and Remediation Regression

- Current authorization.
- Cross-replica authorization consistency.
- Kill switch.
- Worker recovery.
- Duplicate Saga prevention.
- Conditional mutation.
- Verification hold.
- Incident closure protection.

### Architecture

- Framework-free domain.
- Existing port reuse.
- Stateless API behavior.
- Independent worker.
- No model-to-mutation bypass.
- Shared persistence.

Do not weaken existing tests.

Do not remove failing assertions.

---

## 37. Full Regression and Quality Gates

Execute the repository-supported commands for:

- Full backend regression suite.
- Architecture tests.
- Domain tests.
- Adapter contract tests.
- PostgreSQL integration tests.
- Real telemetry integration tests.
- Scheduled monitoring tests.
- Agent runtime tests.
- Safety tests.
- Remediation tests.
- Recovery-verification tests.
- High-availability tests.
- Outbox tests.
- Self-observability tests.
- Required chaos experiments.
- Ruff lint.
- Ruff formatting.
- ESLint.
- Strict TypeScript.
- Production frontend build.
- Container builds.
- Docker Compose validation.
- promtool validation.
- Browser verification.

Report actual results.

Do not hide failures or skipped tests.

If a previously reported flaky test remains unresolved, document the exact condition and application behavior.

Do not repeatedly rerun tests without investigating the cause.

---

## 38. Mandatory Deployed Demonstration

Through the actual running stack, demonstrate:

1. Frontend accesses API through HAProxy.
2. Both API replicas serve requests.
3. Shared database state is consistent.
4. Worker independently evaluates multiple services.
5. An unhealthy development workload creates an incident.
6. Duplicate requests across API replicas do not duplicate incident state.
7. Platform monitoring observes actual component health.
8. One API replica fails.
9. Remaining replica continues handling requests.
10. Failed replica recovers.
11. Worker interruption is detected.
12. Required heartbeat or platform alert fires.
13. Worker recovery resumes durable work.
14. Collector interruption produces explicit stale or incomplete observations.
15. Provider failure activates the appropriate degraded behavior.
16. Existing safety controls remain enforced.
17. Existing remediation and recovery records remain readable.
18. Platform health frontend reflects actual transitions.

Capture actual response codes, measurements, component states, alert identities and persisted records.

Do not fabricate failover results.

Do not manually change frontend status to simulate an outage.

---

## 39. Documentation

Update:

    README.md

    AGENTS.md

    docs/requirements-matrix.md

    docs/phase-status.md

    docs/deferred-acceptance.md

    docs/architecture/c4.md

    docs/monitoring.md

    docs/agent-operations.md

Create or extend:

    docs/specifications/phase-08.md

    docs/high-availability.md

    docs/platform-observability.md

    docs/platform-slo.md

    docs/platform-alerts.md

    docs/worker-resilience.md

    docs/chaos-engineering.md

    docs/operational-runbooks.md

    docs/verification/phase-8-validation.md

Document:

- Final deployment topology.
- API replica architecture.
- HAProxy configuration.
- Health-check behavior.
- Shared persistence.
- Worker lease semantics.
- Idempotency guarantees.
- Outbox delivery semantics.
- Platform telemetry.
- Exact required platform alerts.
- Dead-man's switch.
- Platform SLO.
- Actual chaos experiment results.
- Actual failover measurements.
- Historical backfill results.
- Tempo search behavior.
- Multi-service acceptance.
- Remaining limitations.

Save this master prompt inside the repository.

Update the project technology stack to include the actual deployed HAProxy integration.

Do not claim PostgreSQL high availability if PostgreSQL remains a single instance.

---

## 40. Deferred Acceptance Closure

Inspect the existing deferred acceptance register.

Address during Phase 8 where feasible:

- External-store historical backfill.
- Sustained multi-service monitoring.
- Live exemplar retrieval.
- Alert grouping.
- Safety-specific operational alerts.
- Tempo search timing and reliability.
- Platform self-observability.
- High-availability integration.

For each item record:

- Original requirement.
- Previous limitation.
- Implementation location.
- Actual verification.
- Evidence.
- Final status.

Preserve remaining items:

- Official organizer fixtures.
- Full scenario-variant matrix.
- Broader attribution and mechanism acceptance.
- Remote infrastructure pull requests.
- Controller-native GitOps.
- Pure-Groq successful attribution optimization.
- Human correction reuse.
- Learning and calibration.
- Backend-native evidence navigation where incomplete.

Do not mark deferred requirements complete without verification.

Do not expand this phase into the entire final acceptance phase.

Prioritize mandatory R13 and R17 functionality.

---

## 41. Definition of Done

### R13 — Platform Self-Observability

- Actual self-telemetry through OpenTelemetry.
- Required platform metrics.
- Exact mandatory platform alerts.
- Dead-man's switch.
- Platform SLO.
- Observable component degradation.
- Actual alert verification.
- Accurate operational frontend.

### R17 — High Availability

- Two independent API replicas.
- Free local load balancer.
- Active health checks.
- Actual traffic distribution.
- Verified API failover.
- Shared database.
- Separate worker.
- Durable idempotency.
- Shared authorization state.
- Transactional outbox.
- Safe recovery.

### Reliability Integration

- Existing closed-loop workflow preserved.
- Worker restart recovery.
- Collector failure handling.
- Provider failure handling.
- Multi-service monitoring.
- Bounded telemetry queries.
- Explicit missing-data states.
- No duplicate sensitive operations.

### Quality

- Regression results documented.
- Architecture preserved.
- Frontend build passes.
- Backend quality checks pass.
- Compose validation passes.
- Actual browser verification.
- All expected infrastructure operational.

Distinguish implementation from acceptance.

Do not claim complete official specification acceptance while required organizer fixtures are unavailable.

---

## 42. Engineering Priorities

### P0 — Mandatory High Availability and Self-Monitoring

Implement first:

- Two API replicas.
- HAProxy.
- Active health checks.
- Shared persistent state.
- Independent worker.
- Platform self-telemetry.
- Three mandatory alerts.
- Dead-man's switch.
- Platform SLO.
- Actual API failover.

### P1 — Deferred Reliability Closure

Implement:

- Sustained multi-service monitoring.
- Worker and outbox hardening.
- Collector and provider chaos experiments.
- Tempo search consistency.
- Alert grouping.
- Safety-specific monitoring.

### P2 — Additional Acceptance

Implement where justified:

- External historical backfill.
- Live exemplar retrieval.
- Additional operational measurements.
- Frontend refinement.
- Extended reliability variants.

If an earlier deferred acceptance item is technically complex, preserve its status rather than sacrificing mandatory R13 and R17 implementation.

Do not introduce unnecessary dependencies.

---

## 43. Antigravity Execution Instructions

Use available terminal, workspace, code-editing and browser capabilities.

Begin with:

    git status

    git branch

    git log -1

    git remote -v

    docker compose ps

Inspect actual project configuration.

Perform targeted implementation.

Run verification incrementally.

Rebuild only affected services where practical.

Use actual browser verification.

Do not:

- Destructively reset Git.
- Force-push.
- Delete persistent volumes.
- Reset PostgreSQL.
- Expose Groq credentials.
- Enable paid services.
- Circumvent provider limits.
- Modify unrelated system configuration.
- Connect to real production infrastructure.
- Weaken authorization.
- Fabricate monitoring results.
- Fabricate failover results.
- Fabricate benchmark measurements.

Use Antigravity's normal approval mechanism for sensitive operations.

Make routine engineering decisions independently.

Continue all safe available implementation work.

---

## 44. GitHub Completion Checkpoint

Before committing:

- Review changed files.
- Review deployment configuration.
- Review migrations.
- Review dependencies.
- Run secret scanning.
- Verify .env remains ignored.
- Verify generated artifacts are excluded.
- Verify persistent data remains intact.
- Verify existing closed-loop workflow.
- Verify infrastructure health.
- Verify test results.

Commit:

    feat: implement high availability and platform self-observability

Push to:

    origin/main

Create:

    phase-8-complete

only if mandatory internal Phase 8 acceptance is satisfied.

Otherwise create:

    phase-8-reliability-checkpoint

with an accurate description of implemented and verified functionality.

Do not create misleading completion tags.

Preserve previous milestones.

Never force-push.

Verify local and remote commit and tag targets.

---

## 45. Mandatory Completion Report

Return an evidence-based report containing:

### A. Executive Summary

Actual implementation and verification status.

### B. Deployment Architecture

Report:

- Service topology.
- API replica count.
- HAProxy configuration.
- Worker architecture.
- Shared persistence.
- Container status.
- Migration revision.

### C. High Availability

Report:

- Actual traffic distribution.
- Replica failure experiment.
- Actual successful and failed requests.
- Health-check behavior.
- Recovery behavior.
- Shared state consistency.
- Cross-replica idempotency.

### D. Platform Self-Observability

Report:

- Actual instrumentation.
- Metric names.
- Required platform alerts.
- Alert expressions.
- Actual alert firing.
- Alert recovery.
- Dead-man's switch.
- Platform SLO.

### E. Worker and Outbox

Report:

- Lease behavior.
- Worker restart.
- Pending job recovery.
- Notification recovery.
- Durable state.
- Duplicate protection.

### F. Multi-Service Monitoring

Report:

- Monitored services.
- Observation counts.
- Evaluation counts.
- Actual incident results.
- Isolation behavior.
- Evaluation lag.
- Notification results.

### G. Historical and Evidence Acceptance

Report:

- External historical backfill result.
- Actual backend queries.
- Historical sample counts.
- Live exemplar result.
- Tempo consistency investigation.
- Remaining technical limitations.

### H. Alert Grouping

Report actual Scenario O development behavior and supporting evidence.

### I. Chaos Experiments

Report actual outcomes for:

- API replica.
- Worker.
- Collector.
- Reasoning provider.
- Other tested dependencies.

### J. Regression and Frontend

Report:

- Actual test commands.
- Passing tests.
- Failing tests.
- Skipped tests.
- Build results.
- Browser verification.
- Final infrastructure health.

### K. Requirement Coverage

Report R13 and R17 independently.

Identify supporting R1, R3, R8, R9, R15 and R16 results.

### L. Deferred Acceptance

List closed and remaining items.

Do not silently mark previous gaps complete.

### M. GitHub Status

Report:

- Starting commit.
- Final commit.
- Branch.
- Tag.
- Remote verification.
- Working-tree status.

### N. Phase 9 Handoff

Identify:

- Platform health APIs.
- Monitoring APIs.
- Existing frontend pages.
- Incident lifecycle interfaces.
- Agent trajectory interfaces.
- Safety APIs.
- Remediation APIs.
- Recovery-verification APIs.
- Evidence navigation interfaces.
- Operational visualization requirements.

Provide one verdict:

    READY_FOR_PHASE_9

or:

    NOT_READY_FOR_PHASE_9

Do not block downstream frontend development on optional infrastructure improvements.

However, do not falsely claim high availability without actual failover verification.

---

## FINAL ENGINEERING DIRECTIVE

Build a reliability platform that can withstand failures in its own components.

Implement two stateless API replicas behind an actively health-checked load balancer.

Preserve shared durable operational state.

Preserve independent worker execution.

Preserve incident identity.

Preserve authorization integrity.

Preserve transactional events and outbox delivery.

Prevent duplicate sensitive operations.

Implement the exact mandatory self-monitoring alerts.

Implement the dead-man's switch.

Measure the platform's own reliability.

Do not confuse container liveness with operational health.

Do not confuse one successful rerun with a permanently fixed race condition.

Do not confuse missing telemetry with healthy behavior.

Do not weaken safety to improve apparent availability.

Do not fabricate failover, benchmark or monitoring results.

Do not claim production-wide high availability from API replication alone.

Preserve the existing verified detection-to-recovery workflow.

Execute actual failure experiments.

Execute actual tests.

Verify the actual deployed application.

Secure verified progress in GitHub.

Prepare PROHORI.AI for Phase 9.

Begin Phase 8 now.