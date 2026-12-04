# Remediation Saga

The simulator resolves a persisted proposal ID to `AuthorizedRemediation`. It requires the
current Phase 6 decision, exact digest, confirmed attribution and matching applied revision.
The independent simulated review follows the operational approval. The worker recomputes the
exact diff for its deterministic CI check before staging desired state. A separate step performs
controller synchronization. Every step posts an event and outbox record in the same PostgreSQL
transaction. The worker resumes from the last committed state after restart.

The default simulator is disabled. An enabled simulation uses one Saga per safety proposal.
An idempotent retry returns that Saga. A changed revision, missing authority or emergency stop
blocks the next mutation. The state machine records application separately from SLO verification
and human closure. A blocked Saga and its applied history remain inspectable.
