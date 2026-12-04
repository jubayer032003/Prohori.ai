# PROHORI.AI — PHASE 8.1
## High-Availability Integration Closure, Cross-Replica Remediation, Application Rollback & Distributed Tracing

---

## 1. Engineering Mission

Act as an elite principal software architect, Site Reliability Engineer, distributed systems specialist, DevOps engineer, observability engineer and senior software quality assurance engineer.

Continue the existing PROHORI.AI engineering project.

Phase 8 has already implemented and verified its core high-availability deployment, platform alerting, shared persistence and component recovery.

Do not rebuild Phase 8.

Do not redesign the architecture.

Do not implement a new reliability platform.

Your mission is to close the specific outstanding integration requirements that prevent downstream readiness:

1. Authorized remediation across API replicas during an outage.
2. Application deployment rollback verification.
3. Complete per-stage pipeline tracing.
4. Agent tool-call tracing.
5. Reasoning provider tracing.
6. Final regression and deployment verification.

Prioritize these requirements.

Preserve remaining advanced acceptance items for Phase 11.

Do not start the Phase 9 frontend redesign during this pass.

---

## 2. Repository Baseline

Workspace:

    F:\Prohori.ai

Official specification:

    F:\CHA-BAGAN_OPS_AI_Cleaned.pdf

GitHub:

    https://github.com/jubayer032003/Prohori.ai.git

Branch:

    main

Starting checkpoint:

    be01d2848c9058e4e78de8d10ad2196d6d6477ba

Latest milestone:

    phase-8-reliability-checkpoint

Current Alembic revision:

    20261204_0010

Frontend:

    http://localhost:5173

Public API:

    http://localhost:8000

Previous report:

    NOT_READY_FOR_PHASE_9

The repository was clean and synchronized with origin/main.

Verify the current state before making changes.

Do not discard legitimate local modifications.

---

## 3. Recover Engineering Context

Read:

    AGENTS.md

    README.md

    docs/requirements-matrix.md

    docs/phase-status.md

    docs/deferred-acceptance.md

    docs/specifications/phase-08.md

    docs/high-availability.md

    docs/platform-observability.md

    docs/platform-alerts.md

    docs/platform-slo.md

    docs/worker-resilience.md

    docs/chaos-engineering.md

    docs/verification/phase-8-validation.md

    docs/verification/phase-7.1-validation.md

    docs/remediation-engine.md

    docs/remediation-saga.md

    docs/recovery-verification.md

    docs/operational-authorization.md

    docs/agent-architecture.md

    docs/agent-security.md

Inspect the actual repository implementation and locate equivalent files where paths differ.

Read the official PDF.

Extract exact acceptance requirements for:

- R13 platform self-observability.
- R17 high availability.
- Application rollback.
- Per-stage tracing.
- Tool-call tracing.
- Reasoning provider tracing.
- Shared state.
- Idempotency.
- Required failure experiments.
- Applicable remediation and authorization invariants.

Part II supersedes contradictory content in Part I.

The official specification takes precedence over assumptions in this prompt.

Identify the exact mandatory missing requirements.

Do not create arbitrary additional phase blockers.

---

## 4. Preserve Existing Verified Phase 8 Functionality

The previous report verified:

### Deployment

- Two independent FastAPI replicas.
- HAProxy active readiness checks.
- Existing frontend routing through Nginx and HAProxy.
- Separate durable worker.
- Shared PostgreSQL.
- Ten running services.
- Preserved persistent volumes.
- Existing incident preserved.
- Eight catalog services preserved.
- Simulator disabled by default.

### API Failover

Both replicas serving:

    35 HTTP 200 responses

    Zero failures

Replica A stopping:

    69 HTTP 200 responses

    Three HTTP 503 responses

    One disconnect

Replica B serving alone:

    27 HTTP 200 responses

    Zero failures

Both replicas restored:

    27 HTTP 200 responses

    Zero failures

