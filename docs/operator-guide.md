# PROHORI.AI Operator Guide

## 1. Initial Session Setup

1. Launch the stack (`scripts/start-demo.ps1` for isolated demonstration profile, or default Compose stack for read-only/live monitoring).
2. Read the ephemeral development operator token from `tmp/demo/operator-token` (do not share or commit).
3. Click **Locked / Operator** in the top header bar (or open **Settings**) and unlock your browser session.
4. Use **Ctrl+K / Cmd+K** at any time to jump directly to pages, incidents, services, scenarios, agent sessions, or paste a 32-hex distributed trace ID.

## 2. Investigating & Resolving an Incident

1. **Triage (`#overview`, `#incidents`, `#topology`)**:
   - Inspect **Active Incidents** or open **Service Topology** to see impacted downstream dependencies (`gateway-edge -> payments-api -> ledger-service`).
   - Click **Open Workspace** on an incident to enter `#incidents/{incident_id}`.
2. **Evidence & Root Cause (`Overview` / `Evidence` / `Root Cause` tabs)**:
   - Inspect linked Prometheus metrics, Loki logs, Tempo traces, and 4-source change coverage (`git`, `gitops`, `kubernetes_audit`, `feature_flag`).
   - Compare causal candidates side-by-side via `ConfigDiffViewer` (`Unified` / `Side-by-side`). Confirm valid attributions or record a candidate correction (persisting advisory `R14` Learn history).
3. **Safety Governance (`Safety` tab / `#safety` / `#approvals`)**:
   - Verify global autonomy level in **Settings** (`L0` Observe, `L2` Act with approval).
   - Run **Evaluate Safety** to inspect all 13 ordered deterministic guards (`human_recency`, `emergency`, `self_heal_ownership`, `sync_window`, `idempotency`, `blast_radius`, `autonomy`, `approval`).
   - Approve eligible proposals with a rationale (>= 8 chars) from the Incident Workspace, Safety page, or centralized **Approval Inbox**.
4. **Remediation & Recovery Verification (`Remediation` / `Verification` tabs)**:
   - Execute authorized remediation (clearly marked `local-simulated` in demo mode).
   - Review the simulated PR & CI state, then monitor the **Recovery Verification** hold showing two independent checks: *Was the cause removed?* and *Did user-visible symptoms recover?*
   - Close only after backend verification marks the Saga `verified`. Premature or invalid closure attempts accurately return `HTTP 409`.
5. **Emergency Stop**: Click **Emergency Stop** in the top bar -> confirm in the modal dialog -> effective autonomy locks to `L0` across both API replicas and the worker. Click **Release Stop** after mitigation.
