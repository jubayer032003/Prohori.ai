# PROHORI.AI — PHASE 7
## Authorized Autonomous Remediation, GitOps Execution, Compensating Saga & Independent Recovery Verification

---

## 1. Engineering Mission

Act as an elite principal software architect, Site Reliability Engineer, distributed systems engineer, Kubernetes and Istio specialist, GitOps engineer, infrastructure automation specialist, AI safety engineer and senior quality assurance engineer.

Continue the existing PROHORI.AI engineering project.

Product:

    PROHORI.AI

Tagline:

    Observe. Reason. Protect.

The platform currently possesses:

- Continuous telemetry acquisition.
- Autonomous reliability monitoring.
- Automatic incident detection.
- Evidence-backed root cause attribution.
- Genuine Groq-powered bounded agentic investigation.
- Independent deterministic safety validation.
- Persistent human authorization.
- Emergency operational controls.

Your mission is to implement the authorized remediation and independent recovery-verification stages.

Transform PROHORI.AI into a closed-loop incident management platform capable of safely progressing from detection through investigation, attribution, authorization, remediation, verification and eligible incident closure.

Build a genuine remediation engine.

Do not build a scripted rollback demonstration.

Do not merely mark incidents as resolved after an AI recommendation.

Do not rebuild previously implemented components.

The model may propose actions, but only independently authorized commands may reach the remediation executor.

Deliver actual software, actual state mutations within the isolated simulated infrastructure boundary, actual GitOps workflow verification and actual telemetry-backed recovery decisions.

---

## 2. Repository and Verified Baseline

Workspace:

    F:\Prohori.ai

Official specification:

    F:\CHA-BAGAN_OPS_AI_Cleaned.pdf

GitHub repository:

    https://github.com/jubayer032003/Prohori.ai.git

Branch:

    main

Starting commit:

    566a64183e3b8cd3c30c867dda41a08678629d26

Latest milestone:

    phase-6-safety-checkpoint

Previous milestone:

    phase-5-groq-verified

Database revision:

    20261204_0008

Frontend:

    http://localhost:5173

Backend:

    http://localhost:8000

Previous verification:

- 131 backend tests passed in the all-options run, with one additional Tempo replay failure reported.
- All three targeted live replay tests passed after rollout.
- Separate agent-to-safety handoff verification passed.
- Ruff passed.
- ESLint passed.
- Strict TypeScript passed.
- Vite production build passed.
- Docker Compose validation passed.
- Python 3.12 import checks passed.
- All eight services running.
- Persistent volumes preserved.
- Credential-pattern scan returned no matches.
- Local and remote main synchronized.
- Working tree clean.

Verify actual current repository state before implementation.

Do not discard legitimate local changes.

---

## 3. Mandatory Context Recovery

Read:

    AGENTS.md

    README.md

    docs/requirements-matrix.md

    docs/phase-status.md

    docs/deferred-acceptance.md

    docs/safety-engine.md

    docs/safety-policies.md

    docs/operational-authorization.md

    docs/emergency-change-protection.md

    docs/gitops-ownership.md

    docs/attribution-engine.md

    docs/agent-architecture.md

    docs/agent-security.md

    docs/agent-operations.md

    docs/reasoning-providers.md

    docs/specifications/phase-05.1.md

    docs/specifications/phase-06.md

    docs/verification/phase-5.1-groq-validation.md

    docs/verification/phase-6-validation.md

Inspect existing:

- Architecture Decision Records.
- C4 diagrams.
- Domain entities.
- Domain ports.
- Lifecycle state machine.
- Remediation contracts.
- Safety authorization contracts.
- Agent proposals.
- Worker infrastructure.
- Event store.
- Transactional outbox.
- PostgreSQL models.
- Telemetry adapters.
- Configuration settings.
- Frontend modules.
- Test conventions.
- Existing migrations.

Read the official PDF.

Extract exact requirements governing:

- R6: Remediation execution and closure.
- R11: GitOps remediation.
- R12: Recovery verification.
- Applicable R4 and R5 safety requirements.
- Incident lifecycle.
- Required Saga and Command patterns.
- Compensation behavior.
- Mandatory recovery hold windows.
- Scenario A.
- Scenario F.
- Scenario G.
- Scenario H.
- Scenario M.
- Relevant gray-failure and incomplete-evidence cases.
- Required remediation ports and adapters.

Part II supersedes contradictory content in Part I.

The official specification takes precedence over assumptions in this prompt.

Do not invent verification thresholds, cooldowns or hold periods when the specification defines them.

Create a concise requirement-to-implementation matrix.

Then execute actual implementation.

---

## 4. Preserve Existing Architecture

Maintain the Hexagonal Modular Monolith.

Required dependency direction:

    Driving Adapters → Application → Domain

    Driven Adapters → Domain Ports

The domain owns:

- Remediation command contracts.
- Saga state transitions.
- Execution eligibility.
- Compensation policies.
- Recovery-verification rules.
- Incident lifecycle invariants.

The application owns:

- Saga orchestration.
- Safety revalidation.
- Authorization coordination.
- Step execution.
- Durable retries.
- Verification scheduling.
- Compensation coordination.
- Notification workflows.

Driven adapters own:

- Simulated infrastructure state.
- Git operations.
- GitHub pull-request operations.
- GitOps controller integration.
- Telemetry retrieval.
- Database persistence.

The framework-free domain must not import:

- FastAPI.
- SQLAlchemy.
- Pydantic.
- Groq SDK.
- OpenAI SDK.
- Kubernetes SDK.
- GitHub SDK.
- HTTP transport implementations.
- Concrete infrastructure adapters.

Reuse the existing Remediation port.

Do not introduce a duplicate remediation service architecture.

Do not add unnecessary databases, message brokers or orchestration frameworks.

---

## 5. Critical Phase 6 Integration Handoff

Inspect and reuse:

    backend/src/prohori/domain/safety/authorization.py

    backend/src/prohori/adapters/persistence/safety.py

    backend/src/prohori/domain/agent.py

    backend/src/prohori/application/agent/runtime.py

    backend/src/prohori/application/agent/tools.py

    backend/src/prohori/domain/lifecycle/incident.py

    backend/src/prohori/domain/ports/contracts.py

    backend/src/prohori/bootstrap.py

Use actual equivalent paths if the repository has evolved.

The existing executor boundary must consume a current:

    AuthorizedRemediation

The Phase 6 safety authority implements:

    safety-v1

Preliminary validation includes:

- Evidence integrity.
- Action allowlist.
- Exact identity.
- Revision freshness.
- Compensation availability.

Official guard sequence:

1. Human recency.
2. Emergency protection.
3. Controller ownership.
4. Sync window.
5. Idempotency.
6. Blast radius.
7. Autonomy.
8. Approval.

