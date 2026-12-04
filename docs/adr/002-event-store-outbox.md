# ADR 002: Shared Persistence, Event Sourcing and Transactional Outbox

- Status: Accepted (implemented and verified across API replicas and worker)
- Date: 2026-12-05

## Decision

All durable state (`incidents`, `investigations`, `agent_sessions`, `safety_evaluations`, `remediation_sagas`, `operational_knowledge`, `learning_retrievals`, `learning_evaluations`, `event_store`, `outbox`) resides in a shared PostgreSQL 17 database (`prohori-db`). Aggregate transitions append immutable records to `event_store` and atomically enqueue side-effect intents (including operator notifications) in `outbox` inside the same database transaction. Workers lease work via `FOR UPDATE SKIP LOCKED` and enforce idempotency keys (`conflict` -> HTTP `409`). External delivery is documented and implemented as at-least-once with deduplication receipts (`LocalInbox`, optional allowlisted `WebhookNotificationAdapter`), never claiming impossible exactly-once external side effects.
