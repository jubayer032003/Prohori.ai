# Worker resilience

One worker owns scheduling, acquisition, analysis and dispatch. Scheduled evaluations
are keyed by service and time and use a 90-second database lease with an ownership token
on completion. Retries are bounded. The ingestion cursor advances in the same transaction
as its observations. Agent budgets, leases and uncertain reservations remain durable.
The Saga uses row locks and a single authorization-bound identity. Replay keeps a durable
checkpoint and one worker dispatcher.

Notification intents are written atomically with their event. Notification delivery uses a
database lock, bounded retries and a terminal failed state. The local inbox uses the
event ID as a primary key, so retry after a receipt commit does not create a second
local notification. External delivery would be at-least-once with consumer deduplication.
The metrics count dispatchable notification rows separately from other historical outbox
rows. Pending rows without a notification intent are not included in dispatch backlog.
