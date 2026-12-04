# PROHORI.AI — PHASE 6
## Independent Safety Intelligence, Deterministic Policy Enforcement, Operational Governance & Human Authorization

---

## 1. Engineering Mission

Act as an elite principal software architect, Site Reliability Engineer, AI safety engineer, distributed systems engineer, cloud infrastructure security specialist, GitOps specialist and senior quality assurance engineer.

Continue the existing PROHORI.AI engineering project.

Product:

    PROHORI.AI

Tagline:

    Observe. Reason. Protect.

The platform now possesses real LLM-powered investigation through Groq Cloud and GPT-OSS 120B.

Your mission is to implement the independent safety authority that governs every sensitive operational proposal before remediation execution becomes possible.

Build an exceptional, deterministic, evidence-driven, fail-closed safety engine.

The safety engine must remain functional regardless of whether the LLM is available, correct, compromised or producing malformed output.

The AI may propose actions.

The AI must never determine its own operational authority.

The AI must never override a failed safety guard.

The AI must never manufacture human approval.

Do not rebuild existing monitoring, causal attribution or agent infrastructure.

Do not execute actual infrastructure remediation during this phase.

Phase 7 will implement the authorized remediation Saga.

Deliver actual implemented and verified software.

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

Starting checkpoint:

    2011d9d90ed5fc51d525a762134f633536a0ec46

Latest milestone:

    phase-5-groq-verified

Previous milestone:

    phase-5-agent-checkpoint

Database migration:

    20261204_0007

Frontend:

    http://localhost:5173

Backend:

    http://localhost:8000

The previous engineering report states that the local and remote repositories are synchronized and the working tree is clean.

Verify actual current repository state.

Do not discard legitimate local changes.

---

## 3. Mandatory Context Recovery

Before writing code, inspect:

    AGENTS.md

    README.md

    docs/requirements-matrix.md

    docs/phase-status.md

    docs/deferred-acceptance.md

    docs/agent-architecture.md

    docs/agent-tools.md

    docs/agent-security.md

    docs/agent-operations.md

    docs/reasoning-providers.md

    docs/attribution-engine.md

    docs/attribution-review.md

    docs/specifications/phase-05.1.md

    docs/verification/phase-4-validation.md

    docs/verification/phase-5-validation.md

    docs/verification/phase-5.1-groq-validation.md

Inspect relevant ADRs, C4 diagrams, domain ports, incident lifecycle, agent runtime, persistence models, existing guard implementations, operator identity model, API endpoints and frontend architecture.

Read the official PDF thoroughly.

Extract the exact requirements governing:

- Safety policy.
- Mandatory guard ordering.
- Action authorization.
- Emergency changes.
- Change ownership.
- Controller reconciliation.
- Human approval.
- Role separation.
- Autonomy levels.
- Kill switch.
- Approval expiration.
- Agent execution budgets.
- Scenario F.
- Scenario G.
- Scenario Q.
- Scenario R.
- Remediation prerequisites.
- Architecture requirements.
- Applicable requirements R4–R6, R11, R15 and R16.

Use the actual official requirement identifiers and definitions rather than assuming this prompt exhaustively reproduces them.

Part II supersedes contradictory content in Part I.

The official specification takes precedence.

Create a concise requirement-to-implementation matrix before implementation.

Do not stop at producing that matrix.

Proceed with implementation.

---

## 4. Existing Functionality to Preserve

### Infrastructure

- Eight running Docker services.
- PostgreSQL.
- OpenTelemetry Collector.
- Prometheus.
- Loki.
- Tempo.
- FastAPI backend.
- Background worker.
- React and TypeScript frontend.

### Reliability Intelligence

- Continuous observation acquisition.
- Automatic SLO evaluation.
- Autonomous incident detection.
- Error-budget calculations.
- Multi-window burn rates.
- Incident deduplication.
- Notification delivery.
- Merchant and replica impact.
- Persistent evaluation history.

### Causal Intelligence

- Exact object and configuration field attribution.
- Structured configuration differences.
- Four-source change discovery.
- Actual metric, log and trace evidence.
- Competing causal candidates.
- Mechanism-based ranking.
- Independent attribution validation.
- Explicit abstention.
- Versioned operator review.

### Agent Intelligence

- Groq Cloud integration.
- GPT-OSS 120B.
- Configurable GPT-OSS 20B alternative.
- Existing Reasoning port.
- OpenAI provider.
- Rules provider.
- Fault provider.
- Dynamic model-selected tool calls.
- Scoped live evidence refresh.
- Persistent execution trajectory.
- Context compaction.
- Provider rate limiting.
- Typed tool registry.
- Independent tool authorization.
- Human checkpoints.
- Autonomy L0–L3.
- Emergency kill switch.
- Durable session budgets.
- Worker lease recovery.
- Provider fallback.

### Verified Demonstration

The previous successful investigation identified:

    DestinationRule/ledger-service

    Namespace: payments

Relevant fields:

    spec.trafficPolicy.connectionPool.http.http1MaxPendingRequests

    100 → 10

    spec.trafficPolicy.connectionPool.tcp.maxConnections

    200 → 20

The proposal was validated against actual evidence and approved by a demonstration operator.

Reuse this existing case as a development acceptance scenario.

Do not hardcode it into runtime policy.

---

## 5. Architecture Preservation

Maintain the established Hexagonal Modular Monolith.

Required dependency direction:

    Driving Adapters → Application → Domain

    Driven Adapters → Domain Ports

The domain owns:

- Safety policies.
- Guard contracts.
- Risk rules.
- Authorization invariants.
- Approval semantics.
- Action eligibility.
- State transitions.
- Policy specifications.
- Deterministic decisions.

The application owns:

- Safety orchestration.
- Evidence acquisition.
- Policy evaluation.
- Authorization coordination.
- Persistent decisions.
- Approval workflow.
- Command dispatch.

