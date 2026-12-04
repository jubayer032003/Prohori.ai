# PROHORI.AI Python + FastAPI Reference Example

A standalone FastAPI service instrumented with OpenTelemetry (`OTLP/HTTP` protobuf) that exports **metrics**, **logs**, and **traces** to the PROHORI.AI authenticated OTLP gateway.

## Prerequisites

- Python 3.11+
- A PROHORI.AI project ingestion key (`ph_live_...`) created in the PROHORI.AI dashboard

## Setup

```bash
cd examples/python-fastapi
python -m venv .venv
# Linux / macOS:
source .venv/bin/activate
# Windows PowerShell:
# .\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
```

## Configuration

Set OpenTelemetry environment variables (never hardcode API keys in code):

```bash
export OTEL_EXPORTER_OTLP_ENDPOINT="http://localhost:8000"
export OTEL_EXPORTER_OTLP_HEADERS="Authorization=Bearer ph_live_your_key_here"
export OTEL_SERVICE_NAME="python-fastapi-reference"
export DEPLOYMENT_ENVIRONMENT="development"
export OTEL_METRIC_EXPORT_INTERVAL="5000"
```

On Windows PowerShell:

```powershell
$env:OTEL_EXPORTER_OTLP_ENDPOINT = "http://localhost:8000"
$env:OTEL_EXPORTER_OTLP_HEADERS = "Authorization=Bearer ph_live_your_key_here"
$env:OTEL_SERVICE_NAME = "python-fastapi-reference"
$env:DEPLOYMENT_ENVIRONMENT = "development"
$env:OTEL_METRIC_EXPORT_INTERVAL = "5000"
```

## Run

```bash
uvicorn app:app --host 0.0.0.0 --port 3002
```

## Endpoints & Verification Traffic

- `GET /health` — liveness check (`{"status": "ok", ...}`)
- `GET /items` — returns sample catalog items with a child `inventory.fetch` span and structured OTel info log
- `GET /error` — raises a `RuntimeError`, records exception details (`exception.type`, `exception.message`, `exception.stacktrace`) on the span and ERROR OTel log, and returns HTTP `500`
- `GET /slow` — simulates a ~1350ms downstream DB query (`catalog-db.query`) and logs a slow warning

Example traffic commands:

```bash
curl -s http://localhost:3002/health
curl -s http://localhost:3002/items
curl -i http://localhost:3002/error
curl -s http://localhost:3002/slow
```

Within ~5–10 seconds, check your PROHORI.AI project integration status to confirm `metrics`, `logs`, and `traces` transition to `connected`.
