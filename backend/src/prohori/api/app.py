import asyncio
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from datetime import UTC, datetime
from typing import Annotated

import httpx
from fastapi import FastAPI, HTTPException, Path, Query, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from sqlalchemy.exc import SQLAlchemyError

from prohori.adapters.persistence import Database, SqlServiceRepository
from prohori.adapters.persistence.alert_grouping import recent_alert_groups
from prohori.adapters.persistence.customer import SqlCustomerStore
from prohori.adapters.persistence.platform import PlatformStore
from prohori.adapters.telemetry.operational import OperationalTelemetry
from prohori.adapters.telemetry.ports import LiveTraceQuery
from prohori.adapters.telemetry.resilience import CircuitOpen
from prohori.api.agent import router as agent_router
from prohori.api.customer import router as customer_router
from prohori.api.investigation import router as investigation_router
from prohori.api.learning import router as learning_router
from prohori.api.platform import exposition, platform_status, reasoning_status
from prohori.api.reliability import router as reliability_router
from prohori.api.remediation import router as remediation_router
from prohori.api.safety import router as safety_router
from prohori.api.scenarios import router as scenario_lab_router
from prohori.api.schemas import (
    HealthResponse,
    ReadinessResponse,
    ServiceResponse,
    SLOResponse,
    SystemStatusResponse,
)
from prohori.api.telemetry import router as telemetry_router
from prohori.application.tracing import TraceContext, trace_span, tracing
from prohori.bootstrap import build_container
from prohori.config import Settings, get_settings

API_REQUESTS = Counter("prohori_api_requests_total", "API requests", ["method", "path", "status"])
API_LATENCY = Histogram("prohori_api_request_duration_seconds", "API request latency", ["path"])