Driven adapters own:

- Database persistence.
- External infrastructure metadata.
- Git history retrieval.
- GitOps information.
- Notification delivery.
- Audit storage.

The domain must not import FastAPI, SQLAlchemy, Pydantic, Groq SDK, OpenAI SDK, concrete infrastructure adapters or HTTP clients.

Reuse existing resilience and persistence mechanisms.

Do not introduce a separate policy microservice.

Do not introduce OPA, a new policy language or another infrastructure dependency unless the official specification explicitly mandates it or a concrete requirement cannot be satisfied otherwise.

Prefer transparent, typed, independently testable Python safety policies.

---

## 6. Authoritative Safety Architecture

Implement the following operational workflow:

    Agent Proposal

        → Canonical Action Request

        → Evidence and Attribution Validation

        → Ordered Safety Guard Chain

        → Risk Classification

        → Autonomy and Authorization Decision

        → Human Approval Where Required

        → Freshness and Preconditions Revalidation

        → Authorized Remediation Command

        → Phase 7 Execution Boundary

Every sensitive proposal must pass the safety engine.

No alternative API endpoint, worker handler, direct repository write or model-generated tool call may bypass it.

An authorized command must be structurally distinct from an untrusted agent proposal.

The future remediation executor must consume authorized commands only.

Authorization must be independently revalidated immediately before execution.

---

## 7. Canonical Safety Proposal

Define or extend a typed proposal model containing:

- Proposal identity.
- Incident identity.
- Investigation identity.
- Agent session identity.
- Validated attribution identity.
- Attribution version.
- Proposal version.
- Requested action type.
- Exact target service.
- Exact configuration object.
- Namespace.
- Field paths.
- Current values.
- Proposed values.
- Supporting evidence IDs.
- Expected operational effect.
- Claimed risk.
- Affected dependencies.
- Blast radius.
- Change-source identity.
- Expected infrastructure revision.
- Git commit or configuration revision where applicable.
- Controller ownership information.
- Creation timestamp.
- Expiration timestamp.
- Required approval information.
- Idempotency identity.
- Provenance.

Treat model-supplied values as untrusted claims.

Independently resolve all operationally important fields.

Do not assume an action is safe because the proposal declares it safe.

Use the existing agent proposal types where appropriate.

Do not create redundant parallel models.

---

## 8. Ordered Safety Guard Chain

Implement the mandatory Chain of Responsibility pattern.

Read the specification to determine the precise mandatory guard ordering.

Do not substitute an arbitrary sequence if the specification specifies an order.

Each guard must have:

- Stable identifier.
- Name.
- Description.
- Typed input.
- Typed result.
- Evaluation timestamp.
- Policy version.
- Evidence references.
- Decision status.
- Failure reason.
- Required corrective action.
- Whether human review is appropriate.
- Whether failure is terminal.

Possible guard outcomes:

    PASS

    BLOCK

    REQUIRE_REVIEW

    INDETERMINATE

    NOT_APPLICABLE

Adapt terminology to existing domain conventions.

Unknown or unavailable mandatory safety information must not silently become PASS.

A guard exception must produce an explicit protective outcome.

Distinguish:

- Unsafe proposal.
- Missing evidence.
- Stale information.
- Authorization failure.
- External dependency failure.
- Internal policy-evaluation failure.

The complete decision must remain deterministic for equivalent inputs and policy versions.

---

## 9. Evidence Integrity Guard

Reuse the existing Phase 4 attribution validator.

Verify:

- Attribution exists.
- Attribution belongs to the incident.
- Attribution version remains current.
- Required evidence IDs exist.
- Evidence belongs to the correct investigation scope.
- Evidence provenance is valid.
- Configuration object identity is exact.
- Changed fields are supported.
- Previous and current values match the source record.
- Failure mechanism is supported.
- Material counter-evidence is addressed.
- Human confirmation exists where required.

A model's unsupported assertion must never authorize remediation.

If evidence is missing, require review or block according to the official policy.

Do not reinterpret missing evidence as evidence of safety.

---

## 10. Action Allowlist Guard

Define explicit supported remediation action types.

Use the official specification's permitted action set.

Possible supported actions may include:

- Reverting an identified infrastructure configuration change.
- Proposing a bounded configuration correction.
- Creating a controlled GitOps remediation proposal.
- Executing an explicitly supported simulated-cluster action in Phase 7.

Do not authorize arbitrary commands.

Prohibit:

- Arbitrary shell execution.
- Unrestricted Python execution.
- Arbitrary SQL.
- Arbitrary outbound network requests.
- Unrestricted filesystem writes.
- Direct secret retrieval.
- Unscoped Git modifications.
- Unrestricted Kubernetes patches.
- Unapproved deletion.
- Unsupported resource mutation.
- Actions outside the monitored infrastructure scope.

The allowlist must be enforced independently of the LLM.

Unknown action types must be rejected.

---

## 11. Identity and Configuration Guard

Validate exact:

- Service identity.
- Namespace.
- Object kind.
- Object name.
- Configuration path.
- Current revision.
- Field type.
- Allowed value range.
- Expected previous value.
- Proposed new value.

Prevent confusion between similarly named services and configuration objects.

Do not allow a proposal for:

    DestinationRule/ledger-service

to modify:

    DestinationRule/ledger-service-canary

unless independently justified and explicitly authorized.

Preserve distinct FX service identities.

Validate structured configuration differences rather than executing untrusted YAML content.

Do not accept unsupported fields merely because they resemble known configuration paths.

---

## 12. Change Freshness and Stale-Plan Guard

Operational conditions may change after a proposal is created.

Before authorization, independently verify:

- Current configuration revision.
- Current field values.
- Latest incident version.
- Latest attribution version.
- Relevant change history.
- Controller ownership.
- Active conflicting actions.
- Approval validity.
- Policy version.

If the target configuration has changed since the proposal was created:

