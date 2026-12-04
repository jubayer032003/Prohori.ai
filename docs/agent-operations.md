# Agent operations

Upgrade Alembic to `20261204_0007`, then run the backend, worker and frontend. Open **AI Agent**,
enter the private demo operator token, select a detected incident and start an investigation.
One agent session is attached to the initial persisted investigation. Set
`PROHORI_AGENT_AUTO_SEVERITIES=["SEV-1"]` to queue qualifying operator-notifiable live incidents.
Leave that list empty for manual starts. New sessions use persisted autonomy, initially L0 by default.

Session history shows model-call reservations, validated arguments, results, evidence references and
refusals. `GET /metrics` includes agent session counts and aggregate reservations, failures, review
timeouts and duration totals. The records use no per-incident Prometheus labels. The agent panel
shows provider configuration and the latest observed call. Provider selection and credentials are
configured server-side.

At a checkpoint, review or reject the proposal, select a supported attribution correction, or ask
for more evidence. Reviews are versioned and authenticated. Agent approval records the agent
proposal disposition. The existing attribution console owns incident lifecycle confirmation.
Emergency stop pauses a claimed session at the next checked boundary. Explicit retry after a paused
or exhausted session and material-evidence reinvestigation remain follow-up work.
