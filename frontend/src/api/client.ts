import type { OperationalTrace, ReplaySession, Scenario, Service, SloConfiguration, SystemStatus, TelemetryResult, TelemetryStatus } from "../types/api";
import type { CounterEvaluation, Evaluation, Incident } from "../pages/Reliability";
import type { Investigation } from "../types/investigation";
import type { AgentControl, AgentEvent, AgentSession, AgentStatus, AgentTool } from "../types/agent";

const baseUrl = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

async function request<T>(path: string): Promise<T> {
  const response = await fetch(`${baseUrl}${path}`);
  if (!response.ok) throw new Error(`Backend returned ${response.status}`);
  return (await response.json()) as T;
}

async function post<T>(path: string, body: unknown, method = "POST", extraHeaders?: Record<string, string>): Promise<T> {
  const response = await fetch(`${baseUrl}${path}`, {
    method,
    headers: { "Content-Type": "application/json", "Idempotency-Key": crypto.randomUUID(), ...extraHeaders },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const failure: unknown = await response.json().catch(() => null);
    if (failure && typeof failure === "object" && "detail" in failure && typeof failure.detail === "string") {
      throw new Error(failure.detail);
    }
    throw new Error(`Backend returned ${response.status}`);
  }
  return (await response.json()) as T;
}

export const api = {
  platformAlertGroups: () => request<import("../pages/Platform").AlertGroups>("/api/v1/platform/alert-groups"),
  operationalTrace: (id: string) => request<OperationalTrace>(`/api/v1/platform/traces/${encodeURIComponent(id)}`),
  platformHealth: () => request<import("../pages/Platform").PlatformHealth>("/api/v1/platform/health"),
  remediationStatus: () => request<{ enabled: boolean; provenance: string }>("/api/v1/remediation/status"),
  remediationSagas: () => request<import("../types/remediation").Saga[]>("/api/v1/remediation/sagas"),
  remediationSaga: (id: string) => request<import("../types/remediation").Saga>(`/api/v1/remediation/sagas/${encodeURIComponent(id)}`),
  remediationStart: (id: string, token: string, acceleratedReplay = false) =>
    post<import("../types/remediation").Saga>(
      `/api/v1/remediation/authorizations/${encodeURIComponent(id)}/execute`,
      { accelerated_replay: acceleratedReplay },
      "POST",
      { "X-Operator-Token": token },
    ),
  remediationReview: (id: string, payload: unknown, token: string) => post<import("../types/remediation").Saga>(`/api/v1/remediation/sagas/${encodeURIComponent(id)}/review`, payload, "POST", { "X-Operator-Token": token }),
  safetyEvaluations: () => request<import("../types/safety").SafetyEvaluation[]>("/api/v1/safety/evaluations"),
  safetyHistory: (id: string) => request<import("../types/safety").SafetyEvaluation & { history: Array<{ type: string; at: string; version: number; status: string; trace_id?: string }> }>(`/api/v1/safety/evaluations/${encodeURIComponent(id)}`),
  safetyProposal: (incident: string, token: string) => post(`/api/v1/incidents/${encodeURIComponent(incident)}/remediation-proposals`, {}, "POST", { "X-Operator-Token": token }),
  safetyEvaluate: (id: string, token: string) => post(`/api/v1/remediation-proposals/${encodeURIComponent(id)}/evaluate`, {}, "POST", { "X-Operator-Token": token }),
  safetyApproval: (id: string, body: unknown, token: string) => post(`/api/v1/remediation-proposals/${encodeURIComponent(id)}/approval`, body, "POST", { "X-Operator-Token": token }),
  agentStatus: () => request<AgentStatus>("/api/v1/agent/status"),
  agentSessions: () => request<AgentSession[]>("/api/v1/agent/sessions"),
  agentTrajectory: (id: string) => request<AgentEvent[]>(`/api/v1/agent/sessions/${encodeURIComponent(id)}/trajectory`),
  agentTools: () => request<{ items: AgentTool[] }>("/api/v1/agent/tools"),
  agentStart: (id: string, token: string) => post<AgentSession>(`/api/v1/incidents/${encodeURIComponent(id)}/agent/start`, {}, "POST", { "X-Operator-Token": token }),
  agentControls: (path: "autonomy" | "kill-switch/activate" | "kill-switch/deactivate", input: unknown, token: string) =>
    post<AgentControl>(`/api/v1/agent/${path}`, input, path === "autonomy" ? "PUT" : "POST", { "X-Operator-Token": token }),
  agentReview: (id: string, input: unknown, token: string) => post<AgentSession>(`/api/v1/agent/checkpoints/${encodeURIComponent(id)}/respond`, input, "POST", { "X-Operator-Token": token }),
  agentCancel: (id: string, input: unknown, token: string) => post<AgentSession>(`/api/v1/agent/sessions/${encodeURIComponent(id)}/cancel`, input, "POST", { "X-Operator-Token": token }),
  monitoring: () => request<{
    ingestion_enabled: boolean;
    scheduled_services: string[];
    interval_seconds: number;
    allowed_lateness_seconds: number;
    ingestion: { watermark: string; last_success: string | null; error: string | null; rejected: number } | null;
    jobs: Array<{ service_id: string; scheduled_at: string; status: string; attempts: number; evaluation_id: string | null; error: string | null }>;
    notifications: Array<{ id: string; incident_id: string; severity: string; condition: string; status: string; attempts: number; delivered_at: string | null; error: string | null }>;
  }>("/api/v1/slo/monitoring"),
  evaluation: (id: string) => request<Evaluation>(`/api/v1/slo/evaluations/${encodeURIComponent(id)}`),
  reliabilityPolicy: (service: string) => request<{ overrides: Record<string, unknown>; defaults: unknown; revision: string }>(`/api/v1/slo/policies/${encodeURIComponent(service)}`),
  saveReliabilityPolicy: (service: string, body: unknown) => post<{ revision: string }>(`/api/v1/slo/policies/${encodeURIComponent(service)}`, body, "PUT"),
  evaluate: (body: unknown) => post<Evaluation>("/api/v1/slo/evaluate", body),
  counterEvaluation: ({ service, route, replay }: { service: string; route: string; replay: string }) => {
    const params = new URLSearchParams({ route });
    if (replay) params.set("replay", replay);
    return request<CounterEvaluation>(`/api/v1/slo/counters/${encodeURIComponent(service)}?${params}`);
  },
  incident: (id: string) => request<{ status: string }>(`/api/v1/incidents/${encodeURIComponent(id)}`),
  incidents: () => request<Incident[]>("/api/v1/incidents"),
  investigations: (id: string) => request<Investigation[]>(`/api/v1/incidents/${encodeURIComponent(id)}/investigations`),
  investigate: (id: string) => post<Investigation>(`/api/v1/incidents/${encodeURIComponent(id)}/investigate`, {}),
  reviewAttribution: (id: string, action: string, body: unknown, token: string) => post<Investigation>(
    `/api/v1/incidents/${encodeURIComponent(id)}/attribution/${encodeURIComponent(action)}`, body, "POST", { "X-Operator-Token": token },
  ),
  evidenceUrl: (id: string) => `${baseUrl}/api/v1/evidence/${encodeURIComponent(id)}`,
  incidentUrl: (id: string) => `${baseUrl}/api/v1/incidents/${encodeURIComponent(id)}`,
  status: () => request<SystemStatus>("/api/v1/system/status"),
  services: () => request<Service[]>("/api/v1/services"),
  slo: () => request<SloConfiguration>("/api/v1/config/slo"),
  telemetryStatus: () => request<TelemetryStatus>("/api/v1/telemetry/status"),
  telemetry: (signal: "metrics" | "logs" | "traces", serviceId: string) => request<TelemetryResult>(`/api/v1/telemetry/${signal}?service_id=${encodeURIComponent(serviceId)}&minutes=15`),
  scenarios: () => request<Scenario[]>("/api/v1/scenarios"),
  replays: () => request<ReplaySession[]>("/api/v1/replay"),
  replay: (scenarioId: string) => post<ReplaySession>("/api/v1/replay", { scenario_id: scenarioId }),
  scenarioLabCatalog: () => request<import("../types/scenario").ScenarioCatalogItem[]>("/api/v1/scenario-lab/catalog"),
  scenarioLabReadiness: () => request<import("../types/scenario").ScenarioReadiness>("/api/v1/scenario-lab/readiness"),
  scenarioLabRuns: () => request<import("../types/scenario").ScenarioRunSummary[]>("/api/v1/scenario-lab/runs"),
  scenarioLabRun: (runId: string) => request<import("../types/scenario").ScenarioRunDetail>(`/api/v1/scenario-lab/runs/${encodeURIComponent(runId)}`),
  scenarioLabLaunch: (scenarioId: string, reasoningMode: "deterministic" | "live_ai", token: string) =>
    post<import("../types/scenario").ScenarioRunDetail>(
      "/api/v1/scenario-lab/runs",
      { scenario_id: scenarioId, reasoning_mode: reasoningMode },
      "POST",
      { "X-Operator-Token": token },
    ),
  learningCorrections: () => request<import("../types/learning").CorrectionRecord[]>("/api/v1/learning/corrections"),
  learningSummary: () => request<import("../types/learning").CalibrationSummary>("/api/v1/learning/summary"),
};