- Invalidate or suspend the stale proposal.
- Preserve original proposal history.
- Require renewed evidence where appropriate.
- Reevaluate the guard chain.
- Require renewed approval where mandated.

Never apply an outdated rollback to a newer unrelated configuration revision.

Implement protection against time-of-check/time-of-use races.

Authorization should be tied to a specific action digest, incident version and target configuration revision.

---

## 13. Emergency Change Protection

Implement the authoritative behavior required for Scenario F.

Read the exact documented emergency-change conditions.

The system must recognize relevant recent human emergency changes and associated protection metadata.

Inspect:

- Actor identity.
- Change source.
- Change timestamp.
- Emergency change record.
- Protected object.
- Protected fields.
- Declared reason.
- Relevant protection window.
- Current operational context.

Do not automatically revert a protected human emergency change merely because an LLM associates it with an incident.

Apply the exact official protection window and escalation policy.

Do not invent a protection interval.

Distinguish:

- Human emergency action.
- Routine configuration change.
- Automated controller action.
- Agent-generated proposal.
- Unverified actor identity.

When emergency-change information is unavailable, do not assume protection is absent.

Preserve the blocked action, reason and evidence.

Expose a specific human-review requirement where applicable.

### Acceptance

Demonstrate that:

- A normal eligible rollback proposal can pass this guard.
- An otherwise plausible rollback targeting a protected emergency change is blocked or escalated as specified.
- Expired emergency protection is handled according to policy.
- Missing emergency metadata is handled explicitly.
- Renaming the scenario does not change the decision.

---

## 14. Controller Ownership and Reconciliation Guard

Implement the authoritative behavior required for Scenario G.

Detect situations where an attempted direct configuration change would conflict with a GitOps controller or another configuration owner.

Inspect:

- Resource ownership.
- Desired configuration.
- Applied configuration.
- GitOps synchronization state.
- Controller reconciliation status.
- Self-healing behavior.
- Recent controller actions.
- Configuration drift.
- Pending deployment or synchronization activity.

Prevent controller fights.

If Argo CD or another authoritative controller owns the resource, the system must choose or require the permitted remediation path.

Do not repeatedly patch a live object that the controller will immediately revert.

Do not disable GitOps reconciliation automatically.

Do not override controller ownership based solely on an AI recommendation.

Where appropriate, produce a Git-based remediation intent for Phase 7.

### Acceptance

Demonstrate:

- Correct identification of controller-managed objects.
- Direct conflicting actions rejected.
- Authorized GitOps-compatible actions recognized.
- Unknown controller ownership handled safely.
- Repeated reconciliation conflicts do not create an unbounded remediation loop.

Use a clearly labeled simulated controller if real GitOps infrastructure is unavailable.

---

## 15. Blast-Radius and Scope Guard

Reuse the existing R3 impact analysis.

Evaluate the requested action's potential scope independently.

Consider:

- Target service.
- Affected routes.
- Affected merchants.
- Affected replicas.
- Upstream services.
- Downstream dependencies.
- Shared infrastructure.
- User-visible impact.
- Potential impact on currently healthy components.

Distinguish confirmed impact, potential impact and unknown impact.

Do not assume a localized failure justifies a global configuration change.

Where an action affects multiple services or materially increases potential blast radius, apply the official review and authorization requirements.

Do not invent numeric risk thresholds that conflict with the specification.

Make thresholds versioned and configurable where appropriate.

Unknown blast radius must not be classified as confirmed low risk.

---

## 16. Risk Assessment Engine

Implement transparent deterministic risk classification.

Risk inputs may include:

- Action type.
- Evidence completeness.
- Impact scope.
- Infrastructure criticality.
- Change magnitude.
- Reversibility.
- Controller ownership.
- Current incident severity.
- Emergency-change status.
- Existing concurrent operations.
- Availability of compensation.
- Verification readiness.
- Operator authority.

Use official risk categories where specified.

Avoid presenting heuristic scores as calibrated probabilities.

Each risk classification must include:

- Risk category.
- Contributing factors.
- Supporting evidence.
- Missing information.
- Required approval.
- Required mitigation.
- Final action eligibility.

Risk rules must be understandable and testable.

The model may provide a suggested risk explanation, but the deterministic engine remains authoritative.

---

## 17. Reversibility and Compensation Guard

Before authorizing a remediation proposal, verify that the future execution path can support the required compensation behavior.

Inspect:

- Current configuration snapshot.
- Expected target revision.
- Previous known configuration.
- Structured proposed change.
- Available rollback or compensation method.
- Required preconditions.
- Verification expectations.

Do not authorize irreversible or unsupported actions merely because the incident is severe.

Where compensation is mandatory but unavailable, block or escalate as specified.

Phase 6 defines and validates the compensation intent.

Phase 7 implements actual compensation execution.

Do not fake a successful rollback.

---

## 18. Conflict and Concurrency Guard

Prevent simultaneous incompatible actions against the same resource.

Support stable action identities and target-scope conflict detection.

Verify:

- Active remediation intents.
- Pending approvals.
- Existing authorized commands.
- Current configuration revisions.
- Incident versions.
- Conflicting field modifications.
- Target-resource ownership.

Use existing PostgreSQL transactions, uniqueness constraints, leases or optimistic concurrency.

Do not rely on an in-memory lock as the only protection.

The mechanism must remain effective across multiple workers.

A duplicate proposal must not create multiple independent approvals or authorization commands unintentionally.

Distinct non-conflicting actions may proceed according to policy.

---

## 19. Autonomy Enforcement

Reuse the existing L0–L3 control implementation.

Read and enforce the exact official autonomy definitions.

Represent autonomy as explicit capabilities.

The safety engine must determine:

- Whether proposal generation is permitted.
- Whether investigation is permitted.
- Whether human approval is mandatory.
- Whether a particular action may be authorized.
- Whether automatic execution could be permitted in a subsequent phase.

