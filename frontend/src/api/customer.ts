import { ApiError, api } from "./client";
import type {
  AuthMeResponse,
  AuthSessionResponse,
  CreateKeyRequest,
  CreateKeyResponse,
  CreateProjectRequest,
  CreateProjectResponse,
  DiscoveredServicesResponse,
  IntegrationStatusResponse,
  InvestigateIncidentRequest,
  InvestigateIncidentResponse,
  LoginRequest,
  LogoutResponse,
  ProjectDetailResponse,
  ProjectErrorsResponse,
  ProjectIncidentsResponse,
  ProjectKeysListResponse,
  ProjectListResponse,
  ProjectReliabilityResponse,
  ProjectTelemetryResponse,
  ProjectTelemetrySignal,
  RegisterRequest,
  RevokeKeyResponse,
  RotateKeyResponse,
  VerifyRecoveryResponse,
} from "../types/customer";

let inMemoryCsrfToken: string | null = null;

export function setCustomerCsrfToken(token: string | null): void {
  inMemoryCsrfToken = token;
}

export function getCustomerCsrfToken(): string | null {
  return inMemoryCsrfToken;
}

async function parseCustomerFailure(response: Response): Promise<string> {
  const failure: unknown = await response.json().catch(() => null);
  if (failure && typeof failure === "object" && "detail" in failure) {
    const detail = (failure as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      const messages = detail
        .map((entry) => {
          if (entry && typeof entry === "object" && "msg" in entry) {
            const loc =
              "loc" in entry && Array.isArray((entry as { loc: unknown }).loc)
                ? (entry as { loc: unknown[] }).loc.slice(1).join(".")
                : "";
            const msg = String((entry as { msg: unknown }).msg);
            return loc ? `${loc}: ${msg}` : msg;
          }
          return typeof entry === "string" ? entry : JSON.stringify(entry);
        })
        .filter(Boolean);
      if (messages.length > 0) return messages.join("; ");
    }
    if (detail && typeof detail === "object") return JSON.stringify(detail);
  }
  if (response.status === 429) {
    const retryAfter = response.headers.get("Retry-After");
    return retryAfter
      ? `Too many requests. Please wait ${retryAfter}s and try again.`
      : "Too many requests. Please wait a moment and try again.";
  }
  return `Backend returned HTTP ${response.status}`;
}

