# Phase 7 development verification

## Authorization and target state

The isolated PostgreSQL run used a DestinationRule in the payments namespace with name and service
agent-fixture-f7ee91772d7348938104a2fcb84579d9. The target export freshness blocker is resolved
for this simulation by reading the exact target and applied revision during authorization and
each simulated mutation. The provenance is postgres-simulated. Controller-native authority
remains deferred.

| Evidence | Recorded value |
|---|---|
| Incident | incident-eabc5b2fa55a4ac0b34f2d4cb678fe53 |
| Safety proposal | safe-c7a80525a6ca4a91a9934c7a186202ed |
| Approval | approve-7da76280d19846b984a01969eb4cb156 |
| Command digest | fdd782347a6b058b00dc7fb11abbcfad49956f95d2f074d856975953f57ba9fb |
| Saga | saga-e8ccc80dd9a545cebbf61878f17fc5db |
| Expected applied revision | initial |
| Final desired and applied revision | d0b7825b097f32ccba12e34cf6e2240a4a2f5274dda50689458e2759864b5205 |

These IDs came from a disposable regression fixture. Each repeat uses new incident and Saga IDs.
The command restored spec.trafficPolicy.connectionPool.tcp.maxConnections from 2 to 20.
The sibling value "unrelated" stayed "retain". The persisted approval by the development
operator permitted execution. A separate review command approved the simulated diff.
The API rejected an unauthenticated submission and a caller-supplied approval field. Concurrent
submissions converged on one Saga. Simulated CI passed, desired revision advanced first, and
a fresh coordinator resumed at sync and applied the matching revision.

## GitOps and compensation

The Git contract test created an isolated bare repository, an actual baseline and a restoration
commit on a protected local review ref. It verified the commit parent and exact changed path,
preserved unrelated content and refused a stale base. The sampled test used base 392bf5d5214f29aadcf49ca0b1db441443c6f3d4, review ref refs/heads/prohori-review/aaaaaaaaaaaaaaaaaaaaaaaa and restoration commit ef287e19661f7b2c3a95ae121fdb6c872c05b2fe. The service's simulated review, CI and
merge use PostgreSQL and have no external PR reference. Remote PR and GitOps acceptance
remain open. The Git contract repository and the Saga are separate test boundaries.

An injected controller failure restored the Saga's staged desired state to the original applied
configuration and cleared its ownership. Emergency stop refused sync. A concurrent revision
change blocked compensation and preserved the newer target revision and existing applied
configuration. Failures kept their audit outcomes.

## Recovery and human closure

The recovered case recorded 120 eligible requests with zero failures and 25 ms latency over
60 seconds of complete synthetic development coverage from 21:22:19 to 21:23:19 BST. The
deployment default hold is 300 seconds. Separate baseline acceptance remains open. The 30-day
budget stayed incomplete and retained unknown remaining values. Exact applied configuration and
the SLO hold independently passed. A human closure command moved the incident from verifying
to resolved. An early closure was refused.

- The Scenario H-related missing-evidence case stayed in verification during the retry window,
  then escalated. Full safe-alternative and scenario variants remain open.
- The Scenario M-related development case observed 120 failed requests with retries. The
  configuration restoration held, symptoms persisted, and recorded retries triggered the
  sustaining-failure marker. Independent saturation and retry causality evidence remain open.
- The Scenario N-related latency case stayed open despite 100% availability.
- Active mechanism evidence and granular merchant and replica recovery remain deferred.

## Interrupted run recovery

The six live tests excluded from the first Phase 7 regression were enabled in a subsequent
146-test run. The recovered result is 146 passed with no skipped or failed tests. Phase 7.1
continued with the [deployed simulator demonstration](phase-7.1-validation.md).

## Acceptance status

R5, R6, R11 and R12 have development evidence and remain partial overall. The development
simulator is disabled by default. Live infrastructure changes, remote PR execution, full
scenario acceptance, native change control, and official fixtures remain open in the
[deferred acceptance register](../deferred-acceptance.md). The existing telemetry, investigation
and safety contracts remain the inputs for downstream observability work.