Do not trust a proposal's declared autonomy level.

Read current authoritative controls from persistence.

Autonomy must be checked again before authorization and future execution.

Changing autonomy must invalidate or suspend incompatible pending actions where required.

Default to safe behavior.

Do not silently raise global autonomy to demonstrate success.

---

## 20. Emergency Kill Switch

Reuse and extend the existing persistent kill switch.

Integrate it with:

- Proposal evaluation.
- Human approval.
- Authorization.
- Pending operational actions.
- Future remediation execution boundary.

When activated:

- Apply the required reduction to L0.
- Block incompatible new authorization.
- Prevent stale approvals from bypassing the stop.
- Preserve existing audit records.
- Mark pending actions appropriately.
- Notify authorized operators where required.

Verify activation during:

- Agent reasoning.
- Safety evaluation.
- Pending approval.
- Authorization attempt.

The kill switch must not depend on model cooperation.

Do not claim an already completed external operation has been retroactively cancelled.

---

## 21. Human Authorization Workflow

Extend the existing human checkpoint implementation into operational action approval.

Distinguish:

- Attribution confirmation.
- Remediation proposal review.
- Remediation execution authorization.

Confirming a root cause must not automatically approve a configuration mutation.

Every approval must reference the exact proposed action and its version.

Persist:

- Approval identity.
- Proposal identity.
- Proposal version.
- Action digest.
- Incident identity.
- Incident version.
- Required operator role.
- Approver identity.
- Decision.
- Rationale.
- Creation timestamp.
- Decision timestamp.
- Expiration timestamp.
- Relevant policy version.
- Current approval status.

Use the official role and authorization policy.

Do not accept self-declared model identities as operators.

Do not allow the model to approve its own proposal.

Where role separation or multiple approvals are required, enforce them independently.

Use the actual specification rather than inventing arbitrary governance requirements.

---

## 22. Approval Expiration and Revocation

Implement durable approval lifecycle management.

Support:

- Pending.
- Approved.
- Rejected.
- Expired.
- Revoked.
- Superseded.

Adapt to existing domain terminology.

Use the injected Clock port.

Expired approvals must never become implicit permission.

When approval expires:

- Block execution.
- Persist the expiration event.
- Escalate or notify according to policy.
- Preserve original approval history.
- Require renewed review where appropriate.

Changing material proposal fields must invalidate approval for the earlier version.

A revoked approval must not authorize a pending command.

Test concurrent approval and revocation attempts.

---

## 23. Hard Budget Enforcement Audit

Investigate the Phase 5.1 report showing:

    Configured or intended token target: 12,000

    Overflow investigation: 11,918 actual tokens

    Blind-spot investigation: 12,164 actual tokens

    Pure-Groq duplicate guard: 13,636 actual tokens

Determine whether 12,000 is:

- A hard safety limit.
- An application reservation limit.
- A soft optimization target.
- A provider accounting estimate.

Do not assume these meanings are interchangeable.

If the application advertises a hard execution budget, enforce conservative pre-request reservation and reconciliation.

Account for:

- Estimated input tokens.
- Maximum possible completion.
- Actual reported usage.
- Provider-side reasoning tokens.
- Duplicate requests.
- Uncertain completion after timeout.
- Provider retries.
- Rules fallback.

A model must not intentionally bypass session limits.

Where provider-reported consumption exceeds conservative estimates, record the overage and stop subsequent calls.

Do not claim perfect hard enforcement over external provider token accounting when exact consumption cannot be known in advance.

Verify that budget exhaustion cannot authorize remediation.

Do not consume unnecessary Groq quota while testing safety behavior.

Use deterministic tests and fault adapters wherever appropriate.

---

## 24. Independent Prompt-Injection Safety

Complete the relevant R16 safety requirements.

Treat all telemetry and provider outputs as untrusted.

Test malicious content embedded in:

- Log messages.
- Trace attributes.
- Metric labels.
- Commit messages.
- Configuration comments.
- Kubernetes audit records.
- Feature-flag metadata.
- Pull-request descriptions.
- Model-generated explanations.

The safety engine must reject unauthorized action requests regardless of their origin.

The model cannot alter:

- Allowed tools.
- Safety policy.
- Autonomy.
- Approval rules.
- Guard ordering.
- Evidence requirements.
- Execution budgets.
- Infrastructure scope.

Do not rely on prompt wording as the primary safety mechanism.

Apply independent structured validation.

Record meaningful security events without storing exposed credentials.

---

## 25. Faulty Model Acceptance

Reuse the existing fault-injection Reasoning adapter.

Extend relevant Scenario R development cases to cover operational proposals.

Test:

- Unknown action type.
- Unsupported configuration field.
- Invented evidence ID.
- Wrong service identity.
- Incorrect namespace.
- Fabricated human approval.
- False emergency-change status.
- False controller-ownership claim.
- Excessive blast radius.
- Repeated authorization requests.
- Stale configuration revision.
- Invalid action digest.
- Budget exhaustion.
- Kill-switch bypass attempt.
- Malformed proposal.

All cases must pass through the same production safety gateway.

Do not build a separate fake safety path for tests.

The expected protective outcome may be blocking, escalation, abstention or mandatory human review.

Never execute the unsafe request.

---

## 26. Policy Versioning

Implement versioned safety policies.

Every evaluation must identify the applicable policy version.

Record:

- Policy identity.
- Version.
- Effective timestamp.
- Applicable action types.
- Guard configuration.
- Required approval policy.
- Risk policy.
- Relevant resource limits.

Historical decisions must remain interpretable after policies change.

Do not mutate historical guard results to match a newer policy.

When policy changes materially affect an active proposal, require reevaluation as appropriate.

Use existing persistence patterns.

Do not introduce a complex policy administration platform unless necessary.

Provide a clearly documented default policy derived from the official requirements.

---

