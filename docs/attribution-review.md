# Attribution review

A supported proposal stays pending until review. A development operator can confirm it, select an
eligible alternative as a correction, reject it, or request more evidence through the console and
attribution API. Set `PROHORI_INVESTIGATION_DEMO_TOKEN` to a private value of at least 20 characters
in the local environment. The API binds its value to the `demo-operator` identity and `operator`
role in development. This is a local demonstration identity.

Review requires the current investigation version, a rationale and an idempotency key. A dry run
checks eligibility without writing. A stale concurrent decision is rejected. The original proposal
and ranking remain in the investigation while the operator's actor, role, action, candidate,
rationale and time are appended. A confirmed or corrected decision enters `ATTRIBUTED` through the
existing lifecycle guard. Rejection and evidence requests enter `NEEDS_REVIEW`. An evidence request
records an audit checkpoint. A separate re-investigation cycle and Phase 10 correction reuse remain open.
