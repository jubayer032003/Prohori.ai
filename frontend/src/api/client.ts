import type { ReplaySession, Scenario, Service, SloConfiguration, SystemStatus, TelemetryResult, TelemetryStatus } from "../types/api";
import type { CounterEvaluation, Evaluation, Incident } from "../pages/Reliability";

const baseUrl = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

async function request<T>(path: string): Promise<T> {
  const response = await fetch(`${baseUrl}${path}`);
  if (!response.ok) throw new Error(`Backend returned ${response.status}`);
  return (await response.json()) as T;
}

async function post<T>(path: string, body: unknown, method = "POST"): Promise<T> {
  const response = await fetch(`${baseUrl}${path}`, {
    method,
    headers: { "Content-Type": "application/json", "Idempotency-Key": crypto.randomUUID() },
    body: JSON.stringify(body),
  });
  if (!response.ok) throw new Error(`Backend returned ${response.status}`);
  return (await response.json()) as T;
}

export const api = {
  reliabilityPolicy: (service: string) => request<{ overrides: Record<string, unknown>; defaults: unknown; revision: string }>(`/api/v1/slo/policies/${encodeURIComponent(service)}`),
  saveReliabilityPolicy: (service: string, body: unknown) => post<{ revision: string }>(`/api/v1/slo/policies/${encodeURIComponent(service)}`, body, "PUT"),
  evaluate: (body: unknown) => post<Evaluation>("/api/v1/slo/evaluate", body),
  counterEvaluation: ({ service, route, replay }: { service: string; route: string; replay: string }) => {
    const params = new URLSearchParams({ route });
    if (replay) params.set("replay", replay);
    return request<CounterEvaluation>(`/api/v1/slo/counters/${encodeURIComponent(service)}?${params}`);
  },
  incidents: () => request<Incident[]>("/api/v1/incidents"),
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
};