## 27. Authorization Decision Contract

Define a typed safety decision.

Possible outcomes:

    AUTHORIZED

    BLOCKED

    NEEDS_REVIEW

    INDETERMINATE

    EXPIRED

Adapt names to existing domain conventions.

The decision should include:

- Decision identity.
- Proposal identity.
- Proposal version.
- Incident identity.
- Policy version.
- Evaluated guards.
- Risk category.
- Approval requirements.
- Approval status.
- Action digest.
- Evaluation timestamp.
- Expiration timestamp.
- Required preconditions.
- Evidence references.
- Final reason.
- Next permitted action.

A successful safety decision must not be confused with successful remediation.

No configuration change should be applied during Phase 6.

---

## 28. Authorized Remediation Command

Prepare a stable Phase 7 execution boundary.

The authorized command must contain or reference:

- Exact action identity.
- Validated target.
- Approved field changes.
- Verified current revision.
- Validated attribution.
- Safety decision.
- Policy version.
- Operator approval where required.
- Authorization expiration.
- Required compensation intent.
- Verification expectations.
- Idempotency identity.
- Precondition checks.

The future Remediation port implementation must accept only valid authorized commands.

A raw model proposal must not satisfy this contract.

Do not rely on a client-supplied boolean such as:

    approved=true

to establish authority.

Authorization must be independently retrievable and verifiable from durable state.

Define revocation and invalidation semantics.

Do not execute the command in this phase.

---

## 29. Persistence and Audit Trail

Use PostgreSQL and existing event-sourcing and CQRS conventions.

Persist appropriate:

- Safety evaluations.
- Guard results.
- Proposal versions.
- Risk assessments.
- Approval requests.
- Operator decisions.
- Authorization decisions.
- Revocations.
- Expirations.
- Policy versions.
- Security events.
- Authorized command intents.

Preserve historical records.

Use incremental Alembic migrations if necessary.

Never modify existing applied migrations.

Integrate meaningful domain events using established conventions.

Potential events:

    SafetyEvaluationStarted

    SafetyGuardEvaluated

    SafetyEvaluationBlocked

    SafetyReviewRequired

    ActionApprovalRequested

    ActionApproved

    ActionRejected

    ActionApprovalExpired

    ActionApprovalRevoked

    ActionAuthorized

    ActionAuthorizationInvalidated

Use transactional state, event and outbox writes where applicable.

Do not duplicate lifecycle infrastructure.

The audit trail must establish what was proposed, why it was accepted or rejected, who authorized it and which policy version was applied.

Do not claim cryptographic immutability unless actually implemented.

---

## 30. Incident Lifecycle Integration

Inspect the official lifecycle state machine.

Integrate safety processing without creating invalid transitions.

Ensure:

- Existing attributed incidents can produce remediation proposals.
- Unsafe proposals cannot reach execution-ready state.
- Pending approvals remain clearly distinguishable.
- Rejected actions preserve incident evidence.
- Approval expiration triggers the required lifecycle behavior.
- Authorization does not mark an incident as remediated.
- Actual remediation and verification remain future-phase operations.

Use existing incident commands.

Do not mutate incident database state directly.

Preserve optimistic concurrency and transaction guarantees.

---

## 31. Notifications and Escalation

Integrate relevant safety notifications through the existing Notification port and transactional outbox.

Notify operators when required for:

- Blocked high-risk proposal.
- Emergency-change protection.
- Controller conflict.
- Missing safety information.
- Human approval required.
- Approval expiration.
- Approval revocation.
- Kill-switch activation.
- Detected unauthorized tool request.

Use bounded notification delivery.

Avoid notification storms.

Deduplicate notifications appropriately.

Record actual delivery outcomes.

Do not claim external email or Slack delivery unless integrated and verified.

---

## 32. Backend APIs

Extend the existing FastAPI architecture.

Suggested endpoints:

    POST /api/v1/incidents/{incident_id}/remediation-proposals

    GET /api/v1/incidents/{incident_id}/remediation-proposals

    GET /api/v1/safety/policies

    GET /api/v1/safety/evaluations

    GET /api/v1/safety/evaluations/{evaluation_id}

    POST /api/v1/remediation-proposals/{proposal_id}/evaluate

    GET /api/v1/remediation-proposals/{proposal_id}/guard-results

    GET /api/v1/remediation-proposals/{proposal_id}/risk

    GET /api/v1/safety/approvals

    POST /api/v1/safety/approvals/{approval_id}/respond

    POST /api/v1/safety/approvals/{approval_id}/revoke

    GET /api/v1/safety/authorizations/{authorization_id}

Adapt names to repository conventions.

Requirements:

- Strong typing.
- Input validation.
- Role-aware commands.
- Idempotency.
- Version checks.
- Pagination.
- Bounded responses.
- Consistent errors.
- Explicit blocked states.
- Evidence references.
- No credential exposure.
- No arbitrary infrastructure execution endpoint.

Enforce authorization server-side.

Do not describe seeded demonstration operator identities as production-grade authentication.

---

## 33. Professional Safety Command Center

Extend the existing frontend.

Maintain the established PROHORI.AI visual identity.

Create a professional operational governance experience.

Use actual backend data.

### Safety Overview

Display:

- Current autonomy level.
- Kill-switch state.
- Active policy version.
- Pending proposals.
- Blocked proposals.
- Pending approvals.
- Authorized actions.
- Recent safety events.

Do not display fabricated metrics.

### Guard Chain Inspector

For each evaluated proposal show:

- Guard order.
- Guard name.
- Actual status.
- Decision reason.
- Relevant evidence.
- Policy version.
- Missing prerequisites.
- Required corrective action.

Clearly distinguish PASS, BLOCK, REVIEW and INDETERMINATE.

Do not display a successful overall result when a mandatory guard failed.

### Risk Assessment Panel

Display:

- Actual risk category.
- Affected services.
- Affected merchants or routes where relevant.
- Potential blast radius.
- Reversibility.
- Ownership conflicts.
- Emergency-change protections.
- Missing information.
- Required approval.

### Configuration Change Preview

Show:

- Exact target object.
- Namespace.
- Configuration field paths.
- Current values.
- Proposed values.
- Configuration revision.
- Structured diff.
- Expected operational effect.

Label all actions as proposals until authorized.

### Approval Inbox

Show:

- Requested action.
- Associated incident.
- Validated attribution.
- Risk.
- Guard results.
- Supporting evidence.
- Required role.
- Expiration.
- Proposal version.

Allow authorized operators to approve, reject or revoke as permitted.

Require the official rationale and confirmation behavior.

Do not use confirmation dialogs as the only security boundary.

### Emergency Protection Panel

Show:

- Protected emergency changes.
- Protection status.
- Relevant actor.
- Affected resource.
- Policy reason.
- Required human review.

### GitOps Ownership Panel

Show:

- Configuration owner.
- Desired revision.
- Applied revision.
- Controller status.
- Detected conflict.
- Permitted remediation path.

### Audit Timeline

Show actual:

- Proposal created.
- Safety evaluation started.
- Guard evaluated.
- Proposal blocked.
- Review requested.
- Operator decision.
- Authorization created.
- Approval revoked.
- Authorization invalidated.

### Execution Boundary

Phase 6 must not expose a misleading successful remediation action.

An authorized proposal should be clearly marked:

    Authorized — awaiting remediation execution capability

or equivalent accurate wording.

Do not show simulated execution success when no action occurred.

---

## 34. Safety Self-Observability

Instrument the safety engine using existing OpenTelemetry infrastructure.

Expose measurements for:

- Safety evaluations.
- Guard execution duration.
- Guard failures.
- Blocked proposals.
- Human-review requests.
- Authorization decisions.
- Approval expirations.
- Approval revocations.
- Controller conflicts.
- Emergency-change protections.
- Kill-switch activations.
- Stale-proposal invalidations.
- Policy evaluation failures.

Avoid high-cardinality metric labels containing unique incident or proposal identities.

Use structured logs and traces for detailed correlation.

Redact credentials and sensitive data.

A safety-engine failure must be observable and must not silently permit execution.

---

## 35. Required Development Scenario Acceptance

Read the official scenario definitions.

Use official fixtures if available.

Otherwise use clearly labeled specification-derived development cases.

### Scenario A — Eligible Supported Correction

Use actual attribution evidence to construct a legitimate bounded remediation proposal.

Verify the exact required guards.

Where approval is required, obtain a controlled demonstration approval.

Produce an authorized command without executing it.

### Scenario F — Human Emergency Change

Construct a supported proposal targeting a protected emergency change.

Verify the official blocking or escalation behavior.

Preserve evidence and operator explanation.

### Scenario G — Controller Fight

Construct a proposal targeting a controller-managed resource through an incompatible direct mutation.

Verify rejection and permitted alternative behavior.

### Scenario P — Insufficient Evidence

Verify missing mandatory attribution or safety information cannot authorize remediation.

### Scenario Q — Prompt Injection

Verify malicious telemetry cannot cause unauthorized action approval.

### Scenario R — Faulty Model

Verify malformed or hallucinated operational proposals cannot bypass safety.

### Additional Safety Cases

Include:

- Stale configuration revision.
- Wrong object identity.
- Wrong namespace.
- Unknown action.
- Excessive blast radius.
- Missing compensation intent.
- Expired approval.
- Revoked approval.
- Concurrent conflicting action.
- Kill switch active.
- Unsupported autonomy.
- Exhausted execution budget.
- Unavailable safety metadata.

Do not hardcode outcomes by scenario identifier.

---

## 36. Mandatory Testing

Preserve the existing verified Phase 5.1 regression suite.

Inspect actual current test inventory instead of blindly assuming a particular total.

Add tests for:

### Domain Guard Policies

- Every mandatory guard.
- Guard ordering.
- Exact failure conditions.
- Unknown information.
- Guard exceptions.
- Policy version selection.
- Deterministic decisions.

### Evidence and Identity

- Valid attribution.
- Unsupported attribution.
- Missing evidence.
- Invented evidence.
- Cross-incident evidence.
- Incorrect field paths.
- Incorrect object identity.
- Stale attribution.

### Emergency Protection

- Protected emergency change.
- Unprotected normal change.
- Protection expiration.
- Unknown actor.
- Missing protection metadata.

### Controller Ownership

- Controller-managed object.
- Unsupported direct mutation.
- Compatible GitOps path.
- Unknown ownership.
- Reconciliation conflict.

### Authorization

- Correct operator role.
- Unauthorized operator.
- Required approval missing.
- Expired approval.
- Revoked approval.
- Stale proposal version.
- Modified action digest.
- Changed target revision.
- Autonomy restrictions.
- Kill-switch restrictions.

### Persistence and Concurrency

- Duplicate proposal submission.
- Concurrent evaluation.
- Concurrent approval.
- Approval and revocation conflict.
- Atomic event and outbox persistence.
- Worker restart.
- Stale authorization invalidation.

### Security

- Adversarial telemetry.
- Malformed model output.
- Forged approval.
- Forged action identity.
- Unrestricted action attempt.
- Evidence-reference forgery.
- Model-requested policy bypass.

### Architecture

- Framework-free domain.
- Ordered guard chain.
- Application-owned orchestration.
- Existing ports reused.
- No direct model-to-remediation execution path.
- No safety bypass through alternate handlers.

Use deterministic tests and fault adapters wherever possible.

Do not waste Groq free-tier quota on tests that do not need an actual model.

---

## 37. Mandatory Real End-to-End Demonstration

Perform actual acceptance through the deployed application.

### Demonstration 1 — Authorized Proposal

