# ADR 003: Telemetry Collection and Adapter Architecture

- Status: Accepted
- Date: 2026-12-04

## Decision

Use one real OpenTelemetry Collector as the ingestion boundary. OTLP metrics are exposed for
Prometheus scraping, logs are exported to Loki, and traces to Tempo. Each signal has independent
live/fixture provider configuration and implements the domain-owned query protocol. Concrete
selection occurs only in `bootstrap.py`.

Collector processors enforce memory limits, resource enrichment, semantic-convention transforms,
error-first tail sampling and batching. The anti-corruption layer preserves raw attributes,
normalizes legacy keys and reports conflicts outside the domain.

Queries have bounded time, result count and timeout. A small retry budget, bulkhead and circuit
breaker fail closed. Backend failure returns an evidence gap and never switches silently to fixture
or synthetic data.

Fixture manifests declare provenance and SHA-256 integrity. Replay retains original timestamps,
rebases onto a deterministic timeline ending behind wall clock, checkpoints every record and uses
stable session-scoped deduplication keys. External delivery is at-least-once; persisted evidence is
deduplicated.

## Consequences

- Signal stores fail and recover independently.
- Exact request, trace, span, service and route identifiers can be joined without fuzzy matching.
- Tail-sampled missing traces remain explicit gaps.
- Scenario A is specification-derived because the official pack was unavailable.
- Named volumes retain local history; this topology is not an HA deployment.

## Verification

`tests/integration/test_telemetry_pipeline.py` replays data and retrieves non-empty results from all
three stores. Unit tests cover manifest integrity, normalization conflicts and circuit breaking.