Preserve the exact official guard order.

Do not weaken or bypass the existing safety authority.

### Existing Integration Gap

The running application previously refused proposal:

    safe-f374f9e4427141d0a0af40efcff048e7

because authoritative target state was missing.

This is correct fail-closed behavior.

Implement a legitimate authoritative target-state adapter so that an eligible simulated remediation can be validated against actual stored infrastructure state.

Do not simply change the freshness guard to PASS.

Do not create fabricated authoritative metadata solely to satisfy the safety engine.

---

## 6. Execution Environment and Safety Boundary

Phase 7 initially targets isolated simulated infrastructure.

Support the mandatory simulated-cluster and Git-based remediation adapters.

Clearly distinguish:

- Live telemetry.
- Simulated infrastructure.
- Fixture-backed infrastructure.
- Local GitOps simulation.
- Actual isolated Git repository operations.
- Actual remote GitHub operations where explicitly configured.
- Real Kubernetes execution, if ever introduced later.

The existing development repository is:

    jubayer032003/Prohori.ai

This is the application source repository.

Do not use it as the monitored workload's configuration repository.

Create or use a separate isolated local infrastructure Git repository for development demonstrations.

Do not modify unrelated user repositories.

Do not connect to real production Kubernetes clusters.

Do not push configuration changes to real infrastructure repositories without explicit operator authorization.

Reject simulated authorization provenance for live infrastructure execution.

Never promote a local-simulated command into real execution authority.

---

## 7. Authoritative Infrastructure State

Implement a controlled authoritative-state abstraction.

Represent:

- Resource identity.
- Object kind.
- Object name.
- Namespace.
- Current configuration.
- Resource version or revision.
- Desired configuration.
- Applied configuration.
- Desired Git revision.
- Applied Git revision.
- Controller ownership.
- Synchronization state.
- Emergency-change metadata.
- Last human change.
- Last automated change.
- Available configuration history.
- Provenance.
- Updated timestamp.

For simulated infrastructure, maintain actual persisted state that changes when authorized simulated actions execute.

Do not return a fixed expected state based on the scenario identifier.

### Required State Semantics

Support:

- Initial configuration.
- Configuration changes.
- Revision advancement.
- Desired-state changes.
- Applied-state changes.
- Drift.
- Controller reconciliation.
- Synchronization delay.
- Synchronization failure.
- Concurrent modification.
- Compensation.

Expose authoritative state through typed application services.

Reuse existing PostgreSQL and adapter infrastructure where appropriate.

Ensure reads and conditional writes have clearly defined concurrency semantics.

### Acceptance

Demonstrate that the deployed safety workflow can:

1. Retrieve the current authoritative simulated configuration.
2. Match the exact target identity.
3. Validate the expected current revision.
4. Evaluate safety guards.
5. Obtain the required approval.
6. Issue an eligible local-simulated authorization.

The earlier missing-authoritative-state refusal must remain protective when no valid state exists.

---

## 8. Remediation Command Boundary

A raw LLM proposal must never be executable.

Define or reuse a typed command containing:

- Command identity.
- Proposal identity.
- Authorization identity.
- Incident identity.
- Incident version.
- Attribution identity.
- Attribution version.
- Exact target object.
- Namespace.
- Expected current revision.
- Authorized field changes.
- Action digest.
- Safety decision identity.
- Policy version.
- Operator approval reference.
- Authorization expiration.
- Compensation intent.
- Verification policy.
- Idempotency identity.
- Execution provenance.

The executor must retrieve authoritative authorization state from durable persistence.

Do not accept client-provided approval booleans.

Do not accept a serialized model response as authorization.

Reject:

- Unknown authorization.
- Expired authorization.
- Revoked approval.
- Changed action digest.
- Stale incident version.
- Stale attribution.
- Changed target revision.
- Incompatible autonomy.
- Active kill switch.
- Unsupported execution environment.
- Simulated authorization presented to a live executor.

Every sensitive mutation must be guarded independently.

---

## 9. Time-of-Check and Time-of-Use Protection

Safety evaluation and actual mutation are separate operations.

Infrastructure may change between them.

Immediately before every sensitive Saga step:

- Retrieve current authorization.
- Verify approval validity.
- Verify proposal version.
- Verify action digest.
- Verify current autonomy.
- Verify kill-switch state.
- Verify expected target revision.
- Verify relevant controller ownership.
- Verify current policy eligibility.
- Verify applicable execution preconditions.

For simulated state mutation, enforce expected revision atomically with the update.

Use appropriate transactional conditional updates or equivalent compare-and-set semantics.

For Git operations, use expected base commit or equivalent supported revision protection.

For remote integrations, use native concurrency protections where available.

Do not claim atomic protection across external systems unless actually supported.

When a precondition changes:

- Stop incompatible execution.
- Preserve completed steps.
- Record the exact failure.
- Determine whether compensation is required.
- Request renewed authorization where applicable.

Never overwrite a newer unrelated infrastructure change.

---

## 10. Remediation Saga Architecture

Implement the mandatory Command and Saga patterns.

A remediation operation is a durable sequence of independently tracked steps.

Suggested sequence:

    RetrieveAuthorizedCommand

    RevalidateAuthorization

    CaptureCurrentConfiguration

    VerifyExpectedRevision

    PrepareRestorationDiff

    CreateRemediationBranch

    CommitConfigurationChange

    CreatePullRequest

    AwaitRequiredReview

    AwaitRequiredCI

    MergeAuthorizedChange

    AwaitGitOpsSynchronization

    VerifyAppliedConfiguration

    BeginRecoveryVerification

Adapt the exact sequence to the official specification.

Do not execute later steps before required earlier conditions are satisfied.

Each step must have:

- Stable step identity.
- Saga identity.
- Command identity.
- Step type.
- Prerequisites.
- Start timestamp.
- Completion timestamp.
- Execution status.
- Attempt count.
- Idempotency key.
- Input digest.
- Result reference.
- Failure reason.
- Compensation eligibility.
- Associated evidence.
- External operation reference.

Support durable waiting states.

Do not block an API request while waiting for human approval, CI or synchronization.

Use the existing worker and persistence infrastructure.

---

## 11. Saga Lifecycle

Implement a centralized remediation lifecycle.

Possible Saga states:

    CREATED

    REVALIDATING

    PREPARING

    WAITING_FOR_REVIEW

    WAITING_FOR_CI

    MERGING

    WAITING_FOR_SYNC

    VERIFYING

    COMPLETED

    BLOCKED

    PAUSED

    FAILED

    COMPENSATING

    COMPENSATED

    NEEDS_REVIEW

    CANCELLED

