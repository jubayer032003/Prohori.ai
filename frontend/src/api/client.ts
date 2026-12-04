import type {
  OperationalTrace,
  ReplaySession,
  Scenario,
  Service,
  SloConfiguration,
  SystemStatus,
  TelemetryResult,
  TelemetryStatus,
} from "../types/api";
import type { AgentControl, AgentEvent, AgentSession, AgentStatus, AgentTool } from "../types/agent";
import type { Investigation } from "../types/investigation";
import type {
  CalibrationSummary,
  CorrectionRecord,
  KnowledgeDetail,
  LearningEvaluation,
  LearningMetrics,
  LearningRetrieval,
  OperationalKnowledge,
  PostIncidentReview,
} from "../types/learning";
import type {
  AlertGroups,
  AuditEvent,
  CounterEvaluation,
  Evaluation,
  EvidenceDetail,
  EvidenceSummary,
  Incident,
  MonitoringStatus,
  PlatformHealth,
  SafetyPolicy,
  ServiceTopology,
} from "../types/models";
import type { Saga } from "../types/remediation";
import type { SafetyEvaluation } from "../types/safety";
import type {
  ReasoningMode,
  ScenarioCatalogItem,
  ScenarioReadiness,
  ScenarioRunDetail,
  ScenarioRunSummary,
} from "../types/scenario";

const baseUrl = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  status: number;
  detail: string;
  isConflict: boolean;
  isUnavailable: boolean;
  isUnauthorized: boolean;
  isNetwork: boolean;

  constructor(status: number, detail: string, isNetwork = false) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
    this.isConflict = status === 409;
    this.isUnavailable = status === 502 || status === 503 || status === 504;
    this.isUnauthorized = status === 401 || status === 403;
    this.isNetwork = isNetwork;
  }
}

async function parseFailure(response: Response): Promise<string> {
  const failure: unknown = await response.json().catch(() => null);
  if (failure && typeof failure === "object" && "detail" in failure) {
    const detail = (failure as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (detail && typeof detail === "object") return JSON.stringify(detail);
  }
  return `Backend returned HTTP ${response.status}`;
}

async function request<T>(path: string, signal?: AbortSignal): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${baseUrl}${path}`, { signal });
  } catch (err) {
    throw new ApiError(0, err instanceof Error ? err.message : "Network request failed", true);
  }
  if (!response.ok) {
    throw new ApiError(response.status, await parseFailure(response));
  }
  return (await response.json()) as T;
}

async function post<T>(
  path: string,
  body: unknown,
  method = "POST",
  extraHeaders?: Record<string, string>,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${baseUrl}${path}`, {
      method,
      headers: {
        "Content-Type": "application/json",
        "Idempotency-Key": crypto.randomUUID(),
        ...extraHeaders,
      },
      body: JSON.stringify(body),
    });
  } catch (err) {
    throw new ApiError(0, err instanceof Error ? err.message : "Network request failed", true);
  }
  if (!response.ok) {
    throw new ApiError(response.status, await parseFailure(response));
  }
  return (await response.json()) as T;
}

