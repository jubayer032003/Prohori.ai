import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, api } from "../api/client";

describe("API Client Error Classification & Idempotency", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("classifies HTTP 409, 503, 401, and network errors into typed ApiError flags", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "authoritative_revision_changed" }), {
          status: 409,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );
    await expect(api.safetyApproval("safe-1", { version: 0, action: "approve", rationale: "ok" }, "tok"))
      .rejects.toMatchObject<Partial<ApiError>>({
        status: 409,
        isConflict: true,
        isUnavailable: false,
        detail: "authoritative_revision_changed",
      });

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "Unavailable" }), { status: 503 }),
      ),
    );
    await expect(api.platformHealth()).rejects.toMatchObject<Partial<ApiError>>({
      status: 503,
      isUnavailable: true,
    });

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "Token rejected" }), { status: 401 }),
      ),
    );
    await expect(api.agentStatus()).rejects.toMatchObject<Partial<ApiError>>({
      status: 401,
      isUnauthorized: true,
    });

    vi.stubGlobal("fetch", vi.fn().mockRejectedValueOnce(new TypeError("Failed to fetch")));
    await expect(api.services()).rejects.toMatchObject<Partial<ApiError>>({
      status: 0,
      isNetwork: true,
    });
  });

  it("attaches Idempotency-Key and X-Operator-Token headers on mutating commands", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ id: "run-a-1", scenario_id: "A", status: "queued" }), {
        status: 201,
        headers: { "Content-Type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await api.scenarioLabLaunch("A", "deterministic", "secret-operator-tok");

    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    const headers = init.headers as Record<string, string>;
    expect(init.method).toBe("POST");
    expect(headers["X-Operator-Token"]).toBe("secret-operator-tok");
    expect(headers["Idempotency-Key"]).toMatch(/^[0-9a-f-]{36}$/i);
  });
});