Do not falsely describe this as zero-downtime failover.

### Cross-Replica Idempotency

Concurrent same-key replay requests reached different replicas and produced one PostgreSQL record.

Reusing the same key for a different scenario returned HTTP 409.

### Platform Alerts

All three required alerts fired and cleared:

- Workload page burn.
- Worker stall.
- Simulated controller reversion.

### Component Recovery

- Worker accepted-work recovery preserved the replay ID.
- Ninety-second Collector interruption held the ingestion watermark.
- CollectorUnavailable was reported.
- Ingestion resumed after recovery.
- Reasoning provider fault activated rules fallback.
- Incident remained NEEDS_REVIEW.

### Multi-Service Pilot

gateway-edge:

    100 failures / 240 eligible requests

    SEV-1

payments-api:

    Zero failures / 240 eligible requests

### Platform Availability

    50 successful readiness probes / 51 probes

    14.17% coverage of the one-hour window

Do not misrepresent this incomplete observation window as full SLO acceptance.

### Quality Gates

- Earlier all-options run: 148 passing tests.
- Final local run: 143 passing tests, six live checks skipped.
- Ruff passed.
- ESLint passed.
- TypeScript passed.
- Production builds passed.
- Compose validation passed.
- promtool passed.
- Browser verified the deployed platform health panel.

Preserve these capabilities.

---

## 5. Strict Scope

Mandatory Phase 8.1 deliverables:

P0:

- Cross-replica authorized remediation during failure.
- Durable Saga identity and duplicate mutation prevention.
- Application rollback verification.
- Existing safety invariants preserved.

P1:

- Eight-stage pipeline tracing.
- Agent tool-call tracing.
- Reasoning provider tracing.
- Trace correlation.
- Final all-options regression.

Do not expand this pass into:

- Full 72-hour external backfill implementation.
- Full Scenario O variant acceptance.
- Large-scale performance benchmarking.
- Comprehensive frontend redesign.
- Learning engine.
- Remote production GitOps execution.
- Additional LLM providers.
- New infrastructure frameworks.

Keep these items tracked where applicable.

---

## 6. Architecture Preservation

Maintain the Hexagonal Modular Monolith.

Preserve:

- Existing domain ports.
- Existing typed pipeline.
- Existing command handlers.
- Existing lifecycle state machine.
- Existing Reasoning port.
- Existing Remediation port.
- Existing safety authority.
- Existing authorization contract.
- Existing PostgreSQL persistence.
- Existing transactional outbox.
- Existing worker.
- Existing HAProxy architecture.
- Existing OpenTelemetry infrastructure.

The domain must remain framework-free.

Implement telemetry at application or adapter boundaries rather than introducing concrete OpenTelemetry SDK dependencies into the domain.

Do not introduce a second remediation runtime.

Do not add Kafka, Redis or another message broker.

---

## 7. Cross-Replica Authorized Remediation Acceptance

This is the most important outstanding requirement.

Existing replay idempotency proves ordinary cross-replica persistence.

It does not independently prove that authorized infrastructure mutations remain safe during API failure.

Use the existing isolated simulated infrastructure environment.

Do not connect to a real Kubernetes cluster.

Do not enable live infrastructure execution.

Do not weaken authorization.

### Prepare a Controlled Demonstration

Use the existing Phase 7.1 supported development workflow.

Establish:

- Persisted incident.
- Validated attribution.
- Authoritative simulated configuration.
- Exact target resource.
- Current target revision.
- Valid remediation proposal.
- Complete safety guard results.
- Required operator approval.
- Current AuthorizedRemediation.
- Stable idempotency identity.

Record these identities before execution.

### Cross-Replica Request Flow

