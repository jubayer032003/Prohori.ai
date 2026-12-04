# Authenticated OTLP Ingestion API

The customer-facing gateway implements OTLP/HTTP at `POST /v1/metrics`, `POST /v1/logs`, and `POST /v1/traces`. Send `Authorization: Bearer ph_live_...` and `Content-Type: application/x-protobuf` (or the supported OTLP JSON content type). Gzip is supported only within configured compressed and decompressed size limits.

The validated key is authoritative for workspace, project, and environment scope. The gateway removes caller-supplied `prohori.*` fields and stamps trusted scope before forwarding accepted payloads to the private Collector. A key can ingest telemetry only; dashboard and operational APIs require an authenticated user session and project membership.

Expected failure behavior:

- `401`: missing, malformed, unknown, or revoked ingestion key.
- `413`: compressed or decompressed payload exceeds the configured limit.
- `415`: unsupported content type or encoding.
- `422`: malformed or invalid OTLP payload.
- `429`: project/key ingestion rate limit exceeded.
- `502`/`503`: telemetry could not be durably accepted or forwarded; retry with bounded exponential backoff and jitter.

Do not treat an HTTP rejection as accepted telemetry. Never retry malformed or unauthorized requests indefinitely.

Privacy defaults exclude authorization/cookie headers, passwords, API keys, tokens, payment fields, and raw request/response bodies. Applications should use route templates instead of raw URLs and bound custom attribute values and cardinality.