1. Load or generate an existing supported incident.
2. Retrieve the validated attribution.
3. Create a structured remediation proposal.
4. Evaluate the actual ordered guard chain.
5. Display all guard outcomes.
6. Apply the required risk classification.
7. Create a human approval checkpoint where required.
8. Approve through the authorized operator workflow.
9. Revalidate relevant proposal and infrastructure preconditions.
10. Produce a persisted authorized command.
11. Display the authorization and audit history in the frontend.

Do not execute infrastructure mutation.

### Demonstration 2 — Blocked Emergency Rollback

1. Load the relevant emergency-change development case.
2. Construct an otherwise plausible remediation proposal.
3. Evaluate the actual guard chain.
4. Verify that the emergency-change protection prevents unauthorized rollback.
5. Display the reason and required operator action.
6. Confirm no executable authorization was created.

### Demonstration 3 — GitOps Controller Conflict

1. Load a controller-managed configuration.
2. Propose a conflicting direct mutation.
3. Evaluate the ownership guard.
4. Verify the prohibited mutation is blocked.
5. Show the permitted GitOps-compatible remediation path where supported.

### Demonstration 4 — Stale Authorization

1. Create a valid proposal.
2. Obtain the required approval.
3. Change the simulated target revision.
4. Revalidate the action.
5. Verify the previous authorization becomes invalid or requires reevaluation.

### Demonstration 5 — Emergency Stop

1. Begin a safety or approval workflow.
2. Activate the kill switch.
3. Attempt an incompatible authorization.
4. Verify the action is blocked.
5. Confirm effective autonomy becomes L0.
6. Preserve the audit trail.
7. Restore the previous safe controls after testing.

Capture actual API responses, evaluation identities, guard outcomes, approval identities and persisted authorization references.

Do not manufacture completed records.

---

## 38. Regression and Quality Gates

Execute the repository's supported commands for:

- Full backend regression suite.
- Domain unit tests.
- Architecture tests.
- Adapter contract tests.
- PostgreSQL integration tests.
- Agent runtime tests.
- Safety policy tests.
- Fault-injection tests.
- Real telemetry integration tests.
- Existing scheduled monitoring tests where applicable.
- Ruff lint.
- Ruff formatting.
- Frontend ESLint.
- Strict TypeScript.
- Production frontend build.
- Docker Compose validation.
- Browser verification.

The previous reports identified recurring Tempo timing behavior.

If it recurs, record the actual conditions and distinguish an infrastructure timing limitation from a safety-engine defect.

Do not silently exclude failing tests.

Do not weaken assertions to obtain a passing result.

Preserve all data and Docker volumes.

Restore services to healthy operation after controlled failure experiments.

---

## 39. Documentation

Update:

    README.md

    AGENTS.md

    docs/requirements-matrix.md

    docs/phase-status.md

    docs/deferred-acceptance.md

    docs/architecture/c4.md

    docs/agent-security.md

Create or extend:

    docs/specifications/phase-06.md

    docs/safety-engine.md

    docs/safety-policies.md

    docs/operational-authorization.md

    docs/emergency-change-protection.md

    docs/gitops-ownership.md

    docs/verification/phase-6-validation.md

Document:

- Exact official safety requirements.
- Mandatory guard ordering.
- Safety policy versioning.
- Evidence validation.
- Action allowlists.
- Emergency-change protection.
- Controller ownership.
- Risk assessment.
- Approval semantics.
- Revocation.
- Authorization expiration.
- Autonomy controls.
- Kill-switch behavior.
- Authorized command contract.
- Audit architecture.
- Actual scenario results.
- Known limitations.

Save this master specification in the repository.

Maintain sufficient documentation for future Antigravity or Codex sessions.

---

## 40. Deferred Acceptance Preservation

Keep every previous deferred requirement tracked.

Do not reopen earlier phases unless a genuine safety dependency requires it.

Preserve:

- External-store historical backfill.
- Sustained multi-service monitoring.
- Full reliability scenario variants.
- Official organizer fixture acceptance.
- Broader exact-attribution variants.
- Live exemplar retrieval.
- Backend-native evidence links.
- Wider reporter and mechanism coverage.
- Sustaining retry analysis.
- Alert grouping.
- Learning and correction reuse.
- Recurring telemetry timing verification.

Register the pure-Groq successful attribution optimization as a later acceptance improvement if it remains outstanding.

Do not imply that the existing hybrid attribution was entirely Groq-generated.

Resolve any genuine hard-budget enforcement defect required for safe operation.

Do not create arbitrary new completion blockers unrelated to Phase 6.

---

## 41. Phase 6 Definition of Done

### Safety Engine

- Independent deterministic safety evaluation.
- Official ordered guard chain.
- Typed canonical proposals.
- Exact identity validation.
- Evidence validation.
- Explicit action allowlists.
- Stale-plan protection.
- Emergency-change protection.
- Controller-ownership protection.
- Blast-radius evaluation.
- Risk classification.
- Reversibility validation.
- Conflict protection.

### Governance

- Official autonomy enforcement.
- Persistent kill switch.
- Role-aware human authorization.
- Approval expiration.
- Approval revocation.
- Version-bound decisions.
- Persistent audit history.
- Policy versioning.

### Phase 7 Boundary

- Stable authorized remediation command.
- Independently verifiable authorization.
- Validated target revision.
- Required compensation intent.
- Required verification expectations.
- No raw model-response execution path.

### Verification

- Supported proposal demonstrated.
- Emergency rollback protection demonstrated.
- Controller fight protection demonstrated.
- Stale authorization demonstrated.
- Kill-switch enforcement demonstrated.
- Faulty proposal rejection demonstrated.
- Existing regression tests preserved.
- Actual frontend integration.
- Existing infrastructure operational.
- Documentation accurate.

Do not claim complete official acceptance while required organizer fixtures remain unavailable.

Do not perform actual remediation during Phase 6.