1. Submit the authorized remediation through API replica A.
2. Confirm durable Saga creation.
3. Submit the same logical request through API replica B.
4. Confirm that both requests reference the same intended Saga.
5. Interrupt replica A during the controlled workflow.
6. Continue using the healthy replica through HAProxy.
7. Retrieve the same incident, authorization and Saga state.
8. Retry the same idempotent execution request.
9. Allow the independent worker to continue.
10. Verify actual conditional simulated configuration mutation.
11. Verify applied revision.
12. Restore replica A.
13. Verify both replicas return consistent Saga state.

Use actual supported endpoint routing or controlled internal replica access.

Record the API replica identity for relevant requests.

Do not merely send repeated requests to HAProxy without verifying that different replicas were actually involved.

---

## 8. Mandatory Cross-Replica Safety Invariants

Verify actual durable results:

- One intended remediation proposal.
- One intended authorization.
- One intended Saga.
- One intended logical configuration mutation.
- One correct applied revision.
- No duplicate infrastructure mutation.
- No unauthorized lifecycle transition.
- No lost operator approval.
- No reset of safety controls.
- No duplicate intended outbox record.
- No duplicate intended notification where deduplication applies.

Do not claim exactly-once delivery across external systems.

Verify the actual supported idempotency guarantees.

Use PostgreSQL evidence and simulated infrastructure state.

### Conflicting Request Test

Reuse the idempotency key with a materially different request.

Verify the appropriate conflict response.

Do not silently accept incompatible actions as valid duplicates.

### Stale Authorization Test

Change a relevant authoritative target revision before a controlled execution attempt.

Verify the existing safety authority rejects the stale authorization.

### Emergency Stop Test

Verify that current emergency-stop controls are respected across replicas.

An API replica must not use stale instance-local autonomy settings to authorize execution.

---

## 9. Preserve Worker Independence

The worker must remain independent of API replicas.

Stopping an API replica must not stop or duplicate the background worker.

Verify:

- Saga execution remains durable.
- Worker lease remains valid or recoverable.
- Existing completed steps remain recorded.
- Pending steps remain accessible.
- API recovery does not restart an already completed mutation.
- API replicas do not start competing background schedulers.

Where practical, verify one controlled worker restart during a non-destructive simulated remediation.

Reuse previous verified worker-recovery mechanisms.

Do not rebuild the worker system.

---

## 10. Application Rollback Verification

Read the official specification to establish the exact meaning of application rollback.

Do not confuse:

- Monitored workload configuration rollback.
- Remediation compensation.
- PROHORI.AI application deployment rollback.
- Database migration rollback.

These are different operations.

If the required acceptance concerns PROHORI.AI application deployment rollback, demonstrate a controlled rollback using an isolated deployment or compatible application image.

### Safe Rollback Procedure

Identify:

- Current application image or release.
- Previous compatible application image or release.
- Current schema revision.
- Schema compatibility.
- Relevant configuration.
- Existing persistent data.

Do not blindly run an older application against an incompatible migrated database.

Do not downgrade the main persistent database merely to demonstrate rollback.

Do not modify applied Alembic migrations.

Prefer a controlled isolated environment if compatibility is uncertain.

Demonstrate:

1. Existing healthy application deployment.
2. Controlled candidate application version.
3. Failed readiness or another controlled deployment fault.
4. Routing away from the unhealthy version where applicable.
5. Restoration of a compatible known-good application version.
6. Successful readiness.
7. Existing persistent incident accessibility.
8. Existing operational state preservation.
9. Accurate final deployment status.

Record actual image identifiers or release identifiers.

Do not fabricate deployment history.

Do not use destructive Git resets.

If the specification defines a different required rollback experiment, implement that exact experiment safely.

Document the interpretation.

---

## 11. Per-Stage Pipeline Distributed Tracing

The official architecture defines eight stages:

    Collect

    Observe

    Correlate

    Attribute

    Decide

    Remediate

    Verify

    Learn

Instrument the stages that are currently implemented.

Use the existing OpenTelemetry infrastructure.

