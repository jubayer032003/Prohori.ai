# Local observability infrastructure

Compose runs a real Collector, Prometheus, Loki and Tempo. Management ports bind only to
`127.0.0.1`; named volumes retain signal data for 24 hours. Never use `docker compose down -v`
unless data deletion is intentional.

Readiness: Collector `:13133/`, Prometheus `:9090/-/ready`, Loki `:3100/ready`, Tempo
`:3200/ready`. The application probes all four at `/api/v1/telemetry/status`.
