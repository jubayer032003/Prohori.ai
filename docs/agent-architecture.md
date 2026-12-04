# Bounded investigation architecture

`domain/agent.py` contains framework-free decision, tool, budget and operator types. The existing
`Reasoning` port returns one next tool request. `application/agent/runtime.py` wraps an immutable
persisted Phase 4 investigation in a bounded context. The provider receives the incident and prior
tool results, then chooses the next call. The Phase 4 worker acquires evidence and the agent's
tools retrieve scoped records, change diffs, correlations and candidate validation from its snapshot.

The agent worker claims one reasoning step at a time. The database commits a lease and persists
model and tool reservations before invocation. Recovery can repeat calls within the remaining
budget. Tool reads have no external write effects. PostgreSQL events and outbox entries preserve
results, scope, control decisions and review history. `agent_sessions` is the current projection.

The default session places a maximum of 16 steps, model calls and tool calls over 180 seconds.
Per-tool and duplicate limits, request timeouts and bounded context/results cap work. The input
budget charges UTF-8 request bytes plus an envelope allowance. Output budget reserves the maximum
tokens requested per call and tracks provider-reported tokens separately. Reservations survive a
lost worker. Checkpoint expiry uses its own clock and escalates the session.