def create_app(settings: Settings | None = None, database: Database | None = None) -> FastAPI:
    resolved = settings or get_settings()
    container = build_container(resolved, database)
    resolved_database = container.database
    platform = PlatformStore(resolved_database)
    operational = OperationalTelemetry(
        resolved.otlp_http_endpoint,
        "prohori-api",
        resolved.instance_id,
        acceptance=resolved.environment == "development" and resolved.trace_acceptance,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.database = resolved_database
        app.state.telemetry = container.telemetry
        app.state.replay = container.replay
        try:
            async with operational.running():
                yield
        finally:
            await resolved_database.close()

    app = FastAPI(
        title="PROHORI.AI API",
        version="0.2.0",
        description="Autonomous Incident Intelligence & Safe Remediation - telemetry foundation",
        lifespan=lifespan,
    )
    app.state.database = resolved_database
    app.state.settings = resolved
    app.state.container = container
    app.state.telemetry = container.telemetry
    app.state.replay = container.replay
    app.state.reliability = container.reliability
    app.state.monitoring = container.monitoring
    app.state.investigations = container.investigations
    app.state.agent = container.agent
    app.state.safety = container.safety
    app.state.remediation = container.remediation
    app.state.learning = container.learning
    app.state.scenario_lab = container.scenario_lab
    app.state.customer = SqlCustomerStore(
        resolved_database,
        max_projects_per_workspace=resolved.customer_max_projects_per_workspace,
        max_keys_per_project=resolved.customer_max_keys_per_project,
        max_services_per_project=resolved.customer_max_services_per_project,
        ingest_rpm_limit=resolved.customer_ingest_rpm,
        ingest_daily_request_limit=resolved.customer_ingest_daily_requests,
        ingest_daily_bytes_limit=resolved.customer_ingest_daily_bytes,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["X-Prohori-Instance", "X-Prohori-Trace-Id"],
    )

    @app.middleware("http")
    async def observe_requests(request: Request, call_next):
        started = time.monotonic()
        response_code = 500

        async def handle():
            nonlocal response_code
            response = await call_next(request)
            response_code = response.status_code
            response.headers["X-Prohori-Instance"] = resolved.instance_id
            return response

        try:
            if not request.url.path.startswith("/api/"):
                return await handle()
            parent = TraceContext.extract(request.headers.get("traceparent"))
            with (
                tracing(operational.submit),
                trace_span("http.request", kind=2, parent=parent) as span,
            ):
                try:
                    response = await handle()
                    if span.context:
                        response.headers["X-Prohori-Trace-Id"] = span.context.trace_id
                    return response
                except Exception as exc:
                    span.finish("error", error=True, reason=type(exc).__name__)
                    raise
                finally:
                    path = getattr(request.scope.get("route"), "path", "unmatched")
                    span.name = f"{request.method} {path}"
                    span.set(
                        **{
                            "http.request.method": request.method,
                            "http.route": path,
                            "http.response.status_code": response_code,
                        }
                    )
                    if response_code >= 400 and span.outcome == "ok":
                        span.finish(
                            "error" if response_code >= 500 else "refused",
                            error=response_code >= 500,
                        )
        finally:
            path = getattr(request.scope.get("route"), "path", "unmatched")
            API_LATENCY.labels(path).observe(time.monotonic() - started)
            API_REQUESTS.labels(request.method, path, response_code).inc()

    @app.get("/metrics", include_in_schema=False)
    async def prometheus_metrics() -> Response:
        agent_metrics = b""
        with suppress(SQLAlchemyError, TimeoutError):
            async with asyncio.timeout(0.5):
                values = await container.agent.store.metrics()
                agent_metrics = "".join(
                    f"prohori_agent_{key} {value}\n" for key, value in values.items()
                ).encode()
        platform_metrics = b""
        with suppress(SQLAlchemyError, TimeoutError, OSError):
            async with asyncio.timeout(0.7):
                platform_metrics = exposition(await platform.snapshot())
        learning_metrics = b""
        with suppress(SQLAlchemyError, TimeoutError, OSError):
            async with asyncio.timeout(0.5):
                l_vals = await container.learning.store.metrics()
                learning_metrics = "".join(
                    f"prohori_learning_{key} {value}\n"
                    for key, value in l_vals.items()
                    if isinstance(value, (int, float))
                ).encode()
        return Response(
            generate_latest() + agent_metrics + platform_metrics + learning_metrics,
            media_type=CONTENT_TYPE_LATEST,
        )

    @app.get("/health", response_model=HealthResponse, tags=["system"])
    async def health() -> HealthResponse:
        return HealthResponse(status="alive")

    @app.get(
        "/ready",
        response_model=ReadinessResponse,
        tags=["system"],
        responses={503: {"model": ReadinessResponse}},
    )
    async def ready(request: Request) -> ReadinessResponse:
        if resolved.strict_readiness:
            database_state = await resolved_database.schema_status()
        else:
            database_state = "ready" if await resolved_database.ready() else "unavailable"
        database_ready = database_state == "ready"
        response = ReadinessResponse(
            ready=database_ready,
            dependencies={"database": database_state},
        )
        if not database_ready:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=response.model_dump(),
            )
        return response

    @app.get("/api/v1/platform/health", tags=["system"])
    async def infrastructure_health() -> dict:
        return await platform_status(
            platform,
            container,
            resolved.prometheus_url,
            resolved.platform_ha,
            resolved.platform_slo_target,
        )

    @app.get("/api/v1/platform/traces/{identity}", tags=["system"])
    async def operational_trace(
        identity: Annotated[str, Path(pattern=r"^[0-9a-f]{32}$")],
    ) -> dict:
        adapter = container.trace_query
        if not isinstance(adapter, LiveTraceQuery):
            raise HTTPException(status_code=503, detail="Operational trace backend unavailable")
        try:
            async with asyncio.timeout(4):
                result = await adapter.operational(identity)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                raise HTTPException(404, "Trace unavailable or sampled out") from exc
            raise HTTPException(503, "Operational trace backend unavailable") from exc
        except ValueError as exc:
            raise HTTPException(422, "Trace identity or format is invalid") from exc
        except (CircuitOpen, httpx.HTTPError, TimeoutError) as exc:
            raise HTTPException(503, "Operational trace backend unavailable") from exc
        if not result["spans"]:
            raise HTTPException(404, "Operational trace unavailable or sampled out")
        return result

    @app.get("/api/v1/platform/alert-groups", tags=["system"])
    async def alert_groups() -> dict:
        try:
            async with asyncio.timeout(2):
                return await recent_alert_groups(resolved_database, datetime.now(UTC))
        except (SQLAlchemyError, TimeoutError) as exc:
            raise HTTPException(status_code=503, detail="Alert grouping unavailable") from exc

    @app.get("/api/v1/platform/audit-events", tags=["system"])
    async def audit_events(
        request: Request,
        limit: Annotated[int, Query(ge=1, le=100)] = 50,
        aggregate_id: str | None = None,
        event_type: str | None = None,
        since: datetime | None = None,
    ) -> dict:
        if not await request.app.state.database.ready():
            raise HTTPException(status_code=503, detail="Audit event store is unavailable")
        try:
            async with asyncio.timeout(2):
                items = await platform.audit_events(
                    limit=limit,
                    aggregate_id=aggregate_id,
                    event_type=event_type,
                    since=since,
                )
        except (SQLAlchemyError, TimeoutError) as exc:
            raise HTTPException(status_code=503, detail="Audit events unavailable") from exc
        return {"items": items}

    @app.get("/api/v1/services/topology", tags=["catalog"])
    async def service_topology(request: Request) -> dict:
        if not await request.app.state.database.ready():
            raise HTTPException(status_code=503, detail="Service catalog database is unavailable")
        async with request.app.state.database.session() as session:
            values = await SqlServiceRepository(session).list()
        deps = await platform.dependencies()
        return {
            "services": [
                ServiceResponse(
                    id=item.id.value,
                    name=item.name,
                    owning_team=item.owning_team,
                    edge_path=item.edge_path,
                    critical_path=item.critical_path,
                ).model_dump()
                for item in values
            ],
            "dependencies": deps,
        }

    @app.get("/api/v1/services", response_model=list[ServiceResponse], tags=["catalog"])
    async def services(request: Request) -> list[ServiceResponse]:
        if not await request.app.state.database.ready():
            raise HTTPException(status_code=503, detail="Service catalog database is unavailable")
        async with request.app.state.database.session() as session:
            values = await SqlServiceRepository(session).list()
        return [
            ServiceResponse(
                id=item.id.value,
                name=item.name,
                owning_team=item.owning_team,
                edge_path=item.edge_path,
                critical_path=item.critical_path,
            )
            for item in values
        ]

    @app.get("/api/v1/config/slo", response_model=SLOResponse, tags=["configuration"])
    async def slo_configuration(request: Request) -> SLOResponse:
        slo = request.app.state.settings.slo
        return SLOResponse(
            target=slo.target,
            error_budget_window_days=slo.error_budget_window_days,
            exclusions=list(slo.exclusions),
            low_traffic_policy={
                "minimum_requests": slo.low_traffic.minimum_requests,
                "no_data_is_alert": slo.low_traffic.no_data_is_alert,
            },
            burn_rate_tiers=[
                {
                    "tier": tier.tier,
                    "long_window_minutes": tier.long_window_minutes,
                    "short_window_minutes": tier.short_window_minutes,
                    "threshold": tier.threshold,
                }
                for tier in slo.tiers
            ],
            corrected_specification=True,
        )

    @app.get("/api/v1/system/status", response_model=SystemStatusResponse, tags=["system"])
    async def system_status(request: Request) -> SystemStatusResponse:
        database_ready = await request.app.state.database.ready()
        count = None
        provider_status = "unknown"
        if database_ready:
            async with request.app.state.database.session() as session:
                count = await SqlServiceRepository(session).count()
            provider_status = (await reasoning_status(container))["status"]
        return SystemStatusResponse(
            phase=2,
            environment=request.app.state.settings.environment,
            service_count=count,
            components={
                "api": "implemented",
                "database": "ready" if database_ready else "unavailable",
                "worker": "replay-enabled",
                "telemetry": "implemented",
                "reasoning": provider_status,
                "remediation": "enabled" if container.remediation is not None else "disabled",
            },
        )

    app.include_router(telemetry_router)
    app.include_router(customer_router)
    app.include_router(reliability_router)
    app.include_router(investigation_router)
    app.include_router(agent_router)
    app.include_router(safety_router)
    app.include_router(remediation_router)
    app.include_router(learning_router)
    app.include_router(scenario_lab_router)

    return app
