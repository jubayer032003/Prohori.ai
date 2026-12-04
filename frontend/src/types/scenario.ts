import type { AgentControl, AgentEvent, AgentSession } from "./agent";
import type { CalibrationSummary, LearningAdvisory } from "./learning";
import type { Investigation } from "./investigation";
import type { Saga } from "./remediation";
import type { SafetyEvaluation } from "./safety";
import type { AlertGroups } from "../pages/Platform";
import type { Evaluation } from "../pages/Reliability";

export type ReasoningMode = "deterministic" | "live_ai";

export interface AcceptanceCheck {
  name: string;
  passed: boolean;
  detail: string;
}

export interface ScenarioAcceptance {
  status: "PASS" | "FAIL" | "IN_PROGRESS";
  passed_count: number;
  total_count: number;
  checks: AcceptanceCheck[];
  expected_summary: string;
  observed_summary: string;
  failed_checks: string[];
}

export interface ScenarioRunSummary {
  id: string;
  scenario_id: string;
  status: string;
  reasoning_mode: ReasoningMode;
  replay_session_id: string | null;
  created_at: string;
  updated_at: string;
  fixture_id: string;
  provenance: string;
  evaluation_id: string | null;
  incident_id: string | null;
  investigation_id: string | null;
  agent_session_id: string | null;
  last_error: string | null;
  clock_mode?: string;
  acceptance?: ScenarioAcceptance;
}

export interface ScenarioCatalogItem {
  id: string;
  slug: string;
  title: string;
  category: string;
  description: string;
  expected_behavior: string;
  fixture_id: string;
  fixture_valid: boolean;
  fixture_error: string | null;
  target_service: string;
  target_route: string | null;
  required_services: string[];
  required_telemetry: string[];
  required_changes: string[];
  prerequisites: string[];
  expected_incident: string;
  expected_attribution: string;
  expected_safety: string;
  expected_remediation: string;
  expected_verification: string;
  supported_modes: ReasoningMode[];
  provenance: string;
  acceptance_checks: string[];
  flagship: boolean;
  priority_demo: boolean;
  requires_agent: boolean;
  requires_human_flow: boolean;
  readiness: "READY" | "PARTIAL" | "UNAVAILABLE" | "RUNNING" | "COMPLETED" | "FAILED";
  latest_run: ScenarioRunSummary | null;
}

export interface ScenarioReadiness {
  environment: string;
  environment_label: string;
  demo_profile: boolean;
  backend_ready: boolean;
  database: string;
  worker: { status: string; heartbeat_age_seconds: number | null };
  telemetry: Record<string, { status: string }>;
  load_balancer: string;
  replicas: Record<string, string>;
  groq: { provider: string; model: string | null; status: string; host?: string | null };
  rules_fallback: { provider: string; status: string };
  rate_limit: {
    rpm: { used: number; limit: number };
    tpm: { used: number; limit: number };
    rpd: { used: number; limit: number };
    throttled: boolean;
  } | null;
  simulator_enabled: boolean;
  operator_token_configured: boolean;
  fixtures_valid: number;
  fixtures_total: number;
  verified_scenarios: number;
  setup_instructions: string[];
}

export interface ScenarioStage {
  name: string;
  state: "Pending" | "Running" | "Completed" | "Blocked" | "Needs Review" | "Not Applicable" | "Failed";
}

export interface ScenarioRunDetail extends ScenarioRunSummary {
  scenario: {
    id: string;
    title: string;
    category: string;
    description: string;
    expected_behavior: string;
    expected_incident: string;
    expected_attribution: string;
    expected_safety: string;
    expected_remediation: string;
    expected_verification: string;
    requires_agent: boolean;
    requires_human_flow: boolean;
    recovery_profile: string | null;
    target_service: string;
    target_route: string | null;
  };
  current_stage: string;
  stages: ScenarioStage[];
  next_actions: string[];
  controls: AgentControl;
  replay: {
    id: string;
    status: string;
    checkpoint: number;
    emitted_count: number;
    last_error: string | null;
    trace_id?: string | null;
  } | null;
  evaluation: Evaluation | null;
  incident: {
    id: string;
    status: string;
    severity: string;
    service: string;
    route: string | null;
    condition: string;
    attribution: string;
    detected_at: string;
    impact: Record<string, unknown>;
  } | null;
  extra_incidents: Array<{
    id: string;
    status: string;
    severity: string;
    service: string;
    route: string | null;
    condition: string;
  }>;
  investigation: (Investigation & {
    learning?: { advisories: LearningAdvisory[]; retrieved_count: number; policy: string };
  }) | null;
  agent: AgentSession | null;
  trajectory: AgentEvent[];
  safety: SafetyEvaluation | null;
  saga: (Saga & { verification_clock?: string; applied_at?: string }) | null;
  alert_groups: AlertGroups | null;
  learning_summary: CalibrationSummary | null;
  acceptance: ScenarioAcceptance;
}
