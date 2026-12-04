# Safety engine

The operational safety authority resolves a confirmed Phase 4 attribution and validates its
linked evidence and exact change. The narrow v1 allowlist covers restoration of the verified prior
TCP connection and HTTP pending-request caps on an exact DestinationRule. It independently reads
the target revision, current values, actor history, ownership, reconciliation, sync window and
scope. Missing or malformed authority data prevents issuance. The [`safety-v1` policy](safety-policies.md)
preserves the official guard order. Each review is separate from attribution confirmation.

For development, `PROHORI_SAFETY_ENABLE_SIMULATED_STATE=true` enables a local export at
`fixtures/changes/safety-state.json`. The JSON array contains exact `target`, `revision`, dot-path
`fields`, offset-aware `observed_at` and `changed_at`, verified `actor_type`, explicit `emergency`,
`owner`, `source`, `drift`, `reconciling`, `sync_allowed` and `scope`. Optional `emergency_record`
and `change_message` carry protection details. Any authorization from this reader carries
`local-simulated` provenance. A production deployment needs an independent, trusted state reader.
