# Phase 9 Master Specification — Ultimate Edition Console & Scenario Lab

**Product:** PROHORI.AI — *Observe. Reason. Protect.* (*Autonomous Infrastructure Reliability Guardian*)
**Source of Truth:** `F:\CHA-BAGAN_OPS_AI_Cleaned.pdf` (Part II Sections 17–21 supersede conflicting Part I text).

## 1. Mission & Scope

Deliver a commercial-grade, high-density operational intelligence console built on top of the verified Phase 1–8.1 hexagonal backend, dual HA API replicas, HAProxy load balancer, PostgreSQL store, OpenTelemetry Collector/Prometheus/Loki/Tempo observability stack, Groq Cloud (`openai/gpt-oss-120b`) + rules fallback reasoning engines, independent 13-guard safety authority, remediation Saga, recovery verification, and Scenarios A–R development suite.

## 2. Core Functional Pillars

1. **Application Shell & Brand Identity**:
   - Original protective-shield + signal-pulse SVG mark (`ProhoriLogo.tsx`, `public/favicon.svg`), wordmark/symbol/sidebar variants.
   - Collapsible 4-group sidebar (`WORKSPACE`, `INTELLIGENCE`, `OPERATIONS`, `SYSTEM`) covering 17 routes plus deep links (`#incidents/{id}`, `#scenario-lab/run/{runId}`, `#traces/{traceId}`), responsive mobile drawer, and persistent preferences.
   - Header featuring breadcrumbs, environment provenance (`DEVELOPMENT SIMULATION`), `Ctrl+K` Command Palette (`CommandPalette.tsx`), polling freshness indicator, active AI provider, effective autonomy (`L0–L3`), pending approvals badge, header Operator Token session popover, Dark/Light theme switcher (`ThemeContext.tsx`), and confirmation-guarded Emergency Stop.
   - Dark (`#0B1018` canvas, `#101722` surface, `#2DD4BF` brand) and Light semantic CSS token architecture using locally bundled `@fontsource-variable/inter` and `@fontsource-variable/jetbrains-mono` (zero external font dependencies).

2. **Flagship Workspaces**:
   - **Overview Command Center**: Real availability/incident/budget/replica KPIs, 8-stage pipeline status rail, Recharts SLI trend (`connectNulls={false}`), 8-service health matrix, active incidents, recent runs, audit log, and `Launch Scenario Lab` CTA.
   - **Scenario Lab (A–R) & Run Detail**: Centralized pure-domain registry (`domain/scenarios.py`), `specification-derived` fixtures, independent acceptance evaluator, `Deterministic` and `Live AI (Groq)` execution modes, 8-stage timeline, guided next-action cockpit, and acceptance assertions.
   - **Incident Inbox & Unified Incident Workspace**: Filterable inbox (`localStorage`-persisted preferences) drilling into an 8-tab single-incident workspace (`Overview`, `Evidence`, `Root Cause`, `AI Investigation`, `Safety`, `Remediation`, `Verification`, `Audit Timeline`).
   - **Interactive Service Topology**: Directed catalog dependency graph (`@xyflow/react`) fed by `GET /api/v1/services/topology`, live incident overlays, search, zoom/pan/fit-view, and Service Detail Drawer.
   - **Reliability Intelligence**: Recharts SLI and Burn Rate charts, 4-tier evaluation, exclusion counterfactuals, merchant/route/replica impact, searchable replay selector, and policy overrides editor.
   - **Intelligence & Operations Workspaces**: Evidence Explorer (Metrics/Logs/Traces/Changes + XSS-safe drawer), AI & Causal Investigations (ConfigDiffViewer + review), Agent Observatory (provider vs estimated vs reserved tokens, trajectory steps, tool registry), Distributed Trace Waterfall (`GET /api/v1/platform/traces/{identity}`), Safety & Governance (13-guard chain), centralized Approval Inbox, Remediation Command Center, Recovery Verification (separate Cause Removal vs Symptom Resolution + 300s hold), Platform Health, Audit History (`GET /api/v1/platform/audit-events`), Learning & Calibration (`R14` advisory slice), and Settings.

## 3. Non-Negotiable Constraints Preserved

- Framework-free domain core (`prohori.domain.*` imports stdlib/domain only).
- Zero hardcoded scenario outcomes; all A–R fixtures carry explicit `provenance: "specification-derived"`.
- Untrusted telemetry/logs/PR text rendered strictly escaped; zero private chain-of-thought or API secrets exposed.
- Default `compose.yaml` + `infrastructure/compose.ha.yaml` keeps remediation simulator disabled and global autonomy `L0`.
- All human approvals, idempotency keys, and backend 409/503 enforcement remain strictly authoritative server-side.
