# Infrastructure simulation

Enable `PROHORI_REMEDIATION_SIMULATOR_ENABLED=true` in the development API and worker only.
Run Alembic `20261204_0009` first. The simulator stores exact target identity, applied and desired
configuration, revisions and verified timestamps in PostgreSQL. Review and CI stage desired
configuration. Reconciliation conditionally advances the applied revision and preserves
unrelated fields. State writes lock the same target row observed by the safety authority.

The fixture `fixtures/remediation/workload.json` contains a specification-derived degraded target.
Use a separate isolated Git repository and commit that JSON as `workload.json`. Wrap the file
as `{ "target": { "kind": "DestinationRule", "namespace": "payments", "name": "ledger-service",
"service": "ledger-service" }, "configuration": <workload object> }`. Import the snapshot with
`python -m prohori.worker.simulator_seed SNAPSHOT --revision COMMIT --changed-at OFFSET_TIMESTAMP`.
Use the actual infrastructure commit and recorded effective time. The loader creates the target
once. Later imports do not overwrite simulator state.
