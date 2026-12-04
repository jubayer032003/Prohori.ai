# Autonomous reliability monitoring

Enable acquisition and scheduling explicitly. Use the fictional service catalog and a
producer you control. The following uses an existing Compose installation.

```powershell
Set-Location F:\Prohori.ai
$env:PROHORI_SLO_LIVE_INGESTION = 'true'
$env:PROHORI_SLO_SCHEDULED_SERVICES = '["gateway-edge"]'
docker compose build backend worker frontend
docker compose run --rm --no-deps backend alembic upgrade head
docker compose up -d --no-deps backend worker frontend
Invoke-RestMethod http://localhost:8000/api/v1/slo/monitoring
```

The supported observation source sends OTLP JSON logs through the Collector with
`service.name=prohori-observation-source`. The log body is a version 1 JSON object with
`event_id`, `service`, `route`, `kind`, and offset-aware `occurred_at`. Supply a stable
`producer` value when independent producers emit events for the same service. See
`adapters/telemetry/observations.py` for the three record forms. Routes use exact identities.
Use route `*` on a coverage record only if the producer can attest complete service-wide
coverage. Pod coverage applies to that pod alone. The Loki timestamp represents transport
time. The log's event timestamp controls evaluation. The worker accepts events up to three
hours behind the transport timestamp. Reuse the event ID on retries. The configured stream is
a trusted local input and must be protected by deployment authentication before sharing it.

One PostgreSQL row serializes bounded Loki scans and commits the watermark alongside each batch.
The worker overlaps scans by the configured lateness and deduplicates observations and evidence
by service and event ID. Replay rows use separate keys. A failed or saturated query records an
error and retains its watermark. Coverage is supplied by the producer rather than inferred from
an empty scan. Evidence is labeled operator-captured and retains the original record.

Each service and UTC evaluation boundary has one job. The worker waits the configured lateness
after a boundary, captures service policy overrides with the job, and claims jobs using
`FOR UPDATE SKIP LOCKED`. Claims lease for 90 seconds, executions time out at 60 seconds, and
jobs stop after four attempts. Reservations abandoned by a worker can be reclaimed. Scheduled
evaluation IDs are stable per service and boundary. Catch-up is bounded to the four latest
slots. Use the persisted job timestamps to see processing lag and failures.

An incident and its notification intent commit in the same transaction. The dispatcher uses
the domain Notification port and a PostgreSQL inbox adapter. Delivery is at least once with
idempotent receipts keyed by outbox ID. The UI polls the delivery outcome. New live incidents
and elevations to SEV-1 qualify. Ordinary incident updates and replay detections do not page.
Delivery failures back off and stop after four attempts.

Run the opt-in end-to-end tests in the backend virtual environment against a dedicated local
test database. The autonomy test sends behaviorally healthy and unhealthy development traffic
through the running Collector. Use a fresh test stream without other gateway-edge requests for
its exact-count assertions. The long-history test uses a writable host fixture mount.

```powershell
Set-Location F:\Prohori.ai\backend
$env:MONITORING_INTEGRATION = '1'
$env:MONITORING_HISTORY = '1'
$env:TELEMETRY_INTEGRATION = '1'
# Set TEST_DATABASE_URL to the isolated PostgreSQL database.
.venv/Scripts/python.exe -m pytest -s -q
```

The HA overlay runs the same scheduled monitor with a separately observable worker.
The [platform observations](platform-observability.md) cover freshness and operator
notification backlog. [Phase 8 validation](verification/phase-8-validation.md) records
the two-service pilot, worker interruption and Collector recovery.
