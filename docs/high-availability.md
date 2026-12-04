# API high availability

The Compose HA overlay runs two FastAPI instances behind HAProxy. Nginx and direct
port 8000 use the same load balancer. There is one independent worker and one PostgreSQL
instance. PostgreSQL and the other infrastructure volumes retain their existing project names.

~~~powershell
$ha = @('-f', 'compose.yaml', '-f', 'infrastructure/compose.ha.yaml')
docker compose @ha config --quiet
docker compose @ha build backend backend-b worker frontend migrate
docker compose @ha up -d --wait postgres
docker compose @ha run --rm --no-deps migrate
docker compose @ha up -d --wait
~~~

Deploy with the same existing environment and Compose project name. For example, set the
existing live-ingestion and scheduled-service variables before upgrading a running monitor.
The Phase 7.1 simulator still uses its separate demo overlay and database.

Only the maintenance job migrates. It holds a PostgreSQL advisory lock for coordinated
Alembic upgrades. Both API replicas and worker require the expected revision in HA mode.
The worker waits while the schema is unavailable or pending. The HTTP liveness route remains
independent. Readiness checks PostgreSQL and schema within a bounded timeout. Optional
telemetry and reasoning services are reported separately.

HAProxy checks readiness every second, with one failed check or two successful checks
required for routing changes. It sets connection, queue and request deadlines and does
not retry commands at the proxy. Requests expose api-a or api-b through X-Prohori-Instance.
An in-flight request can fail while a replica stops. A retry must reuse its idempotency
identity. HAProxy, PostgreSQL, the collector and the host are single-instance dependencies.

## Authorized retries and release rollback

An authorized execution request uses a caller-scoped idempotency receipt stored in the
same transaction as Saga creation and the first outbox event. The proposal has a single
durable Saga. Identical retries return that Saga from either API, and incompatible reuse
of the request key returns HTTP 409. A replay can retrieve the existing Saga while the
worker independently revalidates current control, approval and exact target revision
before any conditional change. External delivery remains at least once with deduplication.

The isolated Phase 8.1 overlay binds the load balancer to localhost port 18200, replicas
to 18201 and 18202, and the console to 15273. Its database and operator controls belong
to the separate `prohori-phase81` project. In the application release test, HAProxy routed
around a candidate whose readiness failed. A previous schema-compatible image brought
the replica back and retained persistent incident state. The workload restoration test
used the existing Saga and its typed simulator. See [the measured procedure and results](verification/phase-8.1-validation.md).
