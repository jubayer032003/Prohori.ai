from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware

from prohori.adapters.persistence import Database, SqlServiceRepository
from prohori.api.schemas import (
    HealthResponse,
    ReadinessResponse,
    ServiceResponse,
    SLOResponse,
    SystemStatusResponse,
)
from prohori.config import Settings, get_settings


def create_app(settings: Settings | None = None, database: Database | None = None) -> FastAPI:
    resolved = settings or get_settings()
    resolved_database = database or Database(resolved.database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.database = resolved_database
        yield
        await resolved_database.close()

    app = FastAPI(
        title="PROHORI.AI API",
        version="0.1.0",
        description="Autonomous Incident Intelligence & Safe Remediation - Phase 1 foundation",
        lifespan=lifespan,
    )
    app.state.database = resolved_database
    app.state.settings = resolved
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "OPTIONS"],
        allow_headers=["*"],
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
        database_ready = await request.app.state.database.ready()
        response = ReadinessResponse(
            ready=database_ready,
            dependencies={"database": "ready" if database_ready else "unavailable"},
        )
        if not database_ready:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=response.model_dump(),
            )
        return response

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
        if database_ready:
            async with request.app.state.database.session() as session:
                count = await SqlServiceRepository(session).count()
        return SystemStatusResponse(
            phase=1,
            environment=request.app.state.settings.environment,
            service_count=count,
            components={
                "api": "implemented",
                "database": "ready" if database_ready else "unavailable",
                "worker": "entry-point-only",
                "telemetry": "not-yet-configured",
                "reasoning": "not-yet-configured",
                "remediation": "not-yet-configured",
            },
        )

    return app