The Learn stage is scheduled for Phase 10 and must not be represented as completed functionality.

Provide a tracing-compatible boundary for Learn if appropriate, but do not fabricate successful learning spans.

### Stage Span Requirements

Each actual stage execution should produce a meaningful span containing appropriate:

- Stage name.
- Component identity.
- Execution status.
- Duration.
- Relevant incident reference.
- Relevant evaluation reference.
- Investigation reference where applicable.
- Saga reference where applicable.
- Evidence count.
- Failure classification.
- Relevant policy version.
- Replay or development provenance.

Use the established semantic naming conventions.

Record exceptions appropriately.

Do not include credentials or unrestricted raw telemetry.

Keep high-cardinality identifiers out of unrestricted metric labels.

Trace attributes may contain operational identities subject to privacy and retention controls.

---

## 12. Trace Context Propagation

Verify trace-context propagation across:

- Frontend-triggered API requests where applicable.
- HAProxy.
- FastAPI.
- Application orchestration.
- PostgreSQL-backed durable jobs.
- Independent worker.
- Investigation execution.
- Agent execution.
- Safety evaluation.
- Remediation Saga.
- Recovery verification.

Use supported OpenTelemetry propagation.

For durable asynchronous operations, preserve causal correlation using stored propagation metadata, span links or another justified supported mechanism.

Do not force unrelated long-running jobs into an incorrect parent-child relationship.

Do not keep an API span artificially open while a durable Saga waits for hours.

Use span links when appropriate.

Ensure trace relationships remain meaningful after:

- API replica failure.
- Worker restart.
- Retry.
- Delayed execution.
- Human approval.

---

## 13. Agent Tool-Call Tracing

Instrument actual agent tool execution.

Use the existing centralized tool gateway.

For every meaningful tool attempt capture:

- Registered tool name.
- Authorization result.
- Execution result.
- Duration.
- Rejection classification.
- Provider identity where relevant.
- Session reference.
- Step reference.
- Evidence count.
- Retry or duplicate-call classification.
- Budget-related outcome.

Distinguish:

- Requested.
- Rejected.
- Authorized.
- Executed.
- Failed.
- Timed out.
- Cancelled.

Do not report rejected tools as successfully executed.

Do not store unrestricted raw arguments if they contain sensitive data.

Redact secrets.

Do not expose hidden model reasoning.

Preserve existing audit records as the authoritative execution history.

Tracing supplements audit persistence; it must not replace it.

---

## 14. Reasoning Provider Tracing

Instrument actual Reasoning adapter calls.

Support:

- Groq.
- Existing OpenAI-compatible provider.
- Rules provider.
- Fault adapter.

Capture appropriate:

- Provider name.
- Model identifier when applicable.
- Call duration.
- Response status.
- Provider error classification.
- Retry classification.
- Rate-limit classification.
- Fallback activation.
- Actual provider-reported input tokens.
- Actual provider-reported output tokens.
- Estimated usage where applicable.
- Session correlation.

Never fabricate provider token usage.

The deterministic rules provider must not report imaginary LLM token consumption.

Do not record API keys, authorization headers or private model reasoning.

Use existing GenAI semantic conventions where supported by installed OpenTelemetry packages.

Do not unnecessarily upgrade unrelated dependencies.

---

## 15. Safety and Remediation Tracing

Ensure the operational pipeline exposes actual spans for:

- Safety evaluation.
- Ordered guard execution where appropriate.
- Authorization revalidation.
- Remediation planning.
- Durable Saga steps.
- Conditional configuration mutation.
- Controller synchronization.
- Compensation.
- Cause-removal verification.
- Symptom-resolution verification.
- Recovery-hold evaluation.
- Closure eligibility.

A blocked guard should have an explicit protective outcome.

Do not classify every safe refusal as an internal system failure.

Do not confuse a successfully executed safety check with permission to mutate infrastructure.

Preserve the distinction between:

- Guard execution succeeded.
- Guard decision blocked the action.
- Guard execution failed internally.

---

## 16. Real Trace Backend Acceptance

Verify actual trace export through:

    Application instrumentation

        → OpenTelemetry Collector

        → Tempo

        → Existing TraceQuery adapter

Do not merely verify that a mocked span exporter received span objects.

Perform a controlled development workflow that exercises:

- API request.
- Reliability evaluation.
- Investigation.
- Agent tool execution.
- Reasoning adapter invocation.
- Safety evaluation.
- Simulated remediation.
- Recovery verification.

Retrieve actual trace or linked trace identities.

Verify relevant spans through actual Tempo queries.

Check:

- Correct service resource identity.
- Actual span names.
- Appropriate span relationships.
- Actual duration.
- Relevant operational references.
- Correct success or failure outcomes.

Use the existing bounded eventual-consistency strategy.

Distinguish exact trace retrieval from trace-search index availability.

Do not assume that search visibility is immediate.

Do not hide missing traces through indefinite retries.

---

## 17. Sampling and Trace Integrity

Inspect the existing Collector sampling configuration.

Verify the new spans are not unintentionally discarded.

Preserve the official tail-sampling requirements.

Ensure important failure traces remain retrievable according to policy.

Account for:

- Trace sampling.
- Linked asynchronous traces.
- Replay-session identity.
- Exact trace retrieval.
- Bounded search.
- Missing spans.

Do not fabricate trace IDs when a span has not been exported.

Do not change sampling to retain every trace indiscriminately if that violates the established resource policy.

Document development acceptance sampling configuration separately where required.

---

## 18. Groq Quota Preservation

Most Phase 8.1 verification is deterministic.

Use:

- Existing rules adapter.
- Existing fault adapter.
- Mocked provider transport.
- Existing recorded live-provider evidence.

A minimal actual Groq invocation may be used to verify real provider tracing if the acceptance requirement specifically needs it.

Avoid repeated expensive investigations.

Do not enable paid inference.

Do not bypass provider rate limits.

Never expose credentials.

Preserve the existing bounded agent budgets.

---

## 19. Frontend Integration Readiness

The platform health and alert-grouping APIs already exist.

Do not begin the complete Phase 9 redesign.

Verify the current frontend can access:

- Platform health.
- API replica information.
- Active platform alerts.
- Platform SLO and coverage.
- Worker health.
- Monitoring freshness.
- Incident data.
- Investigation evidence.
- Agent execution trajectory.
- Safety decisions.
- Remediation Saga.
- Recovery verification.
- Grouping projection.

Expose stable trace references where appropriate.

Backend-native evidence navigation can remain a Phase 9 or Phase 11 enhancement if not already required for core acceptance.

Preserve API compatibility.

Document frontend integration contracts for the next phase.

---

## 20. Required Tests

Preserve all existing tests.

Add focused coverage for:

### Cross-Replica Remediation

- Shared authorization.
- Same-key execution through different replicas.
- Duplicate Saga prevention.
- Duplicate mutation prevention.
- Conflicting request rejection.
- Current target revision.
- Stale authorization.
- Kill switch across replicas.
- Worker independence.

### Rollback

- Failed readiness detection.
- Compatible release restoration.
- Existing data preservation.
- Migration compatibility.
- Recovered API availability.

### Tracing

- Stage span creation.
- Successful stage execution.
- Failed stage execution.
- Tool execution spans.
- Rejected tool spans.
- Provider invocation spans.
- Provider failure spans.
- Fallback spans.
- Actual token metadata where available.
- Durable trace propagation.
- Sensitive-data redaction.

### Regression

- Incident lifecycle.
- Authorization.
- Remediation.
- Compensation.
- Recovery verification.
- Closure protection.
- Provider budgets.
- Shared persistence.
- Existing platform alert behavior.

Use actual production application boundaries.

