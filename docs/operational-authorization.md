# Operational authorization

The authenticated operator opens a restoration proposal from a confirmed attribution. The command
API accepts the version, idempotency key and rationale. The server binds approval to the immutable
action digest and its expiration. `L2` and `L3` still require named human approval for this Git
restoration path. Revalidate through `POST /api/v1/remediation-proposals/{id}/evaluate`. A kill switch
or control epoch change invalidates the earlier authorization, including after release. Changed
target revisions supersede approval. Revocations and expirations preserve the preceding decisions.

An optional `agent_session_id` links an approved restoration recommendation to the operator's
request. The session must have completed, match the incident, investigation and confirmed candidate,
and carry a human-approved restoration checkpoint. This checkpoint is a proposal review. The
authority derives the exact fields again and requires separate operational approval.

`AuthorizedRemediation` is the Phase 7 handoff. The future executor must retrieve current authority
by proposal ID, reject simulated provenance for live execution and enforce the expected revision as
an atomic precondition with the mutation. The console's saved decision is historical. Phase 6
does not advance the incident to `EXECUTING` or write to infrastructure.

The Phase 7 development Saga executes only `postgres-simulated` provenance. It revalidates the
command inside the transaction that locks and updates the target. [Remediation Saga](remediation-saga.md)
