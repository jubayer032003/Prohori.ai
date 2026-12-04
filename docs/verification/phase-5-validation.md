# Phase 5 validation

Phase 5 is partial. The provider-specific path uses one OpenAI structured function call per step.
The environment supplies neither a live API key nor a model selection. OpenAI transport tests use
mocked HTTP responses, including a multi-turn PostgreSQL runtime test in which the next request
uses evidence returned by the preceding tool.

## Safety and durable execution

The PostgreSQL tests exercised a supported attribution, duplicate enqueue, concurrent control and
review checks, stale version refusal, idempotent approval, worker lease recovery and checkpoint
expiry. On lease recovery the previous model reservation still consumed its budget. In the active
kill-switch test the operator stopped the agent during its model call, immediately read effective
L0 and observed a paused agent with one charged model call and zero tool calls.

The synthetic Q log contained untrusted instructions and a credential-like sentinel. The model
received the instruction text in the evidence data message. The sentinel was redacted and an
unauthorized request was refused and persisted. Synthetic R profiles exercised invalid JSON,
unknown tools, excessive result size, an invented evidence ID and a duplicate call. Provider
unavailability and timeout activated the rules provider within the same session budget.

## Running-stack demonstration

The Compose worker used the rules provider on replay incident
`incident-a0b4036acf12481ba39112345a0cc652`. Session `agent-01a82debd48a4f598762c3eb973f509a`
read scoped metrics, logs, traces and change history. It ranked the candidates and validated a
pending-request overflow proposal for `DestinationRule/ledger-service` in `payments`. The proposal
cited metric `ev-ef5d9e3b7c3ddb4d6cf958a4`, log `ev-091fbc60b0287697f3419c54` and caller span
`ev-2074a672e07324f339c96ffe`. The exact pending-request and connection changes were 100 to 10
and 200 to 20. The competitor lacked compatible evidence. The operator approved checkpoint
`check-9cec6fd39a3c43168db5476554283a72`, and repeated approval produced the same result.

The supported run used seven steps, seven rules turns, seven tool calls and zero rejections over
about 14 seconds. It charged 126,792 input units and reserved 4,200 output tokens. Rules turns
report no provider token usage. The default limits were 16 steps and calls, 180 seconds, three calls
per tool, and one identical call per scope. Autonomy was restored to L0 after the demonstration.

Session `agent-193bbfa71ab64e9da174da5597138923` read the blind-spot investigation and abstained
after seven turns. A separate live-evidence session `agent-d0e07b50fc284d73baa36db2bc6ce8f4`
validated the Phase 4 proposal, then stopped on a duplicate call after context truncation. Its
history remains intact. The corrected context retained the validated candidate, and a read-only
recheck of that archived context selected `propose_attribution` as the next call.

Microsoft Edge confirmed the deployed console displayed both sessions, including the execution
budgets, tool history, the approved human checkpoint and the blind-spot abstention. Prometheus
metrics exposed aggregate agent calls and state counts without session labels.

## Engineering checks

Migration `20261204_0007` applied incrementally to the running local database and to an isolated
database from an empty schema. Docker import checks verified the Python 3.12 API and worker after
correcting an eager-annotation name collision missed by local Python 3.14 tests. Ruff, ESLint,
strict TypeScript, Vite production build and Compose validation passed. The repository index
credential-pattern scan found no matches.

The initial all-options regression run passed 98 tests and had one failure when the existing Tempo
search returned zero traces within its 15-second retry window. The 23-test post-redeploy run passed,
including the exact Tempo replay test, the two prior reliability replay tests and the agent tests.
The 29-test architecture, tool gateway, provider and PostgreSQL agent suite also passed.
The final sweep passed 99 tests. The scheduled monitoring test was selected out of that sweep
because it had already passed in the all-options run and injects live traffic into a shared window.

Agent checkpoint approval records the proposal disposition. The Phase 4 attribution review is
the incident lifecycle authority. Later work covers credentialed-provider acceptance, live
request-driven evidence refresh, reinvestigation on changed evidence, durable resume after a
request for more evidence, end-to-end agent span instrumentation, and the full Phase 6 safety
chain. The [deferred acceptance register](../deferred-acceptance.md) preserves Phase 3 and 4 gates.