Do not create a separate fake path used only by tests.

---

## 21. Final All-Options Regression

The previous report includes:

    148 tests passed in an all-options run

and:

    143 tests passed with six live checks skipped after later changes

Recover the actual current test inventory.

Run the complete applicable backend regression suite including live checks.

Use actual repository-supported environment configuration.

Include:

- Architecture tests.
- Domain tests.
- Adapter contract tests.
- PostgreSQL integration tests.
- Telemetry integration tests.
- Scheduled monitoring tests.
- Agent runtime tests.
- Safety tests.
- Remediation tests.
- Recovery-verification tests.
- High-availability tests.
- Platform alert tests.
- New tracing tests.

Report exact test counts.

Do not silently exclude failing tests.

The recurring Tempo timing issue must be handled through bounded eventual-consistency behavior and honest reporting.

Do not repeatedly rerun a failing test without investigating it.

Also run:

- Ruff lint.
- Ruff formatting checks.
- ESLint.
- Strict TypeScript.
- Production frontend build.
- Relevant container builds.
- Docker Compose validation.
- promtool validation.
- Browser verification.

---

## 22. Infrastructure Preservation

Preserve:

- Main PostgreSQL database.
- Existing incidents.
- Existing agent sessions.
- Existing safety decisions.
- Existing remediation records.
- Existing telemetry volumes.
- Existing application repository history.
- Existing milestone tags.
- Groq credentials.
- Default simulator-disabled configuration.
- Safe autonomy configuration.

Restore all expected services after failure testing.

Do not delete persistent volumes.

Do not reset PostgreSQL.

Do not force-push.

Do not connect to real production infrastructure.

Do not execute unauthorized infrastructure changes.

Use isolated simulated infrastructure for all remediation acceptance.

---

## 23. Deferred Acceptance Management

Keep outstanding items accurately tracked.

Unless a direct mandatory Phase 8 dependency requires them, defer:

- Sustained multi-service load acceptance.
- External-store 72-hour historical backfill.
- Live exemplar retrieval.
- Full Scenario O acceptance.
- Broader exact-attribution variants.
- Broader reporter and mechanism variants.
- Remote infrastructure pull requests.
- Controller-native GitOps verification.
- Pure-Groq attribution completion optimization.
- Learning from human corrections.
- Full A–R acceptance.
- Official organizer fixture acceptance.

Do not falsely mark these items complete.

Do not defer genuine unauthorized-execution vulnerabilities.

Do not defer cross-replica state corruption.

Do not defer duplicate infrastructure mutation defects.

Do not allow cosmetic improvements to distract from the targeted integration objectives.

---

## 24. Documentation

Update:

    README.md

    docs/requirements-matrix.md

    docs/phase-status.md

    docs/deferred-acceptance.md

    docs/high-availability.md

    docs/platform-observability.md

    docs/chaos-engineering.md

    docs/verification/phase-8-validation.md

Create:

    docs/specifications/phase-08.1.md

    docs/verification/phase-8.1-validation.md

    docs/distributed-tracing.md

Document:

- Cross-replica authorized remediation.
- Actual replica identities.
- Actual outage behavior.
- Idempotency guarantees.
- Actual Saga and applied-state results.
- Application rollback interpretation.
- Actual rollback verification.
- Per-stage tracing.
- Tool tracing.
- Provider tracing.
- Trace propagation.
- Actual Tempo evidence.
- Regression results.
- Remaining limitations.
- Phase 9 frontend integration contracts.

Save this master specification in the repository.

Do not rely on previous coding-agent conversation history.

---

## 25. GitHub Checkpoint

After implementation and verification:

- Inspect changed files.
- Review dependency changes.
- Review any migrations.
- Scan staged content for secrets.
- Verify .env remains ignored.
- Verify generated artifacts remain excluded.
- Verify persistent data remains intact.
- Verify all expected services are operational.

