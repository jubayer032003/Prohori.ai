import { afterEach, describe, expect, it, vi } from "vitest";
import { customerApi, getCustomerCsrfToken, setCustomerCsrfToken } from "../api/customer";

describe("customer API isolation and session transport", () => {
  afterEach(() => {
    setCustomerCsrfToken(null);
    vi.unstubAllGlobals();
  });

  it("uses credentialed sessions and retains the server-issued CSRF token", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          user: { id: "usr_a", email: "a@example.test", display_name: "A" },
          workspace: { id: "ws_a", name: "A", slug: "a" },
          csrf_token: "csrf-server-value",
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );
    vi.stubGlobal("fetch", fetchMock);

    await customerApi.login({ email: "a@example.test", password: "correct horse battery" });

    expect(getCustomerCsrfToken()).toBe("csrf-server-value");
    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(init.credentials).toBe("include");
    expect(init.method).toBe("POST");
  });

  it("sends CSRF and idempotency headers on scoped mutations", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ key: { id: "key_a" }, secret: "ph_live_once" }), {
        status: 201,
        headers: { "Content-Type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);
    setCustomerCsrfToken("csrf-a");

    await customerApi.createKey("proj_a", { name: "Node", environment: "production" });

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    const headers = init.headers as Record<string, string>;
    expect(url).toContain("/api/v1/projects/proj_a/keys");
    expect(headers["X-CSRF-Token"]).toBe("csrf-a");
    expect(headers["Idempotency-Key"]).toMatch(/^[0-9a-f-]{36}$/i);
    expect(init.credentials).toBe("include");
  });

  it("keeps the selected project identity in telemetry and investigation URLs", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ signal: "traces", items: [], gaps: [] }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            investigation: { id: "inv_a", incident_id: "inc_a", status: "completed" },
            session: null,
            diagnosis: "insufficient evidence",
            recommendations: [],
            recovery: null,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      );
    vi.stubGlobal("fetch", fetchMock);
    setCustomerCsrfToken("csrf-a");

    await customerApi.getProjectTelemetry("proj_a", { signal: "traces", service_id: "svc_a" });
    await customerApi.investigateProjectIncident("proj_a", "inc_a");

    const [telemetryUrl] = fetchMock.mock.calls[0]! as [string, RequestInit];
    const [investigationUrl] = fetchMock.mock.calls[1]! as [string, RequestInit];
    expect(telemetryUrl).toContain("/api/v1/projects/proj_a/telemetry?signal=traces&service_id=svc_a");
    expect(investigationUrl).toContain("/api/v1/projects/proj_a/incidents/inc_a/investigate");
  });
});
