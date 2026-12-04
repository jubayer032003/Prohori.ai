# Change intelligence

The domain-owned `ChangeEvent.list_changes` port accepts a typed scope and one source. Git, GitOps,
Kubernetes audit and feature flag searches each report their window, provenance, count and coverage.
Replay reads scoped independently declared source records from PostgreSQL. Live mode looks for
operator-provided local simulated exports in `fixtures/changes`, one JSON file per source
(`git.json`, `gitops.json`, `kubernetes_audit.json`, `feature_flag.json`). The envelope has an
offset-aware `start`, `end` and `records` array. Each record supplies `id`, `object` (`kind`,
`namespace`, `name`, `service`), `before`, `after` and optional `effective_at` and actor metadata.
Source coverage requires the export to span the query. A complete export may contain zero changes.
Missing or malformed exports are unavailable or partial. These ignored local exports should only
contain approved development configuration snapshots.

Git metadata distinguishes author, merger, revision and repository path. GitOps may supply controller,
bot, synchronization, drift and self-healing metadata. Audit may supply a service account, operator
and emergency reference. Flag records may supply a scoped object and actor without a commit.
Comparisons use exact kind, namespace, name and service. `fx-rates-service` and `fx-rates-cache`
remain distinct. JSON and safe YAML produce path segments for adds, removals, modifications and type
changes. YAML aliases, explicit tags and duplicate keys are rejected. Credential-like paths are
excluded from the report. Production Git, GitOps, audit and flag readers remain future work.
