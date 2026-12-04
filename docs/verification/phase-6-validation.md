# Phase 6 validation

Phase 6 is partial. The authority only issues a typed development command for exact Git-backed
restoration of supported DestinationRule connection-pool fields. It takes confirmed attribution
and the existing evidence validation result as inputs. Phase 7 must verify live target authority
and enforce the revision atomically before applying a mutation.

## Development acceptance

The focused 27-test safety and agent suite passed against an isolated migrated PostgreSQL database.
It checked ordered guards, exact identity, recency and emergency metadata, current revision and
values, incompatible controller state, action scope, the kill switch and required operator review.
The PostgreSQL scenarios used a persisted incident and Phase 4 confirmation, then a development
target export. They verified authorized command issuance, duplicate proposal handling, revocation,
blocked emergency restoration, controller conflict, stale authorization, emergency stop,
approval expiry and transactional event/outbox recording.

The running stack evaluated `safe-f374f9e4427141d0a0af40efcff048e7` for confirmed incident
`incident-d20697637e2349b4858488ff7ba82c0a`. The action retained the existing Loki, Prometheus and
Tempo evidence IDs, but no authoritative target snapshot was configured, so the decision blocked
and recorded an indeterminate freshness guard. An unauthenticated submit returned 403. Repeating
the request with the same key returned the same proposal. Edge rendered the deployed guard
results and audit timeline. The running stack and a clean isolated database both migrated to
`20261204_0008`.

The 126-test backend regression sweep used PostgreSQL and omitted six opt-in runtime tests. A
later focused architecture, API, domain and PostgreSQL run passed 34 cases, including the Phase 6
uncertain provider reservation test. A separate test then passed for the approved agent
recommendation handoff. Ruff lint and format checks, ESLint, strict TypeScript, Vite, Compose
configuration and Python 3.12 application imports passed. The index credential-pattern scan
found no matches.

The all-options sweep passed 131 tests with one failure. The existing three-signal test did not
retrieve a Tempo trace within its 15-second search window. Scheduled monitoring and the other
live regressions passed in that run.
All three targeted live telemetry and reliability replay tests passed after the final rollout.

The agent regression covered fault responses and prompt injection. Phase 5.1 recorded 12,164 and
13,636 reported tokens for runs configured with a nominal 12,000-token target. The previous gate
stopped only after observing usage and could dispatch one request beyond the remaining allowance.
Phase 6 reserves estimated input and maximum completion before dispatch, reconciles actual usage
and retains reservations after uncertain calls. The estimate is not the provider tokenizer, so an
already submitted call may still report an overage. That response stops the session before any
requested tool is authorized.

## Acceptance still open

Controller-native target verification, full action and risk coverage, automatic submission of
agent recommendations, incident planning/approval lifecycle integration, and authority-specific alerting and
metrics remain open. Operational review reuses the development identity. The present deployment
keeps live execution absent. Official organizer acceptance and the [existing deferrals](../deferred-acceptance.md)
remain tracked.
