# ADR 002: Shared Persistence, Event Sourcing and Transactional Outbox

- Status: Proposed for Phase 5

Decide transaction ownership, aggregate replay/version checks, projection recovery, outbox leasing and external-effect deduplication when the first incident command is implemented. Phase 1 reserves relational/event/outbox structures but does not claim exactly-once execution.
