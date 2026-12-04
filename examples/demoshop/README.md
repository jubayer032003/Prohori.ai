# DemoShop — PROHORI.AI Node.js + Express Reference Application

An independent Kolapata Pay merchant storefront built with Node.js + Express and instrumented with OpenTelemetry (`OTLP/HTTP` protobuf) to emit **metrics**, **logs**, and **traces** to the PROHORI.AI authenticated OTLP gateway.

## Prerequisites

- Node.js 20+ (`pnpm` or `npm`)
- A PROHORI.AI project ingestion key (`ph_live_...`) created in the PROHORI.AI dashboard

## Installation

```bash
cd examples/demoshop
pnpm install
```

> Or with npm: `npm install`

## Configuration

All OTLP exporter settings come strictly from environment variables (never hardcode keys in source files):

| Variable | Default | Description |
| --- | --- | --- |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | `http://localhost:8000` | Base URL of the PROHORI.AI OTLP gateway |
| `OTEL_SERVICE_NAME` | `demoshop-api` | Logical `service.name` reported in OTLP resource attributes |
| `PROHORI_API_KEY` | _(unset)_ | Project ingestion key sent as `Authorization: Bearer <PROHORI_API_KEY>` |
| `DEPLOYMENT_ENVIRONMENT` | `development` | Environment label (`deployment.environment` / `deployment.environment.name`) |
| `OTEL_METRIC_EXPORT_INTERVAL` | `5000` | Metric export interval in milliseconds (short interval for live dev telemetry) |
| `PORT` | `3001` | Express HTTP server port |
| `NODE_ENV` | `development` | Set to `production` to disable `/api/dev/faults` (`403 Forbidden`) |
| `DEMOSHOP_ENABLE_FAULTS` | `false` | Explicitly opt in to development fault controls; ignored in production |
| `DEMOSHOP_FAULT_TOKEN` | _(unset)_ | Optional `X-Demo-Fault-Token` required by fault-control API calls |

### Example Environment (bash)

```bash
export OTEL_EXPORTER_OTLP_ENDPOINT="http://localhost:8000"
export OTEL_SERVICE_NAME="demoshop-api"
export PROHORI_API_KEY="ph_live_your_key_here"
export DEPLOYMENT_ENVIRONMENT="development"
export OTEL_METRIC_EXPORT_INTERVAL="5000"
export PORT=3001
export DEMOSHOP_ENABLE_FAULTS=true
```

### Example Environment (Windows PowerShell)

```powershell
$env:OTEL_EXPORTER_OTLP_ENDPOINT = "http://localhost:8000"
$env:OTEL_SERVICE_NAME = "demoshop-api"
$env:PROHORI_API_KEY = "ph_live_your_key_here"
$env:DEPLOYMENT_ENVIRONMENT = "development"
$env:OTEL_METRIC_EXPORT_INTERVAL = "5000"
$env:PORT = "3001"
$env:DEMOSHOP_ENABLE_FAULTS = "true"
```

## Run

```bash
node server.js
```

Open the storefront UI at [http://localhost:3001](http://localhost:3001).

## Endpoints

- `GET /` — Storefront HTML/JS/CSS UI (catalog, cart, checkout, health badge, dev fault controls)
- `GET /health` — Health status (`{"status":"ok","mode":"normal"}`)
- `GET /api/products` — Kolapata Pay merchant product catalog
- `POST /api/cart` — Update cart item quantities or clear the cart
- `POST /api/checkout` — Simulates payment checkout with child DB/payment spans, request counters, latency histograms, and structured OTel logs (`traceId`, `spanId`)
- `GET /api/dev/faults` — Inspect current fault mode (returns `403` unless explicitly enabled in development)
- `POST /api/dev/faults` — Set fault mode (`{"mode": "normal" | "exception" | "slow" | "downstream_timeout"}`); an optional fault token adds a second local guard

### Fault Modes (Development Only)

- `normal`: Healthy checkout with `inventory.reserve` and `payments.authorize` child spans
- `exception`: Throws a real runtime `Error`, emits an `ERROR` OTel log (`exception.type`, `exception.message`, `exception.stacktrace`), and returns HTTP `500`
- `slow`: Adds ~1400ms latency to checkout processing
- `downstream_timeout`: Creates a failing `payments-db` client child span, emits a timeout `ERROR` OTel log, and returns HTTP `504`

## Telemetry Privacy & Safety

- Never emits raw secrets, `Authorization` headers, cookies, card numbers, CVVs, or raw request/response bodies in spans, metrics, or logs.
- Does not set reserved `prohori.*` attributes (trusted tenant/project scope is stamped server-side by the PROHORI.AI OTLP gateway).