export const api = {
  baseUrl,
  platformAlertGroups: () => request<AlertGroups>("/api/v1/platform/alert-groups"),
  operationalTrace: (id: string) =>
    request<OperationalTrace>(`/api/v1/platform/traces/${encodeURIComponent(id)}`),
  platformHealth: () => request<PlatformHealth>("/api/v1/platform/health"),
  auditEvents: (params?: { limit?: number; aggregate_id?: string; event_type?: string }) => {
    const sp = new URLSearchParams();
    if (params?.limit) sp.set("limit", String(params.limit));
    if (params?.aggregate_id) sp.set("aggregate_id", params.aggregate_id);
    if (params?.event_type) sp.set("event_type", params.event_type);
    const qs = sp.toString();
    return request<{ items: AuditEvent[] }>(`/api/v1/platform/audit-events${qs ? `?${qs}` : ""}`);
  },
  serviceTopology: () => request<ServiceTopology>("/api/v1/services/topology"),
  services: () => request<Service[]>("/api/v1/services"),
  remediationStatus: () =>
    request<{ enabled: boolean; provenance: string }>("/api/v1/remediation/status"),
  remediationSagas: () => request<Saga[]>("/api/v1/remediation/sagas"),
  remediationSaga: (id: string) =>
    request<Saga>(`/api/v1/remediation/sagas/${encodeURIComponent(id)}`),
  remediationStart: (id: string, token: string, acceleratedReplay = false) =>
    post<Saga>(
      `/api/v1/remediation/authorizations/${encodeURIComponent(id)}/execute`,
      { accelerated_replay: acceleratedReplay },
      "POST",
      { "X-Operator-Token": token },
    ),
  remediationReview: (id: string, payload: unknown, token: string) =>
    post<Saga>(`/api/v1/remediation/sagas/${encodeURIComponent(id)}/review`, payload, "POST", {
      "X-Operator-Token": token,
    }),
  safetyPolicies: () => request<SafetyPolicy>("/api/v1/safety/policies"),
  safetyEvaluations: () => request<SafetyEvaluation[]>("/api/v1/safety/evaluations"),
  safetyHistory: (id: string) =>
    request<
      SafetyEvaluation & {
        history: Array<{ type: string; at: string; version: number; status: string; trace_id?: string }>;
      }
    >(`/api/v1/safety/evaluations/${encodeURIComponent(id)}`),
  safetyProposal: (incident: string, token: string) =>
    post<SafetyEvaluation>(
      `/api/v1/incidents/${encodeURIComponent(incident)}/remediation-proposals`,
      {},
      "POST",
      { "X-Operator-Token": token },
    ),
  safetyEvaluate: (id: string, token: string) =>
    post<SafetyEvaluation>(
      `/api/v1/remediation-proposals/${encodeURIComponent(id)}/evaluate`,
      {},
      "POST",
      { "X-Operator-Token": token },
    ),
  safetyApproval: (id: string, body: unknown, token: string) =>
    post<SafetyEvaluation>(
      `/api/v1/remediation-proposals/${encodeURIComponent(id)}/approval`,
      body,
      "POST",
      { "X-Operator-Token": token },
    ),
  agentStatus: () => request<AgentStatus>("/api/v1/agent/status"),
  agentProviders: () => request<AgentStatus["providers"]>("/api/v1/agent/providers"),
  agentSessions: () => request<AgentSession[]>("/api/v1/agent/sessions"),
  agentTrajectory: (id: string) =>
    request<AgentEvent[]>(`/api/v1/agent/sessions/${encodeURIComponent(id)}/trajectory`),
  agentTools: () => request<{ items: AgentTool[] }>("/api/v1/agent/tools"),
  agentStart: (id: string, token: string) =>
    post<AgentSession>(`/api/v1/incidents/${encodeURIComponent(id)}/agent/start`, {}, "POST", {
      "X-Operator-Token": token,
    }),
  agentControls: (
    path: "autonomy" | "kill-switch/activate" | "kill-switch/deactivate",
    input: unknown,
    token: string,
  ) =>
    post<AgentControl>(`/api/v1/agent/${path}`, input, path === "autonomy" ? "PUT" : "POST", {
      "X-Operator-Token": token,
    }),
  agentReview: (id: string, input: unknown, token: string) =>
    post<AgentSession>(`/api/v1/agent/checkpoints/${encodeURIComponent(id)}/respond`, input, "POST", {
      "X-Operator-Token": token,
    }),
  agentCancel: (id: string, input: unknown, token: string) =>
    post<AgentSession>(`/api/v1/agent/sessions/${encodeURIComponent(id)}/cancel`, input, "POST", {
      "X-Operator-Token": token,
    }),
  monitoring: () => request<MonitoringStatus>("/api/v1/slo/monitoring"),
  sloEvaluations: (limit = 30) =>
    request<
      Array<{
        id: string;
        service: string;
        evaluated_at: string;
        policy_version: string;
        incident_id: string | null;
        window: Evaluation["window"];
      }>
    >(`/api/v1/slo/evaluations?limit=${limit}`),
  evaluation: (id: string) => request<Evaluation>(`/api/v1/slo/evaluations/${encodeURIComponent(id)}`),
  reliabilityPolicy: (service: string) =>
    request<{ overrides: Record<string, unknown>; defaults: unknown; revision: string }>(
      `/api/v1/slo/policies/${encodeURIComponent(service)}`,
    ),
  saveReliabilityPolicy: (service: string, body: unknown) =>
    post<{ revision: string }>(`/api/v1/slo/policies/${encodeURIComponent(service)}`, body, "PUT"),
  evaluate: (body: unknown) => post<Evaluation>("/api/v1/slo/evaluate", body),
  counterEvaluation: ({
    service,
    route,
    replay,
  }: {
    service: string;
    route: string;
    replay: string;
  }) => {
    const params = new URLSearchParams({ route });
    if (replay) params.set("replay", replay);
    return request<CounterEvaluation>(`/api/v1/slo/counters/${encodeURIComponent(service)}?${params}`);
  },
  incident: (id: string) => request<Incident>(`/api/v1/incidents/${encodeURIComponent(id)}`),
  incidents: () => request<Incident[]>("/api/v1/incidents"),
  investigations: (id: string) =>
    request<Investigation[]>(`/api/v1/incidents/${encodeURIComponent(id)}/investigations`),
  investigation: (id: string) =>
    request<Investigation>(`/api/v1/investigations/${encodeURIComponent(id)}`),
  investigate: (id: string) =>
    post<Investigation>(`/api/v1/incidents/${encodeURIComponent(id)}/investigate`, {}),
  reviewAttribution: (id: string, action: string, body: unknown, token: string) =>
    post<Investigation>(
      `/api/v1/incidents/${encodeURIComponent(id)}/attribution/${encodeURIComponent(action)}`,
      body,
      "POST",
      { "X-Operator-Token": token },
    ),
  evidenceList: (params?: { limit?: number; type?: string }) => {
    const sp = new URLSearchParams();
    sp.set("limit", String(params?.limit ?? 40));
    if (params?.type) sp.set("evidence_type", params.type);
    return request<{ items: EvidenceSummary[]; gaps: string[] }>(`/api/v1/evidence?${sp}`);
  },
  evidenceDetail: (id: string) =>
    request<EvidenceDetail>(`/api/v1/evidence/${encodeURIComponent(id)}`),
  correlation: (requestId: string) =>
    request<{
      request_id: string;
      trace_id: string | null;
      traces: unknown[];
      logs: unknown[];
      metrics: unknown[];
      gaps: unknown[];
    }>(`/api/v1/correlation/${encodeURIComponent(requestId)}`),
  evidenceUrl: (id: string) => `${baseUrl}/api/v1/evidence/${encodeURIComponent(id)}`,
  incidentUrl: (id: string) => `${baseUrl}/api/v1/incidents/${encodeURIComponent(id)}`,
  status: () => request<SystemStatus>("/api/v1/system/status"),
  slo: () => request<SloConfiguration>("/api/v1/config/slo"),
  telemetryStatus: () => request<TelemetryStatus>("/api/v1/telemetry/status"),
  telemetry: (signal: "metrics" | "logs" | "traces", serviceId: string) =>
    request<TelemetryResult>(
      `/api/v1/telemetry/${signal}?service_id=${encodeURIComponent(serviceId)}&minutes=15`,
    ),
  scenarios: () => request<Scenario[]>("/api/v1/scenarios"),
  replays: () => request<ReplaySession[]>("/api/v1/replay"),
  replay: (scenarioId: string) => post<ReplaySession>("/api/v1/replay", { scenario_id: scenarioId }),
  scenarioLabCatalog: () => request<ScenarioCatalogItem[]>("/api/v1/scenario-lab/catalog"),
  scenarioLabReadiness: () => request<ScenarioReadiness>("/api/v1/scenario-lab/readiness"),
  scenarioLabRuns: () => request<ScenarioRunSummary[]>("/api/v1/scenario-lab/runs"),
  scenarioLabRun: (runId: string) =>
    request<ScenarioRunDetail>(`/api/v1/scenario-lab/runs/${encodeURIComponent(runId)}`),
  scenarioLabLaunch: (scenarioId: string, reasoningMode: ReasoningMode, token: string) =>
    post<ScenarioRunDetail>(
      "/api/v1/scenario-lab/runs",
      { scenario_id: scenarioId, reasoning_mode: reasoningMode },
      "POST",
      { "X-Operator-Token": token },
    ),
  learningCorrections: () => request<CorrectionRecord[]>("/api/v1/learning/corrections"),
  learningSummary: () => request<CalibrationSummary>("/api/v1/learning/summary"),
  learningKnowledge: (params?: { eligibility?: string; mechanism?: string; kind?: string; limit?: number }) => {
    const sp = new URLSearchParams();
    if (params?.eligibility) sp.set("eligibility", params.eligibility);
    if (params?.mechanism) sp.set("mechanism", params.mechanism);
    if (params?.kind) sp.set("kind", params.kind);
    sp.set("limit", String(params?.limit ?? 60));
    return request<{ items: OperationalKnowledge[]; count: number }>(`/api/v1/learning/knowledge?${sp}`);
  },
  learningKnowledgeDetail: (id: string) =>
    request<KnowledgeDetail>(`/api/v1/learning/knowledge/${encodeURIComponent(id)}`),
  learningInvalidate: (id: string, rationale: string, token: string) =>
    post<OperationalKnowledge>(
      `/api/v1/learning/knowledge/${encodeURIComponent(id)}/invalidate`,
      { rationale },
      "POST",
      { "X-Operator-Token": token },
    ),
  learningRetrievals: (params?: { incident_id?: string; knowledge_id?: string; outcome?: string; limit?: number }) => {
    const sp = new URLSearchParams();
    if (params?.incident_id) sp.set("incident_id", params.incident_id);
    if (params?.knowledge_id) sp.set("knowledge_id", params.knowledge_id);
    if (params?.outcome) sp.set("outcome", params.outcome);
    sp.set("limit", String(params?.limit ?? 60));
    return request<{ items: LearningRetrieval[]; count: number }>(`/api/v1/learning/retrievals?${sp}`);
  },
  learningEvaluations: () =>
    request<{ items: LearningEvaluation[]; count: number }>("/api/v1/learning/evaluations"),
  learningEvaluationDetail: (id: string) =>
    request<LearningEvaluation>(`/api/v1/learning/evaluations/${encodeURIComponent(id)}`),
  learningRunEvaluation: (token: string) =>
    post<LearningEvaluation>("/api/v1/learning/evaluations", {}, "POST", {
      "X-Operator-Token": token,
    }),
  learningMetrics: () => request<LearningMetrics>("/api/v1/learning/metrics"),
  postIncidentReview: (incidentId: string) =>
    request<PostIncidentReview>(
      `/api/v1/learning/incidents/${encodeURIComponent(incidentId)}/post-incident-review`,
    ),
};