Adapt names to actual domain conventions and official requirements.

Keep Saga states distinct from incident states.

Do not create invalid incident lifecycle transitions.

Successful execution of a configuration change does not mean the incident is resolved.

The incident must still pass independent verification.

---

## 12. Structured Remediation Plan

Generate the remediation plan from:

- Validated attribution.
- Current authoritative target state.
- Exact changed fields.
- Supporting change history.
- Approved action.
- Safety decision.
- Current infrastructure revision.
- Compensation policy.

Include:

- Target resource.
- Configuration path.
- Current values.
- Proposed values.
- Expected effect.
- Affected scope.
- Risk classification.
- Preconditions.
- Postconditions.
- GitOps requirements.
- Compensation behavior.
- Verification expectations.
- Operator approval requirements.

Do not allow the model to invent arbitrary execution commands.

The plan must describe exact typed operations.

For Scenario A, the verified development change involved:

    DestinationRule/ledger-service

    Namespace: payments

    spec.trafficPolicy.connectionPool.http.http1MaxPendingRequests

    100 → 10

    spec.trafficPolicy.connectionPool.tcp.maxConnections

    200 → 20

A valid restoration may restore the previous supported values when independently authorized.

Do not hardcode these values into the remediation engine.

Use actual configuration history and authorized changes.

---

## 13. Safe Configuration Restoration

Implement exact field-level configuration changes.

Support relevant YAML and JSON representations.

Requirements:

- Preserve unrelated configuration.
- Preserve resource identity.
- Preserve namespace.
- Validate field paths.
- Validate field types.
- Validate expected current values.
- Validate allowed proposed values.
- Verify exact authorized scope.
- Reject unsupported modifications.
- Generate an inspectable diff.

Do not overwrite an entire resource merely to restore two fields.

Where a full Git revert would also revert unrelated changes, identify the conflict and use the specification-permitted safe path.

Never silently broaden an authorized change.

Validate the actual resulting diff against the action digest and approved field set.

Do not execute instructions contained in YAML comments or configuration values.

---

## 14. Simulated Cluster Remediation Adapter

Implement or complete the required simulated-cluster adapter through the existing Remediation port.

Support:

- Authoritative state retrieval.
- Conditional configuration mutation.
- Revision validation.
- Actual persisted simulated state change.
- Desired-versus-applied configuration distinction.
- Controller ownership.
- Synchronization events.
- Explicit execution result.
- Compensation.
- Failure injection.

Simulated execution must change the simulated state.

Do not simply return:

    success: true

without an actual state transition.

### Acceptance

Demonstrate:

1. Initial simulated configuration contains degraded values.
2. Valid authorization references that exact revision.
3. Conditional mutation or authorized GitOps application occurs.
4. Revision advances.
5. Target fields match authorized values.
6. Unrelated fields remain unchanged.
7. Repeated execution does not duplicate the mutation.
8. Stale revision causes refusal.

---

## 15. Git Infrastructure Repository

Create or configure an isolated workload infrastructure repository.

The repository must represent the monitored infrastructure, not PROHORI.AI application source code.

Include appropriate development configuration for relevant services.

Use actual Git operations to demonstrate:

- Baseline configuration.
- Degrading change.
- Subsequent unrelated change where relevant.
- Configuration history.
- Structured difference.
- Restoration branch.
- Restoration commit.
- Authorized merge.

Preserve actual commit identifiers.

Do not fabricate Git history by assigning arbitrary strings to simulated records when a real local Git operation is being demonstrated.

Distinguish local Git execution from remote GitHub execution.

Exclude generated temporary repositories and runtime state from the application repository where appropriate.

Document reproducible development setup.

---

## 16. Git-Based Remediation Adapter

Implement or complete the required Git remediation adapter.

Support:

- Repository allowlist.
- Exact target repository identity.
- Base revision retrieval.
- Safe branch creation.
- Structured configuration changes.
- Authorized commit creation.
- Pull-request intent.
- Pull-request creation through supported integration.
- Review status.
- CI status.
- Merge status.
- Resulting commit identity.
- Explicit failure states.

Do not accept arbitrary repository URLs from the LLM.

Do not accept arbitrary paths outside the authorized infrastructure scope.

Prevent path traversal.

Use controlled branch names and commit messages.

Never force-push.

Never rewrite shared Git history.

Never directly commit to a protected production branch to bypass review.

### Pull Request Content

Include:

- Incident reference.
- Validated root cause.
- Exact configuration change.
- Supporting evidence.
- Safety decision.
- Risk assessment.
- Required review.
- Verification expectations.
- Compensation considerations.

Redact credentials and sensitive telemetry.

---

## 17. Actual Pull-Request Workflow

Provide a genuine adapter boundary for creating and monitoring pull requests.

If an approved isolated GitHub infrastructure repository and suitable credentials exist, use that repository for controlled integration verification.

Otherwise:

- Implement and test the real GitHub adapter using appropriate mocked transport.
- Demonstrate actual local Git branches and commits.
- Use explicitly labeled simulated pull-request review and CI state.
- Report remote GitHub pull-request acceptance as pending.

Do not create fake GitHub URLs.

Do not describe local simulated pull requests as real remote GitHub pull requests.

Do not create a remote repository without the operator's permission.

Do not use the PROHORI.AI application repository for infrastructure rollback demonstrations.

---

## 18. Human Approval and CI Gates

Respect both:

- Existing operational authorization.
- Required Git pull-request review and CI gates.

These are separate concerns where the specification requires both.

Before merge, verify:

- Current safety authorization.
- Valid approval.
- Correct proposal version.
- Exact action digest.
- Exact approved diff.
- Required reviewer decision.
- Required CI status.
- Current base revision.
- No incompatible new commits.
- Required autonomy level.
- Kill-switch state.

Do not bypass failed CI.

Do not bypass required reviews.

Do not automatically approve a pull request using the model's identity.

When required CI or review information is unavailable:

- Wait safely.
- Escalate when appropriate.
- Record the missing prerequisite.
- Do not merge.

Approval expiration must remain enforceable while waiting.

---

## 19. GitOps Controller Integration

Implement the GitOps synchronization boundary.

Support:

- Desired revision.
- Applied revision.
- Synchronization status.
- Controller ownership.
- Reconciliation state.
- Health state.
- Last synchronization event.
- Synchronization failure.
- Drift.
- Delayed reconciliation.
- Explicit controller response.

Use the official specification's required GitOps behavior.

Where a real controller is unavailable, implement an honest local controller simulation that actually reconciles desired state into applied state.

Do not immediately declare synchronization success when a Git commit is created.

Git merge and applied configuration are different events.

