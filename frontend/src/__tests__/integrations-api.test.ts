import { afterEach, describe, expect, it, vi } from "vitest";
import { integrationsApi } from "../api/integrations";

describe("integrationsApi", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("sends Idempotency-Key and X-Operator-Token when connecting an application", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          application: { id: "app_1", name: "DemoShop", status: "waiting_for_telemetry" },
          api_key: { id: "key_1", key_prefix: "ph_live_test" },
          secret: "ph_live_secret",
          ingestion: {
            metrics: "http://localhost:8000/v1/metrics",
            logs: "http://localhost:8000/v1/logs",
            traces: "http://localhost:8000/v1/traces",
          },
          sdk_config: {
            protocol: "http/protobuf",
            base_endpoint: "http://localhost:8000",
            signals: {
              metrics: "http://localhost:8000/v1/metrics",
              logs: "http://localhost:8000/v1/logs",
              traces: "http://localhost:8000/v1/traces",
            },
            env: {},
            snippet: "",
          },
        }),
        { status: 201, headers: { "Content-Type": "application/json" } },
      ),
    );
    vi.stubGlobal("fetch", fetchMock);

    const res = await integrationsApi.connect(
      {
        name: "DemoShop",
        service_name: "demoshop-api",
        environment: "development",
        integration_type: "nodejs",
      },
      "operator-secret-token",
    );

    expect(res.secret).toBe("ph_live_secret");
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toContain("/api/v1/integrations");
    expect(init.method).toBe("POST");
    const headers = init.headers as Record<string, string>;
    expect(headers["X-Operator-Token"]).toBe("operator-secret-token");
    expect(headers["Idempotency-Key"]).toBeTruthy();
  });
});
