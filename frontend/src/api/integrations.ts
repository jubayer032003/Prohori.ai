import { api, ApiError } from "./client";
import type {
  ConnectApplicationInput,
  ConnectApplicationResponse,
  CreateIntegrationKeyResponse,
  IntegrationApiKey,
  IntegrationDetailResponse,
  IntegrationListResponse,
  ObservedRecoveryResult,
  RegenerateIntegrationKeyResponse,
  ConnectedApplication,
} from "../types/integrations";

async function parseFailure(response: Response): Promise<string> {
  const failure: unknown = await response.json().catch(() => null);
  if (failure && typeof failure === "object" && "detail" in failure) {
    const detail = (failure as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (detail && typeof detail === "object") return JSON.stringify(detail);
  }
  return `Backend returned HTTP ${response.status}`;
}

async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${api.baseUrl}${path}`, { signal });
  } catch (err) {
    throw new ApiError(0, err instanceof Error ? err.message : "Network request failed", true);
  }
  if (!response.ok) {
    throw new ApiError(response.status, await parseFailure(response));
  }
  return (await response.json()) as T;
}

async function postJson<T>(
  path: string,
  body: unknown,
  token: string,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${api.baseUrl}${path}`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Idempotency-Key": crypto.randomUUID(),
        ...(token ? { "X-Operator-Token": token } : {}),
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

export const integrationsApi = {
  list: (signal?: AbortSignal) => getJson<IntegrationListResponse>("/api/v1/integrations", signal),
  get: (appId: string, signal?: AbortSignal) =>
    getJson<IntegrationDetailResponse>(`/api/v1/integrations/${encodeURIComponent(appId)}`, signal),
  connect: (payload: ConnectApplicationInput, token: string) =>
    postJson<ConnectApplicationResponse>("/api/v1/integrations", payload, token),
  createKey: (appId: string, name: string, token: string) =>
    postJson<CreateIntegrationKeyResponse>(
      `/api/v1/integrations/${encodeURIComponent(appId)}/keys`,
      { name },
      token,
    ),
  revokeKey: (appId: string, keyId: string, token: string) =>
    postJson<{ api_key: IntegrationApiKey }>(
      `/api/v1/integrations/${encodeURIComponent(appId)}/keys/${encodeURIComponent(keyId)}/revoke`,
      {},
      token,
    ),
  regenerateKey: (appId: string, keyId: string, token: string) =>
    postJson<RegenerateIntegrationKeyResponse>(
      `/api/v1/integrations/${encodeURIComponent(appId)}/keys/${encodeURIComponent(keyId)}/regenerate`,
      {},
      token,
    ),
  disable: (appId: string, token: string) =>
    postJson<{ application: ConnectedApplication }>(
      `/api/v1/integrations/${encodeURIComponent(appId)}/disable`,
      {},
      token,
    ),
  enable: (appId: string, token: string) =>
    postJson<{ application: ConnectedApplication }>(
      `/api/v1/integrations/${encodeURIComponent(appId)}/enable`,
      {},
      token,
    ),
  verifyRecovery: (appId: string, token: string) =>
    postJson<ObservedRecoveryResult>(
      `/api/v1/integrations/${encodeURIComponent(appId)}/verify-recovery`,
      {},
      token,
    ),
};
