# Customer Application Integration

PROHORI accepts standard OpenTelemetry metrics, logs, and traces through the authenticated API gateway. The local customer endpoint is `http://localhost:8000`; the internal Collector remains private and is not a customer endpoint.

## Connect DemoShop

1. Start the platform with `scripts/start-customer-demo.ps1 -PlatformOnly`.
2. Open `http://localhost:5173`, register, and create a project.
3. Create an ingestion key. Save the full `ph_live_...` value when it is shown; PROHORI stores only its digest and prefix.
4. In the same PowerShell window, set `$env:PROHORI_DEMOSHOP_API_KEY = "<key>"`.
5. Run `scripts/start-customer-demo.ps1 -NoBuild` and open `http://localhost:3001`.
6. Add a product and check out. Wait for all three exporters to flush, then inspect the project's integration status and discovered `demoshop-api` service.

The launcher does not print or persist the ingestion key. DemoShop does not write to the PROHORI database; it uses the same authenticated OTLP routes as a customer application.

## Generic OTLP environment

```text
OTEL_SERVICE_NAME=your-service
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:8000
OTEL_EXPORTER_OTLP_HEADERS=authorization=Bearer%20ph_live_REPLACE_ME
OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=development,service.version=1.0.0
```

The OpenTelemetry headers variable uses the SDK's URL-encoded header syntax. Never put the key in a URL or browser bundle. Instrument logs and application/business metrics explicitly when a framework's automatic instrumentation supplies traces only.

## Exercise and recover from a fault

DemoShop fault controls are disabled by default and always disabled in production. `start-customer-demo.ps1` opts them in for the local development process only. Select `Exception (500)`, `Slow`, or `DB Timeout (504)`, generate repeated checkout traffic, and return to `Normal` before recovery verification. An ingestion key grants telemetry submission only; it never grants investigation, approval, or remediation authority.

## Current boundary

Localhost is reachable only from the same machine. A remote application needs an operator-provided HTTPS deployment of the API gateway. Do not expose the Collector, Prometheus, Loki, Tempo, PostgreSQL, or administrative endpoints publicly.