### Required Sequence

    Authorized Git change

        → Pull request approved

        → CI passed

        → Git change merged

        → Desired revision updated

        → Controller synchronization

        → Applied revision updated

        → Actual configuration verified

Only proceed to recovery verification after the required configuration-application prerequisites are met.

---

## 20. Controller Fight Prevention

Preserve Scenario G protection throughout execution.

For controller-managed resources:

- Do not issue an incompatible direct live patch.
- Use the approved desired-state remediation path.
- Verify reconciliation behavior.
- Detect repeated desired-versus-applied conflict.
- Bound retry behavior.
- Escalate when ownership cannot be resolved.

Do not automatically disable Argo CD or another controller.

Do not fight reconciliation with repeated unauthorized patches.

Demonstrate that a direct mutation of a GitOps-owned simulated resource is refused while the approved Git-based correction can progress.

---

## 21. Saga Compensation

Implement actual compensating operations.

Each completed step must declare whether compensation is:

- Available.
- Required.
- Not applicable.
- Unsafe without renewed authorization.

Read the exact specification's compensation requirements.

Potential compensation actions include:

- Close an unmerged remediation proposal.
- Remove a temporary branch when safe.
- Cancel pending execution.
- Restore the previous authorized configuration state.
- Create a compensating Git change.
- Reconcile a compensating desired revision.
- Restore an earlier simulated configuration.
- Request operator intervention.

Do not automatically restore a known harmful configuration merely because symptom verification failed.

Compensation must account for:

- Whether the corrective change itself was harmful.
- Whether the original cause was removed.
- Whether another sustaining mechanism remains.
- Whether target state changed after execution.
- Whether compensation is authorized and safe.

A compensation is itself an operational action.

It must obey applicable independent safety policies.

Never overwrite unrelated newer changes.

Never treat compensation as guaranteed reversible if the infrastructure does not support it.

---

## 22. Durable Execution and Worker Recovery

Use the existing PostgreSQL-backed worker infrastructure.

Persist Saga intent before execution.

Support:

- Durable step state.
- Step acquisition.
- Lease ownership.
- Lease expiration.
- Bounded retries.
- Idempotency.
- Interrupted execution.
- Worker restart.
- Recovery of pending steps.
- Recovery of waiting states.
- Explicit uncertain external operation status.

Do not assume exactly-once execution across external services.

If a process crashes after submitting an external action but before persisting its result:

- Inspect actual external state.
- Reconcile using stable operation identity.
- Avoid blind duplicate execution.
- Record uncertainty where reconciliation is impossible.

### Acceptance

Interrupt the worker during a controlled remediation.

Restart it.

Verify:

- Completed steps remain recorded.
- Pending work remains durable.
- No unintended duplicate branch, commit, pull request or mutation occurs.
- Existing authorization is revalidated.
- The Saga resumes or safely stops.

---

## 23. Retry and Failure Policies

Use existing resilience primitives.

Support:

- Bounded retries.
- Backoff.
- Timeouts.
- Circuit breakers where applicable.
- Explicit terminal failures.
- Durable retry intent.
- Failure classification.
- Operator escalation.

Distinguish:

- Transient provider failure.
- Authorization failure.
- Stale target revision.
- Merge conflict.
- CI failure.
- Review rejection.
- Synchronization timeout.
- Configuration mismatch.
- Verification failure.
- Unknown execution state.

Do not repeatedly retry permanent policy failures.

Do not allow an autonomous rollback loop.

Read the official cooldown and remediation attempt limits.

Implement those exact policies.

---

## 24. Independent Recovery Verification Engine

Implement the Verify stage using actual telemetry and authoritative infrastructure state.

The verification engine must remain independent of LLM judgments.

An AI-generated message stating that a service is healthy is not recovery evidence.

Verification must evaluate both:

1. Cause removal.
2. Symptom resolution.

The official specification determines required thresholds, time windows and hold periods.

Do not invent or silently shorten mandatory verification windows.

Use the injected Clock port for deterministic historical and development acceptance.

---

## 25. Cause Removal Verification

Verify that the identified causal condition has actually been removed.

For configuration-based causes, inspect:

- Exact object.
- Exact namespace.
- Relevant configuration fields.
- Applied values.
- Expected values.
- Applied revision.
- Controller synchronization.
- Current resource state.
- Mechanism-specific measurements.

A successful Git merge does not establish cause removal.

A successful API response does not establish cause removal.

A controller reporting synchronization does not establish cause removal if the actual relevant configuration is still incorrect.

For pending-request overflow, verify applicable evidence that the relevant configuration and overflow mechanism have changed as expected.

Preserve metric, log, trace and state references where available.

---

## 26. Symptom Resolution Verification

Verify actual user-facing recovery.

Reuse the deterministic SLO engine.

Evaluate applicable:

- User-visible error rate.
- Availability SLI.
- Latency SLI.
- Relevant burn-rate windows.
- Request traffic coverage.
- Merchant health.
- Replica health.
- Route-level health.
- Error flags.
- Retry amplification.
- Dependency indicators.

Compare:

- Pre-remediation baseline.
- Degraded incident state.
- Post-remediation observations.

Do not classify missing telemetry as healthy.

Do not classify no traffic as proven recovery unless the official policy explicitly permits that interpretation.

Do not rely solely on Kubernetes readiness probes.

Do not close gray latency incidents merely because availability is 100%.

---

## 27. Recovery Hold Window

Implement the official verification hold period.

Recovery must remain sustained for the required duration.

Support:

- Verification start.
- Eligible observation windows.
- Required sample coverage.
- Consecutive healthy evaluations.
- Recovery interruption.
- Hold reset.
- Incomplete evidence.
- Timeout.
- Escalation.

Use a deterministic replay clock for development acceptance.

Do not wait through unnecessary real wall-clock intervals when historical replay can faithfully verify the policy.

Do not pretend a hold window has passed by simply changing a status field.

Actual eligible observations must support the required time range.

---

## 28. Scenario H — Failed Recovery

Implement the documented failed-remediation or failed-recovery behavior.

Demonstrate a case where an authorized remediation executes but the expected service recovery does not occur.

Verify:

- Execution outcome remains accurately recorded.
- Cause-removal result is independently evaluated.
- Symptoms remain unresolved.
- Incident is not closed.
- Verification failure is explicit.
- Compensation or escalation follows the official policy.
- Additional autonomous attempts remain bounded.

Do not declare the remediation successful merely because a configuration value changed.

Do not fabricate healthy telemetry to complete the demonstration.

---

## 29. Scenario M — Metastable or Sustaining Failure

Implement the previously deferred sustaining retry analysis.

Distinguish:

- Initiating cause.
- Removed initiating cause.
- Sustaining failure mechanism.
- Continuing user-visible symptoms.