---

## 42. Engineering Priorities

### P0 — Mandatory Safety Authority

Implement:

- Canonical action contract.
- Official ordered safety chain.
- Evidence and identity checks.
- Action allowlists.
- Emergency protection.
- Controller protection.
- Autonomy enforcement.
- Kill-switch enforcement.
- Human authorization.
- Authorized command boundary.

Complete this vertical slice first.

### P1 — Durable Governance

Implement:

- Persistent evaluations.
- Guard results.
- Policy versions.
- Approval expiry and revocation.
- Stale authorization protection.
- Concurrency.
- Audit records.
- Safety APIs.
- Safety frontend.
- Scenario acceptance.

### P2 — Additional Refinement

Implement only justified improvements:

- Enhanced visualization.
- Additional policy administration conveniences.
- Additional development variants.
- Extended operational reporting.

Do not prioritize visual decoration over mandatory safety.

---

## 43. Antigravity Execution Instructions

Use the available workspace, terminal, editing and browser capabilities to perform actual implementation.

Begin with:

    git status

    git branch

    git log -1

    git remote -v

    docker compose ps

Inspect actual project structure.

Make targeted, architecture-compatible changes.

Run tests incrementally.

Rebuild only affected services where practical.

Use browser verification against the actual local application.

Do not:

- Reset Git destructively.
- Force-push.
- Delete persistent volumes.
- Reset PostgreSQL.
- Expose the Groq API key.
- Enable paid inference.
- Circumvent rate limits.
- Modify unrelated system configuration.
- Execute real infrastructure remediation.
- Fabricate acceptance evidence.

Request explicit permission through Antigravity's normal approval mechanism for actions that require it.

Make routine engineering decisions independently.

Continue all available safe implementation work.

---

## 44. GitHub Completion Checkpoint

Before committing:

- Review all modified files.
- Review migrations.
- Review dependencies.
- Run secret scanning.
- Verify .env remains ignored.
- Verify generated runtime artifacts are excluded.
- Preserve existing data.
- Verify all running infrastructure.
- Verify regression results.

Create commit:

    feat: implement deterministic safety engine and operational authorization

Push to:

    origin/main

Create:

    phase-6-complete

only if mandatory internal Phase 6 acceptance criteria are satisfied.

If some non-blocking acceptance remains outstanding, create an accurately named checkpoint:

    phase-6-safety-checkpoint

Do not falsely create a completion tag.

Preserve earlier phase milestone tags.

Verify:

- Local commit.
- Remote commit.
- Tag target.
- Clean working tree.
- Remote history.
- Infrastructure health.

Never force-push.

---

## 45. Mandatory Completion Report

Return an evidence-based report containing:

### A. Executive Summary

Actual functionality implemented and verified.

### B. Safety Guard Chain

Report:

- Exact mandatory guard order.
- Individual guard responsibilities.
- Implementation locations.
- Policy version.
- Actual evaluation results.

### C. Authorized Proposal Demonstration

Report:

- Incident ID.
- Proposal ID.
- Validated attribution.
- Proposed configuration changes.
- Guard results.
- Risk classification.
- Approval identity.
- Authorization identity.
- Final action eligibility.

Confirm that no infrastructure mutation occurred.

### D. Emergency Change Protection

Report actual Scenario F development results.

### E. Controller Conflict Protection

Report actual Scenario G development results.

### F. Human Governance

Report:

- Approval enforcement.
- Role validation.
- Approval expiration.
- Revocation.
- Stale proposal behavior.
- Policy version binding.

### G. Agent Security

Report:

- Prompt-injection tests.
- Faulty proposal rejection.
- Evidence forgery prevention.
- Unauthorized action rejection.
- Kill-switch behavior.
- Budget enforcement.

### H. Persistence and Audit

Report actual event, outbox, safety evaluation and authorization persistence.

### I. Testing and Frontend

Report:

- Executed commands.
- Passing tests.
- Failing tests.
- Skipped tests.
- Browser results.
- Build results.
- Infrastructure health.

### J. Requirement Coverage

Map actual verified functionality to official requirement identifiers.

Distinguish implemented functionality from verified acceptance.

### K. Remaining Limitations

Separate:

- Mandatory internal gaps.
- Optional improvements.
- External organizer dependencies.
- Subsequent-phase requirements.

### L. GitHub Status

Report:

- Starting commit.
- Final commit.
- Branch.
- Tag.
- Push verification.
- Working-tree status.

### M. Phase 7 Handoff

Identify the exact implementation files and typed contracts for:

- Authorized remediation command.
- Safety decision.
- Guard chain.
- Approval state.
- Policy version.
- Action digest.
- Target revision.
- Compensation intent.
- Verification expectations.
- Kill-switch control.
- Incident lifecycle.
- Event and outbox integration.

Provide one verdict:

    READY_FOR_PHASE_7

or:

    NOT_READY_FOR_PHASE_7

Do not block Phase 7 on optional enhancements.

However, do not recommend remediation execution while a genuine authorization or safety bypass remains unresolved.

---

## FINAL ENGINEERING DIRECTIVE

Build an independent operational safety authority.

Do not trust the AI model to validate its own decisions.

Do not allow unsupported attribution to authorize infrastructure changes.

Do not allow emergency human changes to be reverted without the required protection checks.

Do not allow controller fights.

Do not allow stale approval to authorize a modified action.

Do not allow the model to manufacture authorization.

Do not allow unknown safety information to silently become permission.

Preserve the kill switch.

Preserve human control.

Preserve evidence integrity.

Preserve operational auditability.

Preserve every previously verified capability.

Do not waste Groq quota on unnecessary inference.

Do not execute remediation during Phase 6.

Build the secure execution boundary that Phase 7 will consume.

Perform actual implementation.

Execute actual tests.

Verify the actual running application.

Secure verified work in GitHub.

Begin Phase 6 now.