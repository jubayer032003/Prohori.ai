# Phase 4 validation

Phase 4 remains partial. The development investigation and review workflow is available. Full
advanced scenario and organizer acceptance require follow-up work.
The [Phase 3 deferred acceptance register](../deferred-acceptance.md) remains open.

## Supported replay and competing changes

`replay-5059b15f4a504f4aa0154afd339521a4` ingested development telemetry through OTLP and recorded
evaluation `slo-8ef7d8a7573be1e3925b01e34cb746a5`. Investigation
`inv-8ec3b13d6fb64df1bdec6ebf2afc0b98` for incident
`incident-a0b4036acf12481ba39112345a0cc652` proposed `DestinationRule/ledger-service` in `payments`.
An older local Git revision, `demo-pool-revision`, reduced
`spec.trafficPolicy.connectionPool.http.http1MaxPendingRequests` from 100 to 10 and
`spec.trafficPolicy.connectionPool.tcp.maxConnections` from 200 to 20. Pending-request overflow
was supported by metric `ev-ef5d9e3b7c3ddb4d6cf958a4`, source-side UO/503 log
`ev-091fbc60b0287697f3419c54` and caller trace `ev-2074a672e07324f339c96ffe`.
The configuration values and telemetry were specification-derived development inputs. Attribution
read the replay-scoped evidence in PostgreSQL. The newer `demo-app-rollout` was discovered in the
GitOps history. Its deployment field and identity had no mechanism-compatible evidence.

Git and GitOps each returned one record. Kubernetes audit and feature flags each returned a
successful empty result. All four histories were fixture-backed. Repeated initiation returned
the same investigation ID. An authorized development review confirmed the proposal at version 4
and the incident moved to `ATTRIBUTED`. A request without credentials returned 403, dry run left
the version unchanged, duplicate submission produced one review and a stale version returned 409.

## Live telemetry and simulated change exports

An OTLP development injection produced 120 eligible failed requests for `payments-api` on
`ledger-write`. Observe persisted SEV-1 availability burn in evaluation
`slo-591531c82a4a083c0fd1a598e37eb7d6` and incident
`incident-d20697637e2349b4858488ff7ba82c0a`. The evaluation was requested through the SLO API. The
worker claimed `inv-9024a89d0b2f487d816cbd640e80603c` and queried all three live stores. Its supported
proposal cited Prometheus `prometheus-8b95ff5c01a0355440a74356f24b9af0`, Loki
`loki-1cbed3323bb0dbf2c491c0d181ad0e19` and Tempo `tempo-4241b4838e5cae334fa57bf4567271dd`.
The proxy log recorded source-side `503/UO`, the caller span matched its trace ID and the pending
overflow metric matched its request identity. The scoped change exports supplied one Git record,
one GitOps record, an empty Kubernetes audit export and an empty feature-flag export. The older
`live-demo-pool-5b682da270f012e7` changed `DestinationRule/ledger-service` in `payments`, reducing
`http1MaxPendingRequests` from 100 to 10 and `maxConnections` from 200 to 20. The newer app rollout
lacked a compatible field and exact causal identity. The authorized development review confirmed the
proposal at version 4 and repeated initiation returned the same investigation ID.

## Blind spot

Investigation `inv-b4378cf5b5824ce98ae53b0f1332070a` for incident
`incident-43fb2573f0554c07b7ce544824effa97` retained two metrics and one log. Git history was
unavailable and the trace query was empty. The engine withheld the exact attribution and asked
for a linked caller CLIENT span for the exact upstream. An operator request for more evidence
was recorded while the incident stayed in `NEEDS_REVIEW`.

## Controlled outage and console

With the existing Tempo container stopped, a read-only repeat of the live investigation returned
its scoped Prometheus metric and Loki log, reported Tempo unavailable and withheld a proposal in
10.83 seconds. After restarting the same container, the repeat retrieved all three signals in
2.37 seconds. The original investigation and review were left intact. The temporary local change
exports had already been removed, so the recovery probe verified restored telemetry coverage.

Microsoft Edge rendered the live investigation's proposal, change, coverage and operator review.
It also rendered the blind-spot investigation's gaps, question and review panel. The smoke tests
ran against the Compose frontend after rebuilding the image.

## Regression and hygiene

- Full backend run with `TEST_DATABASE_URL`, `TELEMETRY_INTEGRATION=1`, `MONITORING_HISTORY=1`
  and `MONITORING_INTEGRATION=1` passed 73 tests with zero failures or skips. This included the
  previously existing scheduled detection and notification regression.
- A focused suite of 16 architecture, causal-policy, Tempo contract and PostgreSQL concurrency
  tests passed after the final routing and review-gate changes. It covered lease recovery, stale
  worker completion, concurrent review, confirmation, correction, rejection and event/outbox writes.
- Ruff lint and format checks, ESLint, strict TypeScript, the production Vite build and Compose
  configuration passed. An index-wide credential-pattern scan found no candidates.

## Verification boundaries

The unit fixture cases exercise A/I/J evidence patterns and distinguish a runtime flag change (K)
and a dependency pool fault (L). The named development replay exercises explicit abstention (P).
The earlier E replica-impact and N latency SLI verification remains Phase 3 coverage. Expanded
attribution variants, M sustaining behavior, O grouping and the organizer pack remain open.

Alembic advanced the running stack from `20261204_0005` to `20261204_0006`. A separate empty local
verification database also migrated to head. The existing Phase 1 migration dynamically reads the
Phase 1 model metadata. Replay and investigation metadata are isolated from that base so clean
installation creates their tables at the intended revisions without editing applied migrations.