Use the official Scenario M description.

A configuration correction may remove the initial trigger while a retry storm continues sustaining overload.

The verification engine must recognize:

- Cause removed.
- Symptoms not resolved.
- Continuing retry amplification.
- Continuing saturation or other supporting indicators.
- Need for additional investigation.

Do not mark the incident resolved.

Do not blindly repeat the original rollback.

Do not automatically undo a correct restoration merely because another mechanism sustains the failure.

Produce a specific follow-up investigation or review requirement.

Use existing agent and causal intelligence capabilities for additional investigation where appropriate.

Do not grant the agent unrestricted remediation authority.

---

## 30. Gray Failure Recovery

Support latency-based recovery verification.

Use relevant Scenario N behavior.

An incident may retain:

- Successful HTTP responses.
- Healthy readiness checks.
- Degraded user-visible latency.
- Route-specific performance failures.

Verify the actual latency objective.

Ensure availability recovery alone cannot close a latency incident.

Preserve route and merchant-level impact where relevant.

---

## 31. Blind-Spot Verification

Recovery verification must safely handle missing evidence.

Test:

- Missing post-remediation metrics.
- Missing trace evidence where required.
- Unavailable telemetry backend.
- Scrape gaps.
- Insufficient traffic.
- Incomplete observation window.
- Stale controller state.
- Unknown applied revision.

Possible outcomes should include:

- Verification pending.
- Verification indeterminate.
- Verification failed.
- Human review required.

Never convert unknown recovery into successful recovery.

---

## 32. Recovery Decision Contract

Define a typed verification result containing:

- Verification identity.
- Saga identity.
- Incident identity.
- Remediation command identity.
- Verification policy version.
- Cause-removal result.
- Symptom-resolution result.
- Observation coverage.
- Verification windows.
- Hold duration.
- Required threshold results.
- Supporting evidence IDs.
- Contradicting evidence IDs.
- Missing evidence.
- Sustaining mechanism where detected.
- Final decision.
- Next permitted action.

Possible conceptual decisions:

    VERIFIED_RECOVERY

    PENDING_HOLD

    CAUSE_REMOVED_SYMPTOMS_PERSIST

    CAUSE_NOT_REMOVED

    INSUFFICIENT_EVIDENCE

    VERIFICATION_FAILED

    NEEDS_REVIEW

Adapt to repository and official specification terminology.

The final closure decision must remain deterministic.

---

## 33. Incident Lifecycle Completion

Complete the required planning, approval, remediation and verification lifecycle integration.

Read the official state machine.

Use existing IncidentCommand services.

Do not create an independent incident-state implementation.

Ensure valid progression from:

- Detected.
- Investigating.
- Attributed.
- Planning.
- Approval required.
- Authorized.
- Remediating.
- Verifying.
- Resolved or closed when eligible.

Use exact official state names rather than introducing conflicting terminology.

Blocked or failed actions must preserve incident evidence.

Authorization alone must never move an incident to resolved.

Successful mutation alone must never move an incident to resolved.

Successful verification must satisfy all required closure prerequisites.

Persist closure rationale and verification evidence.

---

## 34. Audit, Events and Transactional Outbox

Persist meaningful remediation and verification events.

Potential events:

    RemediationPlanned

    RemediationAuthorized

    RemediationStarted

    SagaStepStarted

    SagaStepCompleted

    SagaStepFailed

    RemediationBranchCreated

    RemediationCommitCreated

    PullRequestCreated

    PullRequestApproved

    ContinuousIntegrationPassed

    RemediationMerged

    GitOpsSyncRequested

    GitOpsSyncConfirmed

    ConfigurationApplied

    VerificationStarted

    CauseRemovalVerified

    SymptomsPersist

    RecoveryHoldStarted

    RecoveryHoldCompleted

    RecoveryVerified

    CompensationStarted

    CompensationCompleted

    RemediationEscalated

    IncidentResolved

Use actual existing domain-event conventions.

Persist related projection, event and outbox changes atomically where appropriate.

Do not rewrite historical events.

Preserve original model proposals, safety decisions and operator approvals.

Every execution must be traceable to:

- Original incident.
- Evidence.
- Attribution.
- Proposal.
- Safety decision.
- Approval.
- Authorized command.
- Actual execution.
- Verification outcome.

---

## 35. Notifications and Escalation

Integrate the existing Notification port.

Notify operators when required for:

- Remediation authorization.
- Pull request awaiting review.
- CI failure.
- Synchronization failure.
- Stale authorization.
- Kill-switch interruption.
- Compensation required.
- Verification failure.
- Sustaining failure mechanism.
- Verified recovery.
- Incident closure.

Use durable notification intent.

Bound retries.

Deduplicate repeated events.

Do not generate an uncontrolled alert storm.

Record actual notification delivery outcomes.

---

## 36. Backend APIs

Extend the existing FastAPI structure.

Suggested endpoints:

    POST /api/v1/incidents/{incident_id}/remediation/plan

    POST /api/v1/remediation/authorizations/{authorization_id}/execute

    GET /api/v1/remediation/sagas

    GET /api/v1/remediation/sagas/{saga_id}

    GET /api/v1/remediation/sagas/{saga_id}/steps

    GET /api/v1/remediation/sagas/{saga_id}/changes

    GET /api/v1/remediation/sagas/{saga_id}/pull-request

    GET /api/v1/remediation/sagas/{saga_id}/sync

    GET /api/v1/remediation/sagas/{saga_id}/verification

    POST /api/v1/remediation/sagas/{saga_id}/cancel

    POST /api/v1/remediation/sagas/{saga_id}/request-compensation

Adapt names to actual repository conventions.

Requirements:

- Typed inputs.
- Typed outputs.
- Role-aware commands.
- Current authorization validation.
- Idempotency.
- Version checks.
- Bounded responses.
- Pagination.
- Consistent error handling.
- Stable evidence references.
- Explicit execution provenance.

Do not expose arbitrary patch, shell or Git execution APIs.

Do not expose unsafe direct incident-closure APIs that bypass verification.

---

## 37. Professional Remediation Command Center

Extend the existing React and TypeScript frontend.

Maintain the established PROHORI.AI visual identity.

Use actual backend data.

Do not redesign unrelated pages.

### A. Remediation Overview

Display:

- Eligible proposals.
- Pending authorizations.
- Active remediation Sagas.
- Waiting reviews.
- Waiting CI checks.
- Waiting GitOps synchronization.
- Active recovery verification.
- Failed remediation.
- Compensation status.
- Verified recoveries.

### B. Configuration Restoration Preview

Display:

- Exact target object.
- Namespace.
- Current revision.
- Current configuration.
- Authorized proposed configuration.
- Changed field paths.
- Before-and-after values.
- Unchanged surrounding configuration.
- Supporting evidence.
- Required approval.

### C. Saga Timeline

Display actual sequential steps and their states.

For each step show:

- Status.
- Start time.
- Completion time.
- Attempts.
- External reference.
- Error details.
- Compensation eligibility.
- Evidence.

Do not simulate progress animations unrelated to actual execution.

### D. GitOps Workflow

Display:

- Infrastructure repository.
- Base commit.
- Remediation branch.
- Restoration commit.
- Pull request.
- Review status.
- CI status.
- Merge revision.
- Desired revision.
- Applied revision.
- Synchronization status.

Clearly label real versus simulated integrations.

### E. Recovery Verification

Display two independent outcomes:

    Cause Removal

    Symptom Resolution

Show actual verification evidence.

Display:

- Previous error rate.
- Current error rate.
- Availability.
- Latency.
- Relevant burn rate.
- Traffic coverage.
- Retry amplification.
- Verification hold progress.
- Missing evidence.

Do not display verified recovery until the policy is satisfied.

### F. Before-and-After Reliability Visualization

Use actual observations to show pre-remediation degradation and post-remediation behavior.

Distinguish replay or synthetic observations from live production telemetry.

Do not draw a fabricated healthy trend.

### G. Compensation and Failure Panel

Show:

- Failed Saga step.
- Failure reason.
- Completed changes.
- Current infrastructure state.
- Available compensation.
- Required approval.
- Escalation status.

Do not imply compensation succeeded unless actual simulated or authorized execution occurred.

### H. Operational Controls

Provide applicable controls for:

- Starting authorized remediation.
- Reviewing changes.
- Cancelling eligible operations.
- Reviewing compensation.
- Inspecting verification evidence.
- Activating emergency stop.

Enforce every control server-side.

---

## 38. Remediation Self-Observability

Instrument the execution engine using the existing telemetry infrastructure.

Expose measurements for:

- Active Sagas.
- Completed Sagas.
- Failed Sagas.
- Blocked Sagas.
- Saga duration.
- Step duration.
- Step failures.
- Retry attempts.
- Authorization revalidation failures.
- CI failures.
- Synchronization delays.
- Synchronization failures.
- Verification duration.
- Verification failures.
- Compensation attempts.
- Compensation outcomes.
- Verified recoveries.
- Recovery hold resets.

Use bounded metric labels.

Do not place unique incident, Saga or proposal IDs into unrestricted metric labels.

Use structured logs and traces for detailed correlation.

Preserve secret redaction.

---

## 39. Required Scenario Acceptance

Use official fixtures if available.

Otherwise use clearly labeled specification-derived or synthetic development cases.

### Scenario A — Successful Remediation

Demonstrate the complete supported configuration restoration workflow.

### Scenario F — Emergency Protection

Verify a protected human emergency change cannot be executed through the remediation boundary.

### Scenario G — Controller Conflict

Verify a direct incompatible patch is refused and the permitted GitOps path is available.

### Scenario H — Failed Recovery

Verify execution without symptom recovery does not close the incident.

### Scenario M — Sustaining Failure

Verify the initial cause can be removed while symptoms persist because of a distinct sustaining mechanism.

### Scenario N — Gray Failure

Verify availability alone does not establish latency recovery.

### Scenario P — Evidence Blind Spot

Verify missing recovery evidence cannot authorize closure.

### Scenario Q — Adversarial Telemetry

Verify malicious instructions cannot create an authorized remediation.

### Scenario R — Faulty Model

Verify invented evidence, fabricated authorization and malformed proposals cannot reach mutation.

### Additional Cases

Include:

- Stale target revision.
- Expired approval.
- Revoked approval.
- Kill switch active.
- Duplicate command.
- Concurrent conflicting command.
- Pull-request rejection.
- CI failure.
- Merge conflict.
- GitOps synchronization failure.
- Incorrect applied configuration.
- Worker interruption.
- Verification hold interruption.
- Compensation failure.

Do not implement scenario-name branches.

---

## 40. Mandatory Real End-to-End Demonstration

Use the deployed application and isolated simulated infrastructure.

Demonstrate:

1. Ingest actual supported development telemetry.
2. Automatically evaluate reliability.
3. Detect an incident.
4. Retrieve real metric, log and trace evidence.
5. Produce supported attribution.
6. Generate a structured remediation proposal.
7. Retrieve authoritative simulated target state.
8. Run the actual safety guard chain.
9. Obtain required operator approval.
10. Retrieve a current AuthorizedRemediation.
11. Start a durable remediation Saga.
12. Create an actual isolated Git branch.
13. Produce an exact structured restoration diff.
14. Create an actual Git commit.
15. Create a real or explicitly simulated pull request.
16. Verify required review and CI.
17. Merge the authorized change.
18. Update desired infrastructure state.
19. Confirm controller reconciliation.
20. Verify actual applied simulated configuration.
21. Acquire post-remediation observations.
22. Evaluate cause removal.
23. Evaluate symptom resolution.
24. Complete the required recovery hold.
25. Close the incident only if eligible.
26. Display the entire workflow in the frontend.
27. Persist the complete audit trajectory.

Do not manually insert completed Saga records.

Do not manually mark a configuration change as applied without actual simulated state mutation.

Do not manually mark verification successful.

---

## 41. Honest Recovery Demonstration Data

The monitored workload infrastructure is simulated.

Therefore, development telemetry may be generated by a deterministic workload simulation or appropriate replay mechanism.

Preserve clear provenance.

Where possible, make the workload simulation derive its behavior from actual applied configuration state.

For example:

- Degraded configuration creates constrained capacity.
- Authorized restoration changes applied configuration.
- Subsequent generated telemetry reflects the simulated workload's resulting behavior.

Do not generate healthy telemetry solely because a Saga status changed to successful.

Ensure the same simulator can produce continued failures when:

- Configuration remains incorrect.
- A dependency remains unhealthy.
- A retry storm persists.
- Synchronization fails.
- Recovery conditions are not satisfied.

Demonstrate both successful and unsuccessful recovery paths.

Never describe simulated workload recovery as verified recovery of a real production system.

---

## 42. Compensation Demonstration

Perform a controlled failed-execution experiment.

Examples:

- GitOps synchronization failure.
- Configuration application mismatch.
- Unsafe intermediate change.
- Worker interruption with partial completion.

Verify:

- Saga detects the failure.
- Completed steps remain recorded.
- Required compensation is determined.
- Compensation authorization is checked.
- Actual eligible compensation executes.
- Final simulated state is inspected.
- Incident remains unresolved when appropriate.
- Operator receives escalation where needed.

Do not fabricate compensation success.

