# ADR 004: GitOps-safe Remediation and Controller Conflict Avoidance

- Status: Accepted (implemented in isolated simulator, local Git preview, and remote GitHub PR contract adapter)
- Date: 2026-12-05

## Decision

Remediation proposals are restricted to an explicit allowlist (`restore_prior_fields` on `DestinationRule` connection-pool TCP/HTTP fields) and must pass all 13 deterministic safety guards (`domain/safety/authorization.py`), including `self_heal_ownership`, `emergency`, `human_recency`, `sync_window`, `idempotency`, `blast_radius`, `autonomy` (`L2`/`L3`), and named operator approval. Sagas bind `action_digest`, `control_version`, `incident_version`, and target `revision`, revalidating under target lock before desired staging and applied sync, followed by independent 300-second recovery verification (`cause_removed` separate from `symptoms_resolved`). Local bare Git review refs (`IsolatedGitPreview`) and allowlisted GitHub PR orchestration (`GitHubPullRequestAdapter`, explicitly forbidding `jubayer032003/Prohori.ai`) never force-push or bypass branch protection. Live cluster/Argo CD credentials remain isolated and external (`DEFER-010`, `DEFER-016`).
