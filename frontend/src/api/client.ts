import type { ReplaySession, Scenario, Service, SloConfiguration, SystemStatus, TelemetryResult, TelemetryStatus } from "../types/api";

const baseUrl = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

async function request<T>(path: string): Promise<T> {
  const response = await fetch(`${baseUrl}${path}`);
  if (!response.ok) throw new Error(`Backend returned ${response.status}`);
  return (await response.json()) as T;
}

async function post<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`${baseUrl}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "Idempotency-Key": crypto.randomUUID() },
    body: JSON.stringify(body),
  });
  if (!response.ok) throw new Error(`Backend returned ${response.status}`);
  return (await response.json()) as T;
}

export const api = {
  status: () => request<SystemStatus>("/api/v1/system/status"),
  services: () => request<Service[]>("/api/v1/services"),
  slo: () => request<SloConfiguration>("/api/v1/config/slo"),
  telemetryStatus: () => request<TelemetryStatus>("/api/v1/telemetry/status"),
  telemetry: (signal: "metrics" | "logs" | "traces", serviceId: string) => request<TelemetryResult>(`/api/v1/telemetry/${signal}?service_id=${encodeURIComponent(serviceId)}&minutes=15`),
  scenarios: () => request<Scenario[]>("/api/v1/scenarios"),
  replays: () => request<ReplaySession[]>("/api/v1/replay"),
  replay: (scenarioId: string) => post<ReplaySession>("/api/v1/replay", { scenario_id: scenarioId }),
};