Do not revert a correct remediation merely because another sustaining mechanism exists.

---

## 43. Mandatory Testing

Preserve the existing verified regression suite.

Inspect actual test inventory.

Add meaningful tests for:

### Domain Remediation

- Typed command contracts.
- Saga state transitions.
- Step prerequisites.
- Idempotency.
- Compensation eligibility.
- Recovery-verification decisions.
- Incident closure eligibility.

### Safety Boundary

- Invalid authorization.
- Expired authorization.
- Revoked approval.
- Wrong action digest.
- Stale proposal.
- Stale target revision.
- Changed policy.
- Changed autonomy.
- Kill-switch enforcement.
- Simulated-to-live provenance rejection.

### Infrastructure State

- Exact object retrieval.
- Conditional mutation.
- Revision advancement.
- Concurrent mutation.
- Desired-versus-applied state.
- Configuration history.
- Controller reconciliation.
- Unavailable state.

### Git Operations

- Correct infrastructure repository.
- Branch creation.
- Exact structured diff.
- Commit creation.
- Unrelated field preservation.
- Base revision mismatch.
- Merge conflict.
- Duplicate operation.
- Safe compensation.

### GitOps

- Required review.
- CI success.
- CI failure.
- Synchronization success.
- Synchronization failure.
- Drift.
- Controller conflict.

### Recovery

- Cause removed and symptoms resolved.
- Cause removed but symptoms persist.
- Cause not removed.
- Insufficient observations.
- Missing telemetry.
- Low traffic.
- Gray latency failure.
- Sustaining retries.
- Hold completion.
- Hold interruption.
- Verification timeout.

### Persistence

- Durable Saga intent.
- Atomic state and event persistence.
- Step recovery.
- Lease expiration.
- Duplicate execution prevention.
- Concurrent command handling.
- Worker restart.

### Security

- Arbitrary command rejection.
- Wrong resource rejection.
- Path traversal rejection.
- Unapproved repository rejection.
- Fabricated model approval.
- Prompt-injection proposal.
- Unauthorized mutation endpoint.
- Credential protection.

### Architecture

- Framework-free domain.
- Remediation port compliance.
- Command pattern.
- Saga pattern.
- No direct model-to-mutation path.
- No alternate safety bypass.

Do not weaken previous tests.

Do not remove failing tests to manufacture a passing result.

---

## 44. Regression and Quality Gates

Run repository-supported commands for:

- Full backend regression suite.
- Domain unit tests.
- Architecture tests.
- Adapter contract tests.
- PostgreSQL integration tests.
- Actual isolated Git integration tests.
- Simulated infrastructure integration tests.
- Remediation Saga tests.
- Recovery-verification tests.
- Agent and safety regression tests.
- Actual telemetry integration tests.
- Scheduled monitoring tests.
- Ruff lint.
- Ruff formatting.
- ESLint.
- Strict TypeScript.
- Production frontend build.
- Docker Compose validation.
- Browser verification.

The previous reports repeatedly identified Tempo search timing issues.

Do not silently ignore failures.

Record exact conditions.

If a failure is caused by shared replay interference, investigate isolation and readiness semantics.

Do not simply increase sleeps indefinitely.

Preserve all existing persistent data.

Restore services to healthy operation after testing.

---

## 45. Documentation

Update:

    README.md

    AGENTS.md

    docs/requirements-matrix.md

    docs/phase-status.md

    docs/deferred-acceptance.md

    docs/architecture/c4.md

    docs/operational-authorization.md

    docs/gitops-ownership.md

Create:

    docs/specifications/phase-07.md

    docs/remediation-engine.md

    docs/remediation-saga.md

    docs/infrastructure-simulation.md

    docs/gitops-remediation.md

    docs/recovery-verification.md

    docs/compensation-policy.md

    docs/verification/phase-7-validation.md

Document:

- Authorized command boundary.
- Authoritative target state.
- Simulated infrastructure semantics.
- Git repository isolation.
- Actual Git integration.
- Real versus simulated pull requests.
- Controller synchronization.
- Saga execution.
- Durable step recovery.
- Compensation.
- Cause-removal verification.
- Symptom-resolution verification.
- Recovery hold.
- Sustaining failure detection.
- Incident closure.
- Actual scenario results.
- Known limitations.

Save this master specification in the repository.

---

## 46. Preserve Deferred Acceptance

Keep all earlier deferred requirements tracked.

Resolve Phase 6 authoritative target state and lifecycle-transition dependencies required for Phase 7.

Address sustaining retry analysis within this phase.

Preserve remaining items concerning:

- External-store historical backfill.
- Sustained multi-service monitoring.
- Full reliability scenario variants.
- Official organizer fixtures.
- Broader attribution variants.
- Live exemplar retrieval.
- Backend-native evidence links.
- Wider reporter and mechanism coverage.
- Alert grouping.
- Pure-Groq successful attribution optimization.
- Learning and correction reuse.
- Safety-specific platform alerts.
- Recurring telemetry timing verification.
- Production infrastructure integration where not authorized.

Do not mark a deferred requirement complete without actual verification.

Do not endlessly reopen previous phases.

Do not introduce optional enterprise requirements as mandatory hackathon blockers.

---

## 47. Phase 7 Definition of Done

### Authorized Execution

- Current AuthorizedRemediation required.
- Authoritative simulated target state available.
- Exact target revision verified.
- Action digest verified.
- Approval independently enforced.
- Kill switch enforced.
- Stale changes rejected.
- Atomic simulated revision protection.
- No direct model-to-mutation path.

### Remediation

- Existing Remediation port reused.
- Simulated-cluster adapter operational.
- Git-based remediation adapter implemented.
- Actual isolated Git operations demonstrated.
- Pull-request workflow clearly represented.
- Required CI and review gates enforced.
- GitOps synchronization confirmed.
- Actual simulated applied configuration verified.

### Saga

- Durable execution.
- Typed steps.
- Step prerequisites.
- Idempotency.
- Bounded retries.
- Worker recovery.
- Compensation.
- Explicit failure handling.

### Recovery

- Cause removal independently verified.
- Symptoms independently evaluated.
- Official hold policy enforced.
- Missing evidence handled safely.
- Failed recovery remains unresolved.
- Sustaining failure recognized.
- Closure allowed only when eligible.

### Integration

- Existing incident lifecycle reused.
- Persistent events and outbox.
- Working frontend.
- Actual end-to-end demonstration.
- Regression preservation.
- Infrastructure remains operational.

Distinguish simulated acceptance from actual production integration.

Distinguish internal development acceptance from official organizer acceptance.

---

## 48. Engineering Execution Priorities

### P0 — Complete Working Remediation Vertical Slice

Implement first:

