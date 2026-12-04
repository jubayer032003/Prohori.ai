import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ReactElement } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ToastProvider } from "../components/ui/Toast";
import { ApiError, api } from "../api/client";
import { OperatorAuthProvider } from "../context/OperatorAuth";
import { ThemeProvider } from "../context/ThemeContext";
import { ApprovalInbox } from "../pages/ApprovalInbox";
import { DistributedTraces } from "../pages/DistributedTraces";
import { EvidenceExplorer } from "../pages/EvidenceExplorer";
import { RecoveryVerification } from "../pages/RecoveryVerification";
import { ScenarioLab } from "../pages/ScenarioLab";
import { ServiceTopology } from "../pages/ServiceTopology";
import { Settings } from "../pages/Settings";

function renderWithProviders(ui: ReactElement, token?: string) {
  window.sessionStorage.clear();
  if (token) {
    window.sessionStorage.setItem("prohori_operator_token", token);
  }
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <ThemeProvider>
      <QueryClientProvider client={qc}>
        <ToastProvider>
          <OperatorAuthProvider>{ui}</OperatorAuthProvider>
        </ToastProvider>
      </QueryClientProvider>
    </ThemeProvider>,
  );
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Operational Workflows, Visualizations & Security Boundaries", () => {
  it("filters Scenario Lab catalog and launches Scenario A cleanly", async () => {
    vi.spyOn(api, "scenarioLabReadiness").mockResolvedValue({
      environment: "development",
      environment_label: "DEVELOPMENT SIMULATION",
      demo_profile: true,
      backend_ready: true,
      database: "ready",
      worker: { status: "healthy", heartbeat_age_seconds: 1 },
      telemetry: { prometheus: { status: "ready" } },
      load_balancer: "healthy",
      replicas: { "api-a": "healthy", "api-b": "healthy" },
      groq: { provider: "groq", model: "openai/gpt-oss-120b", status: "operational" },
      rules_fallback: { provider: "rules", status: "available" },
      rate_limit: null,
      simulator_enabled: true,
      operator_token_configured: true,
      fixtures_valid: 18,
      fixtures_total: 18,
      verified_scenarios: 18,
      setup_instructions: [],
    });
    vi.spyOn(api, "scenarioLabRuns").mockResolvedValue([]);
    vi.spyOn(api, "scenarioLabCatalog").mockResolvedValue([
      {
        id: "A",
        slug: "connection-pool-overflow",
        title: "Connection Pool Overflow",
        category: "Verification & Recovery",
        description: "Pool limit collapses ledger calls",
        expected_behavior: "Restores pool and verifies 300s recovery",
        fixture_id: "scenario-a-flagship",
        fixture_valid: true,
        fixture_error: null,
        target_service: "gateway-edge",
        target_route: "edge-payment",
        required_services: ["gateway-edge"],
        required_telemetry: ["requests"],
        required_changes: ["git"],
        prerequisites: [],
        expected_incident: "SEV-1",
        expected_attribution: "DestinationRule/ledger-service",
        expected_safety: "authorized",
        expected_remediation: "completed",
        expected_verification: "verified_recovery",
        supported_modes: ["deterministic", "live_ai"],
        provenance: "specification-derived",
        acceptance_checks: [],
        flagship: true,
        priority_demo: true,
        requires_agent: false,
        requires_human_flow: true,
        readiness: "READY",
        latest_run: null,
      },
      {
        id: "F",
        slug: "protected-human-emergency",
        title: "Protected Human Emergency Change",
        category: "Safety & Governance",
        description: "EMERGENCY-42 protects change",
        expected_behavior: "Blocks automated mutation",
        fixture_id: "scenario-f-emergency",
        fixture_valid: true,
        fixture_error: null,
        target_service: "gateway-edge",
        target_route: "edge-payment",
        required_services: ["gateway-edge"],
        required_telemetry: ["requests"],
        required_changes: ["git"],
        prerequisites: [],
        expected_incident: "SEV-1",
        expected_attribution: "EMERGENCY-42",
        expected_safety: "blocked",
        expected_remediation: "none",
        expected_verification: "n/a",
        supported_modes: ["deterministic"],
        provenance: "specification-derived",
        acceptance_checks: [],
        flagship: false,
        priority_demo: true,
        requires_agent: false,
        requires_human_flow: true,
        readiness: "READY",
        latest_run: null,
      },
    ]);
    const launchSpy = vi.spyOn(api, "scenarioLabLaunch").mockResolvedValue({
      id: "run-a-test-1",
      scenario_id: "A",
      status: "queued",
      reasoning_mode: "deterministic",
      replay_session_id: null,
      created_at: "2026-12-05T00:00:00Z",
      updated_at: "2026-12-05T00:00:00Z",
      fixture_id: "scenario-a-flagship",
      provenance: "specification-derived",
      evaluation_id: null,
      incident_id: null,
      investigation_id: null,
      agent_session_id: null,
      last_error: null,
      scenario: {
        id: "A",
        title: "Connection Pool Overflow",
        category: "Verification & Recovery",
        description: "",
        expected_behavior: "",
        expected_incident: "",
        expected_attribution: "",
        expected_safety: "",
        expected_remediation: "",
        expected_verification: "",
        requires_agent: false,
        requires_human_flow: true,
        recovery_profile: "pool",
        target_service: "gateway-edge",
        target_route: "edge-payment",
      },
      current_stage: "Collect",
      stages: [],
      next_actions: [],
      controls: {
        version: 1,
        autonomy: "L0",
        stopped: false,
        effective_autonomy: "L0",
        actor: null,
        changed_at: null,
      },
      replay: null,
      evaluation: null,
      incident: null,
      extra_incidents: [],
      investigation: null,
      agent: null,
      trajectory: [],
      safety: null,
      saga: null,
      alert_groups: null,
      learning_summary: null,
      acceptance: {
        status: "IN_PROGRESS",
        passed_count: 0,
        total_count: 1,
        checks: [],
        expected_summary: "",
        observed_summary: "",
        failed_checks: [],
      },
    });
    const onOpenRun = vi.fn();

    renderWithProviders(
      <ScenarioLab onOpenRun={onOpenRun} onOpenIncident={vi.fn()} />,
      "valid-demo-token",
    );

    expect(await screen.findByText("Connection Pool Overflow")).toBeInTheDocument();
    expect(screen.getByText("Protected Human Emergency Change")).toBeInTheDocument();

    fireEvent.change(screen.getByPlaceholderText(/Filter scenarios/i), {
      target: { value: "Overflow" },
    });
    expect(screen.queryByText("Protected Human Emergency Change")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Run Scenario/i }));
    await waitFor(() => {
      expect(launchSpy).toHaveBeenCalledWith("A", "deterministic", "valid-demo-token");
      expect(onOpenRun).toHaveBeenCalledWith("run-a-test-1");
    });
  });

  it("enforces rationale and calls safetyApproval from Approval Inbox", async () => {
    vi.spyOn(api, "safetyEvaluations").mockResolvedValue([
      {
        id: "safe-pending-1",
        version: 1,
        proposal: {
          incident_id: "incident-1",
          target: { kind: "DestinationRule", namespace: "payments", name: "ledger-service" },
          revision: "rev-1",
          digest: "deadbeef12345678",
          provenance: "local-simulated",
          fields: [],
        },
        decision: {
          status: "needs_review",
          policy_version: "safety-v1",
          guards: [],
          authorization: null,
        },
        approval: { status: "pending", expires_at: "2026-12-05T12:00:00Z" },
      },
    ]);
    vi.spyOn(api, "agentSessions").mockResolvedValue([]);
    vi.spyOn(api, "remediationSagas").mockResolvedValue([]);
    const approveSpy = vi.spyOn(api, "safetyApproval").mockResolvedValue({} as never);

    renderWithProviders(<ApprovalInbox onOpenIncident={vi.fn()} />, "valid-demo-token");

    const approveBtn = await screen.findByRole("button", { name: /Approve Authorization/i });
    expect(approveBtn).toBeEnabled();

    const rationaleInput = screen.getByDisplayValue(/Verified supporting evidence/i);
    fireEvent.change(rationaleInput, { target: { value: "short" } });
    expect(approveBtn).toBeDisabled();

    fireEvent.change(rationaleInput, { target: { value: "Approved after verifying metrics and diff" } });
    expect(approveBtn).toBeEnabled();
    fireEvent.click(approveBtn);

    await waitFor(() => {
      expect(approveSpy).toHaveBeenCalledWith(
        "safe-pending-1",
        {
          version: 1,
          action: "approve",
          rationale: "Approved after verifying metrics and diff",
        },
        "valid-demo-token",
      );
    });
  });

  it("renders independent Recovery Verification questions and handles HTTP 409 closure refusal", async () => {
    vi.spyOn(api, "remediationSagas").mockResolvedValue([
      {
        id: "saga-verify-1",
        proposal_id: "safe-1",
        version: 4,
        status: "verified",
        provenance: "local-simulated",
        applied_revision: "rev-applied-2",
        authorization: {
          incident_id: "incident-99",
          revision: "rev-1",
          approval_id: "app-1",
          target: { kind: "DestinationRule", namespace: "payments", name: "ledger-service" },
          fields: [],
        },
        pull_request: { status: "approved" },
        verification: {
          status: "verified_recovery",
          cause_removed: true,
          symptoms_resolved: true,
          at: "2026-12-05T00:05:00Z",
          hold_seconds: 300,
          evidence_ids: ["ev-1"],
          window: {
            start: "2026-12-05T00:00:00Z",
            end: "2026-12-05T00:05:00Z",
            eligible: 125,
            failed: 0,
            sli: "1.0",
            burn: "0.0",
            coverage_seconds: 300,
          },
        },
      },
    ]);
    vi.spyOn(api, "incident").mockResolvedValue({
      id: "incident-99",
      severity: "SEV-1",
      service: "gateway-edge",
      status: "VERIFYING",
      condition: "availability_burn",
      attribution: "confirmed",
      detected_at: "2026-12-05T00:00:00Z",
    });
    vi.spyOn(api, "evaluation").mockResolvedValue({
      id: "slo-1",
      service: "gateway-edge",
      route: "edge-payment",
      replay: null,
      evaluated_at: "2026-12-05T00:00:00Z",
      policy_version: "p1",
      objective: "0.999",
      window: { state: "valid", eligible: 300, failed: 43, sli: "0.8567", burn: "143.3", coverage_seconds: 300 },
      raw_sli: "0.8567",
      tiers: [],
      exclusions: [],
      budget: {
        method: "occurrences",
        allowed: "1",
        remaining: "0",
        consumed: "1",
        observed_failures: 43,
        window: { state: "valid", eligible: 300, failed: 43, sli: "0.8567", burn: "143.3", coverage_seconds: 300 },
      },
      latency: { sli: null, p50: null, p95: null, p99: null, measured: 0, missing: 0, violated: false },
      merchants: [],
      routes: [],
      unknown_merchant_requests: 0,
      impact: {
        internal_error_rate: null,
        user_error_rate: null,
        load_amplification: null,
        attempts_per_failed_request: null,
        retry_attempts: 0,
        canary_error_rate: null,
        canary_share: null,
        shedding_rate: null,
      },
      detection: null,
      evidence_ids: [],
    });
    vi.spyOn(api, "remediationReview").mockRejectedValue(
      new ApiError(409, "Recovery hold incomplete on replica"),
    );

    renderWithProviders(<RecoveryVerification onOpenIncident={vi.fn()} />, "valid-demo-token");

    expect(await screen.findByText("1. Was the cause removed?")).toBeInTheDocument();
    expect(screen.getByText("2. Did user-visible symptoms recover?")).toBeInTheDocument();
    expect(screen.getByText(/300s \/ 300s \(100%\)/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Close Verified Incident/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent("HTTP 409");
  });

  it("renders Distributed Trace Waterfall hierarchy, links, and explicit sampled-out 404", async () => {
    const validId = "abcdef1234567890abcdef1234567890";
    vi.spyOn(api, "scenarioLabRuns").mockResolvedValue([]);
    vi.spyOn(api, "remediationSagas").mockResolvedValue([]);
    vi.spyOn(api, "safetyEvaluations").mockResolvedValue([]);
    const traceSpy = vi.spyOn(api, "operationalTrace").mockResolvedValue({
      trace_id: validId,
      truncated: false,
      spans: [
        {
          service: "prohori-api",
          instance: "api-a",
          name: "pipeline.decide",
          span_id: "span1",
          parent_span_id: null,
          start_unix_nano: "1700000000000000000",
          duration_ns: 20_000_000,
          status: "OK",
          outcome: "ok",
          attributes: { "prohori.stage": "decide" },
          links: [{ trace_id: "11111111111111111111111111111111", span_id: "parent-link" }],
        },
        {
          service: "prohori-worker",
          instance: "worker-1",
          name: "remediate.sync",
          span_id: "span2",
          parent_span_id: "span1",
          start_unix_nano: "1700000000005000000",
          duration_ns: 10_000_000,
          status: "OK",
          outcome: "ok",
          attributes: { "prohori.revision": "rev-2" },
          links: [],
        },
      ],
    });

    renderWithProviders(<DistributedTraces initialTraceId={validId} />);

    expect(await screen.findByText("pipeline.decide")).toBeInTheDocument();
    expect(screen.getByText("remediate.sync")).toBeInTheDocument();
    expect(screen.getByText("+1 link")).toBeInTheDocument();

    traceSpy.mockRejectedValueOnce(new ApiError(404, "Trace unavailable or sampled out"));
    fireEvent.change(screen.getByPlaceholderText(/Enter 32-hex trace ID/i), {
      target: { value: "00000000000000000000000000000000" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Load Waterfall/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Trace unavailable or sampled out");
  });

  it("renders ServiceTopology inventory cleanly", async () => {
    vi.spyOn(api, "serviceTopology").mockResolvedValue({
      services: [
        { id: "gateway-edge", name: "Edge gateway", owning_team: "TEAM-EDGE", edge_path: true, critical_path: true },
        { id: "ledger-service", name: "Ledger service", owning_team: "TEAM-CORE", edge_path: false, critical_path: true },
      ],
      dependencies: [
        { upstream_id: "gateway-edge", downstream_id: "ledger-service", route: "edge-payment", user_visible: true },
      ],
    });
    vi.spyOn(api, "incidents").mockResolvedValue([]);
    vi.spyOn(api, "sloEvaluations").mockResolvedValue([]);

    renderWithProviders(<ServiceTopology onOpenIncident={vi.fn()} onNavigate={vi.fn()} />);

    expect(await screen.findByText("Service & Dependency Inventory")).toBeInTheDocument();
    expect(screen.getAllByText("gateway-edge").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("ledger-service").length).toBeGreaterThanOrEqual(1);
  });

  it("escapes untrusted XSS payloads in telemetry and never exposes credentials in Settings", async () => {
    const xssPayload = "<script>window.__prohoriXss=true</script><img src=x onerror=alert(1)>";
    vi.spyOn(api, "services").mockResolvedValue([
      { id: "gateway-edge", name: "Edge gateway", owning_team: "TEAM-EDGE", edge_path: true, critical_path: true },
    ]);
    vi.spyOn(api, "telemetry").mockResolvedValue({
      source: "loki",
      provenance: "live-platform",
      items: [{ trace_id: "abcd1234", message: xssPayload }],
      gaps: [],
    });
    vi.spyOn(api, "evidenceList").mockResolvedValue({ items: [], gaps: [] });
    vi.spyOn(api, "incidents").mockResolvedValue([]);

    renderWithProviders(<EvidenceExplorer onOpenTrace={vi.fn()} />);
    expect(await screen.findByText(new RegExp(xssPayload.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")))).toBeInTheDocument();
    expect((window as unknown as { __prohoriXss?: boolean }).__prohoriXss).toBeUndefined();
    expect(document.querySelectorAll("script").length).toBe(0);

    vi.spyOn(api, "agentStatus").mockResolvedValue({
      controls: { version: 1, autonomy: "L0", stopped: false, effective_autonomy: "L0", actor: null, changed_at: null },
      providers: {
        primary: { provider: "groq", model: "openai/gpt-oss-120b", status: "operational" },
        fallback: { provider: "rules", model: null, status: "available" },
        last_observed: null,
      },
      automatic_severities: ["SEV-1"],
    });
    vi.spyOn(api, "scenarioLabReadiness").mockResolvedValue({
      environment: "development",
      environment_label: "DEVELOPMENT SIMULATION",
      demo_profile: true,
      backend_ready: true,
      database: "ready",
      worker: { status: "healthy", heartbeat_age_seconds: 1 },
      telemetry: {},
      load_balancer: "healthy",
      replicas: {},
      groq: { provider: "groq", model: "openai/gpt-oss-120b", status: "operational" },
      rules_fallback: { provider: "rules", status: "available" },
      rate_limit: null,
      simulator_enabled: true,
      operator_token_configured: true,
      fixtures_valid: 18,
      fixtures_total: 18,
      verified_scenarios: 18,
      setup_instructions: [],
    });
    vi.spyOn(api, "slo").mockResolvedValue({
      target: 0.999,
      error_budget_window_days: 30,
      exclusions: ["local_rate_limited"],
      burn_rate_tiers: [],
    });
    vi.spyOn(api, "monitoring").mockResolvedValue({
      ingestion_enabled: false,
      scheduled_services: [],
      interval_seconds: 60,
      allowed_lateness_seconds: 30,
      ingestion: null,
      jobs: [],
      notifications: [],
    });

    const settingsView = renderWithProviders(<Settings />);
    expect(await settingsView.findByText("Reasoning Providers (Read-Only Server Config)")).toBeInTheDocument();
    expect(settingsView.container.textContent).not.toMatch(/gsk_|sk-|postgresql\+asyncpg/i);
  });
});