Commit:

    fix: finalize high availability remediation and distributed tracing acceptance

Push to:

    origin/main

Create:

    phase-8-core-verified

if the mandatory targeted integration requirements have been verified.

Create:

    phase-8-complete

only if all documented mandatory internal Phase 8 requirements are actually satisfied.

Do not create a misleading milestone.

Preserve previous checkpoint tags.

Verify local HEAD, remote main and tag targets.

Never force-push.

---

## 26. Phase 9 Readiness Criteria

Phase 9 can proceed when:

- Two-replica deployment remains operational.
- Actual API failover is verified.
- Cross-replica authorized remediation is verified.
- Duplicate sensitive mutation is prevented.
- Application rollback requirement is verified or precisely documented where externally blocked.
- Existing safety invariants remain intact.
- Implemented pipeline stages emit actual trace data.
- Agent tool execution emits actual trace data.
- Reasoning providers emit actual trace data.
- Required platform alerts remain operational.
- Existing frontend APIs remain available.
- Relevant regression results are documented.
- All verified work is secured in GitHub.

Do not block Phase 9 on unrelated optional infrastructure enhancements.

Do not falsely claim complete specification acceptance.

---

## 27. Mandatory Completion Report

Return actual evidence using the following structure.

### A. Executive Summary

What was implemented and verified.

### B. Cross-Replica Authorized Remediation

- Incident ID.
- Proposal ID.
- Authorization ID.
- Saga ID.
- Actual API replica identities.
- Failure experiment.
- Duplicate request result.
- Final applied revision.
- Number of intended mutations.
- Safety revalidation result.

### C. Application Rollback

- Official requirement interpretation.
- Initial release or image.
- Failed candidate.
- Rollback release or image.
- Readiness results.
- Persistent-data verification.
- Remaining limitations.

### D. Distributed Tracing

- Instrumented pipeline stages.
- Actual Tempo trace identities.
- Actual span names.
- Tool-call traces.
- Provider traces.
- Context propagation.
- Redaction verification.
- Missing or unimplemented stages.

### E. Regression

- Actual commands.
- Passing tests.
- Failing tests.
- Skipped tests.
- Live integration results.
- Browser results.
- Build results.

### F. Infrastructure

- API replica status.
- HAProxy status.
- Worker status.
- PostgreSQL status.
- Migration revision.
- Final container status.
- Data preservation.

### G. Deferred Acceptance

- Newly closed items.
- Remaining items.
- Mandatory versus optional limitations.

### H. GitHub Status

- Starting commit.
- Final commit.
- Branch.
- Tag.
- Push verification.
- Working-tree status.

### I. Phase 9 Handoff

Identify exact:

- Frontend pages.
- API endpoints.
- TypeScript contracts.
- Platform health models.
- Incident models.
- Investigation models.
- Evidence models.
- Agent trajectory models.
- Safety models.
- Remediation models.
- Verification models.
- Grouping models.
- Trace references.

Return one verdict:

    READY_FOR_PHASE_9

or:

    NOT_READY_FOR_PHASE_9

Provide precise reasons.

Do not invent additional blockers.

---

## FINAL DIRECTIVE

Do not restart Phase 8.

Close the targeted integration gaps.

Verify that authorized remediation remains safe across API replicas during failure.

Verify that duplicate requests do not produce duplicate infrastructure mutations.

Verify the required application rollback behavior.

Complete actual distributed tracing for implemented pipeline stages, agent tools and reasoning providers.

Preserve the independent safety authority.

Preserve existing Groq integration.

Preserve durable shared state.

Preserve the verified closed-loop remediation workflow.

Do not fabricate traces.

Do not fabricate test results.

Do not fabricate failover results.

Do not waste inference quota.

Keep remaining advanced acceptance requirements tracked.

Secure the verified implementation in GitHub.

Prepare PROHORI.AI for Phase 9.

Execute Phase 8.1 now.