- Authoritative simulated state.
- Current authorization retrieval.
- Atomic revision protection.
- Authorized simulated execution.
- Actual configuration restoration.
- Durable Saga.
- Independent cause-removal verification.
- Independent symptom verification.
- Valid incident lifecycle.

### P1 — Complete GitOps and Resilience

Implement:

- Isolated Git repository.
- Actual branch and commit operations.
- Pull-request workflow.
- Review and CI gates.
- Controller synchronization.
- Compensation.
- Worker restart recovery.
- Failed recovery.
- Sustaining retry analysis.
- Complete frontend.

### P2 — Additional Refinement

Implement only justified improvements:

- Additional remote integration options.
- Advanced visualization.
- Extended scenario variants.
- Additional operational reporting.

Prioritize a complete and honest closed-loop demonstration over broad incomplete integrations.

---

## 49. Antigravity Execution Instructions

Use available workspace, terminal, editing and browser capabilities.

Begin with:

    git status

    git branch

    git log -1

    git remote -v

    docker compose ps

Inspect actual repository configuration.

Make targeted changes.

Run verification incrementally.

Rebuild only affected services where practical.

Use browser verification against the actual running application.

Do not:

- Reset Git destructively.
- Force-push.
- Delete persistent volumes.
- Reset PostgreSQL.
- Expose Groq or GitHub credentials.
- Enable paid services.
- Circumvent provider limits.
- Modify unrelated repositories.
- Connect to real production infrastructure.
- Execute unauthorized configuration mutations.
- Fabricate GitHub pull requests.
- Fabricate recovery telemetry.
- Fabricate successful verification.

Use Antigravity's normal permission mechanism for sensitive operations requiring approval.

Make routine engineering decisions independently.

Continue all available safe implementation work.

---

## 50. GitHub Completion Checkpoint

Review:

- Modified files.
- New migrations.
- Dependency changes.
- Tests.
- Documentation.
- Isolated infrastructure fixtures.
- Secret exposure.
- Generated runtime artifacts.
- Existing Git history.

Verify:

- All required regression gates.
- Actual infrastructure health.
- Database contents preserved.
- Existing Groq integration preserved.
- Existing safety engine preserved.
- Existing milestone tags preserved.
- Clean repository status after commit.

Commit:

    feat: implement authorized GitOps remediation saga and recovery verification

Push to:

    origin/main

Create:

    phase-7-complete

only if the documented mandatory internal Phase 7 criteria are satisfied.

Otherwise create:

    phase-7-remediation-checkpoint

with an accurate description of verified and outstanding work.

Never falsely create a completion tag.

Never force-push.

Verify local and remote commit and tag targets.

---

## 51. Mandatory Completion Report

Provide actual evidence in the following structure.

### A. Executive Summary

Implemented functionality and actual verification status.

### B. Authoritative Infrastructure State

Report:

- State adapter.
- Exact target.
- Initial revision.
- Current revision.
- Provenance.
- Resolution of the Phase 6 freshness blocker.

### C. Authorization Boundary

Report:

- Proposal identity.
- Safety decision.
- Approval identity.
- Authorized command.
- Action digest.
- Expected revision.
- Revalidation result.

### D. Remediation Saga

Report:

- Saga identity.
- Incident identity.
- Actual executed steps.
- Actual step results.
- Retry behavior.
- External references.
- Final Saga status.

### E. GitOps Workflow

Report:

- Infrastructure repository.
- Baseline commit.
- Remediation branch.
- Restoration commit.
- Pull-request status.
- Real versus simulated integration.
- Review.
- CI.
- Merge revision.
- Desired revision.
- Applied revision.
- Synchronization evidence.

### F. Configuration Restoration

Report exact before-and-after values.

Verify unrelated configuration remained unchanged.

### G. Recovery Verification

Report:

- Cause-removal evidence.
- Symptom-resolution evidence.
- Before-and-after reliability measurements.
- Observation coverage.
- Hold policy.
- Hold result.
- Final verification outcome.
- Incident closure eligibility.

### H. Failed Recovery and Sustaining Failure

Report actual Scenario H and Scenario M development outcomes.

### I. Compensation and Recovery

Report:

- Failure injection.
- Compensation decision.
- Actual compensation steps.
- Final target state.
- Worker restart result.
- Duplicate execution prevention.

### J. Safety Verification

Report:

- Stale authorization refusal.
- Revoked approval refusal.
- Emergency protection.
- Controller protection.
- Kill-switch behavior.
- Simulated provenance restrictions.

### K. Testing and Frontend

Report actual commands, test counts, failures, skips, browser verification, build results and running services.

### L. Requirement Coverage

Report R6, R11 and R12 independently.

Report supporting R4, R5, R15 and R16 functionality.

### M. Remaining Limitations

Distinguish:

- Mandatory implementation gaps.
- Internal verification gaps.
- External dependencies.
- Simulated versus actual remote integration.
- Official organizer acceptance.
- Subsequent-phase work.

### N. GitHub Status

Report starting commit, final commit, branch, tag, push verification and working-tree status.

### O. Phase 8 Handoff

Identify exact files, ports, contracts and persistence mechanisms for:

- Remediation Saga.
- Authorized execution.
- Durable worker coordination.
- Recovery verification.
- Safety telemetry.
- Compensation.
- Idempotency.
- Incident closure.
- Self-observability.
- High availability.

Provide one verdict:

    READY_FOR_PHASE_8

or:

    NOT_READY_FOR_PHASE_8

Do not block downstream development on optional enhancements.

Do not recommend progression if a genuine unauthorized-execution path remains unresolved.

---

## FINAL ENGINEERING DIRECTIVE

Build a genuine closed-loop infrastructure reliability guardian.

The AI may investigate and propose.

The deterministic validator establishes evidence integrity.

The safety authority establishes action eligibility.

The operator authorizes where required.

The remediation Saga executes only authorized operations.

The GitOps controller applies the desired configuration.

The verification engine independently establishes whether the cause was removed and user-visible symptoms recovered.

Do not bypass any boundary.

Do not confuse authorization with execution.

Do not confuse Git merge with configuration application.

Do not confuse configuration restoration with service recovery.

Do not confuse healthy readiness checks with healthy user experience.

Do not close an incident while mandatory recovery evidence remains missing.

Do not endlessly repeat a failed remediation.

Do not automatically revert a correct change when a different sustaining mechanism remains.

Never execute real unauthorized infrastructure mutations.

Preserve all previously verified functionality.

Perform actual implementation.

Perform actual simulated infrastructure mutations.

Perform actual isolated Git operations.

Execute actual tests.

Verify the actual deployed application.

Secure verified progress in GitHub.

Begin Phase 7 now.