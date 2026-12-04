import type { Service, SloConfiguration, SystemStatus } from "../types/api";

const baseUrl = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

async function request<T>(path: string): Promise<T> {
  const response = await fetch(`${baseUrl}${path}`);
  if (!response.ok) throw new Error(`Backend returned ${response.status}`);
  return (await response.json()) as T;
}

export const api = {
  status: () => request<SystemStatus>("/api/v1/system/status"),
  services: () => request<Service[]>("/api/v1/services"),
  slo: () => request<SloConfiguration>("/api/v1/config/slo"),
};