async function customerGet<T>(path: string, signal?: AbortSignal): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${api.baseUrl}${path}`, {
      method: "GET",
      credentials: "include",
      signal,
    });
  } catch (err) {
    throw new ApiError(0, err instanceof Error ? err.message : "Network request failed", true);
  }
  if (!response.ok) {
    if (response.status === 401) {
      inMemoryCsrfToken = null;
    }
    throw new ApiError(response.status, await parseCustomerFailure(response));
  }
  return (await response.json()) as T;
}

async function customerMutate<T>(
  path: string,
  body?: unknown,
  method: "POST" | "PUT" = "POST",
): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    "Idempotency-Key": crypto.randomUUID(),
  };
  if (inMemoryCsrfToken) {
    headers["X-CSRF-Token"] = inMemoryCsrfToken;
  }

  let response: Response;
  try {
    response = await fetch(`${api.baseUrl}${path}`, {
      method,
      credentials: "include",
      headers,
      body: JSON.stringify(body ?? {}),
    });
  } catch (err) {
    throw new ApiError(0, err instanceof Error ? err.message : "Network request failed", true);
  }
  if (!response.ok) {
    if (response.status === 401) {
      inMemoryCsrfToken = null;
    }
    throw new ApiError(response.status, await parseCustomerFailure(response));
  }
  return (await response.json()) as T;
}

export const customerApi = {
  register: async (input: RegisterRequest): Promise<AuthSessionResponse> => {
    const res = await customerMutate<AuthSessionResponse>("/api/v1/auth/register", input, "POST");
    setCustomerCsrfToken(res.csrf_token);
    return res;
  },

  login: async (input: LoginRequest): Promise<AuthSessionResponse> => {
    const res = await customerMutate<AuthSessionResponse>("/api/v1/auth/login", input, "POST");
    setCustomerCsrfToken(res.csrf_token);
    return res;
  },

  logout: async (): Promise<LogoutResponse> => {
    try {
      return await customerMutate<LogoutResponse>("/api/v1/auth/logout", {}, "POST");
    } finally {
      setCustomerCsrfToken(null);
    }
  },

  me: async (signal?: AbortSignal): Promise<AuthMeResponse> => {
    const res = await customerGet<AuthMeResponse>("/api/v1/auth/me", signal);
    setCustomerCsrfToken(res.csrf_token);
    return res;
  },

  listProjects: (signal?: AbortSignal) =>
    customerGet<ProjectListResponse>("/api/v1/projects", signal),

  createProject: (input: CreateProjectRequest) =>
    customerMutate<CreateProjectResponse>("/api/v1/projects", input, "POST"),

  getProject: (projectId: string, signal?: AbortSignal) =>
    customerGet<ProjectDetailResponse>(`/api/v1/projects/${encodeURIComponent(projectId)}`, signal),

  listKeys: (projectId: string, signal?: AbortSignal) =>
    customerGet<ProjectKeysListResponse>(
      `/api/v1/projects/${encodeURIComponent(projectId)}/keys`,
      signal,
    ),

  createKey: (projectId: string, input: CreateKeyRequest) =>
    customerMutate<CreateKeyResponse>(
      `/api/v1/projects/${encodeURIComponent(projectId)}/keys`,
      input,
      "POST",
    ),

  revokeKey: (projectId: string, keyId: string) =>
    customerMutate<RevokeKeyResponse>(
      `/api/v1/projects/${encodeURIComponent(projectId)}/keys/${encodeURIComponent(keyId)}/revoke`,
      {},
      "POST",
    ),

  rotateKey: (projectId: string, keyId: string) =>
    customerMutate<RotateKeyResponse>(
      `/api/v1/projects/${encodeURIComponent(projectId)}/keys/${encodeURIComponent(keyId)}/rotate`,
      {},
      "POST",
    ),

  getIntegrationStatus: (projectId: string, signal?: AbortSignal) =>
    customerGet<IntegrationStatusResponse>(
      `/api/v1/projects/${encodeURIComponent(projectId)}/integration-status`,
      signal,
    ),

  listProjectServices: (projectId: string, signal?: AbortSignal) =>
    customerGet<DiscoveredServicesResponse>(
      `/api/v1/projects/${encodeURIComponent(projectId)}/services`,
      signal,
    ),

  getProjectReliability: (
    projectId: string,
    params?: { minutes?: number; service_id?: string },
    signal?: AbortSignal,
  ) => {
    const sp = new URLSearchParams();
    sp.set("minutes", String(params?.minutes ?? 60));
    if (params?.service_id) sp.set("service_id", params.service_id);
    return customerGet<ProjectReliabilityResponse>(
      `/api/v1/projects/${encodeURIComponent(projectId)}/reliability?${sp.toString()}`,
      signal,
    );
  },

  listProjectErrors: (
    projectId: string,
    params?: { service_id?: string; limit?: number },
    signal?: AbortSignal,
  ) => {
    const sp = new URLSearchParams();
    if (params?.service_id) sp.set("service_id", params.service_id);
    sp.set("limit", String(params?.limit ?? 50));
    return customerGet<ProjectErrorsResponse>(
      `/api/v1/projects/${encodeURIComponent(projectId)}/errors?${sp.toString()}`,
      signal,
    );
  },

  getProjectTelemetry: (
    projectId: string,
    params: { signal: ProjectTelemetrySignal; service_id?: string; limit?: number },
    abortSignal?: AbortSignal,
  ) => {
    const sp = new URLSearchParams();
    sp.set("signal", params.signal);
    if (params.service_id) sp.set("service_id", params.service_id);
    sp.set("limit", String(params.limit ?? 50));
    return customerGet<ProjectTelemetryResponse>(
      `/api/v1/projects/${encodeURIComponent(projectId)}/telemetry?${sp.toString()}`,
      abortSignal,
    );
  },

  listProjectIncidents: (projectId: string, signal?: AbortSignal) =>
    customerGet<ProjectIncidentsResponse>(
      `/api/v1/projects/${encodeURIComponent(projectId)}/incidents`,
      signal,
    ),

  investigateProjectIncident: (
    projectId: string,
    incidentId: string,
    input: InvestigateIncidentRequest = { reasoning_mode: "auto" },
  ) =>
    customerMutate<InvestigateIncidentResponse>(
      `/api/v1/projects/${encodeURIComponent(projectId)}/incidents/${encodeURIComponent(incidentId)}/investigate`,
      input,
      "POST",
    ),

  verifyProjectIncidentRecovery: (projectId: string, incidentId: string) =>
    customerMutate<VerifyRecoveryResponse>(
      `/api/v1/projects/${encodeURIComponent(projectId)}/incidents/${encodeURIComponent(incidentId)}/verify-recovery`,
      {},
      "POST",
    ),
};
