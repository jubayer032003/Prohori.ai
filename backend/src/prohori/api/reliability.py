from dataclasses import asdict
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from sqlalchemy.exc import OperationalError

from prohori.api.reliability_export import metrics, rules
from prohori.domain.exceptions import ValidationError
from prohori.domain.slo.policy import BurnRateTier

router = APIRouter(prefix="/api/v1", tags=["reliability"])
Identifier = Annotated[str, Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9_-]+$")]


class BurnTierInput(BaseModel):
    tier: int = Field(ge=1, le=4)
    long_window_minutes: int = Field(ge=2, le=43200)
    short_window_minutes: int = Field(ge=1, le=43199)
    threshold: float = Field(gt=0, allow_inf_nan=False)


class PolicyOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")
    minutes: int = Field(default=5, ge=1, le=43200)
    target: float | None = Field(default=None, gt=0, lt=1)
    method: Literal["occurrences", "timeslices"] = "occurrences"
    latency_ms: Decimal = Field(default=Decimal(250), gt=0)
    latency_target: Decimal = Field(default=Decimal("0.99"), gt=0, lt=1)
    merchant_minimum: int = Field(default=10, ge=1)
    slice_minutes: int = Field(default=5, ge=1, le=60)
    slice_target: Decimal = Field(default=Decimal("0.999"), gt=0, lt=1)
    tiers: list[BurnTierInput] | None = Field(default=None, min_length=4, max_length=4)
    budget_days: int | None = Field(default=None, ge=1, le=30)
    minimum: int | None = Field(default=None, ge=1)
    exclusions: (
        tuple[Literal["active_canary_route", "local_rate_limit", "retry_deduplication"], ...] | None
    ) = Field(default=None, max_length=3)
    short_window_error_rate_threshold: float | None = Field(default=None, gt=0, le=1)


class PolicyUpdate(PolicyOptions):
    dry_run: bool = True


class EvaluationRequest(PolicyUpdate):
    service: Identifier
    replay: Identifier | None = None
    route: str | None = Field(default=None, min_length=1, max_length=200)
    end: AwareDatetime | None = None


@router.get("/slo/policy")
async def policy(request: Request) -> dict:
    return asdict(request.app.state.reliability.policy)


@router.get("/slo/monitoring")
async def monitoring(request: Request) -> dict:
    monitor = request.app.state.monitoring
    return {
        **await monitor.store.status(),
        "ingestion_enabled": monitor.ingest,
        "scheduled_services": monitor.services,
        "interval_seconds": monitor.interval.total_seconds(),
        "allowed_lateness_seconds": monitor.lateness.total_seconds(),
    }


@router.get("/slo/policies/{service}")
async def service_policy(request: Request, service: Identifier) -> dict:
    try:
        return await request.app.state.reliability.policy_view(service)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.put("/slo/policies/{service}")
async def update_policy(request: Request, service: Identifier, payload: PolicyUpdate) -> dict:
    options = payload.model_dump(mode="json", exclude={"dry_run"}, exclude_unset=True)
    try:
        return await request.app.state.reliability.set_policy(service, options, payload.dry_run)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (ValueError, ValidationError) as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/slo/counters/{service}")
async def counters(
    request: Request,
    service: Identifier,
    route: str = Query(min_length=1, max_length=200),
    replay: Identifier | None = None,
    end: AwareDatetime | None = None,
) -> dict:
    try:
        return await request.app.state.reliability.counter_evaluation(service, route, end, replay)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (ValueError, ValidationError, OverflowError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (OperationalError, OSError) as exc:
        raise HTTPException(503, {"state": "backend_unavailable"}) from exc


@router.post("/slo/evaluate")
async def evaluate(request: Request, payload: EvaluationRequest) -> dict:
    args = payload.model_dump(exclude_unset=True)
    if payload.tiers is not None:
        args["tiers"] = tuple(BurnRateTier(**tier.model_dump()) for tier in payload.tiers)
    try:
        return await request.app.state.reliability.evaluate_configured(**args)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (ValueError, ValidationError, OverflowError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (OperationalError, OSError) as exc:
        raise HTTPException(503, {"state": "backend_unavailable"}) from exc


@router.get("/slo/evaluations")
async def history(
    request: Request, limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)
) -> list[dict]:
    return await request.app.state.reliability.store.history(limit, offset)


@router.get("/slo/evaluations/{identity}")
async def evaluation(request: Request, identity: Identifier) -> dict:
    record = await request.app.state.reliability.store.evaluation(identity)
    if record is None:
        raise HTTPException(404, "Evaluation unavailable")
    return record


@router.get("/slo/evaluations/{identity}/rules")
async def export_rules(request: Request, identity: Identifier) -> dict:
    record = await request.app.state.reliability.store.evaluation(identity)
    if record is None:
        raise HTTPException(404, "Evaluation unavailable")
    if record["route"] or record["replay"] or record["window"]["state"] == "not_applicable":
        raise HTTPException(422, "Export requires an edge-service live evaluation")
    return rules(record["service"], record["policy_version"], record["policy"]["tiers"])


@router.get("/slo/prometheus", include_in_schema=False)
async def scrape(request: Request) -> Response:
    rows = await request.app.state.reliability.store.latest_live()
    return Response(metrics(rows), media_type=CONTENT_TYPE_LATEST)


@router.get("/incidents")
async def incidents(
    request: Request, limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)
) -> list[dict]:
    return await request.app.state.reliability.store.incidents(limit, offset)


@router.get("/incidents/{identity}")
async def incident(request: Request, identity: Identifier) -> dict:
    store = request.app.state.reliability.store
    record = await store.incident(identity)
    if record is None:
        raise HTTPException(404, "Incident unavailable")
    return {**record, "evaluation": await store.evaluation(record["evaluation_id"])}


@router.get("/evidence/{identity}")
async def evidence(request: Request, identity: Identifier) -> dict:
    record = await request.app.state.reliability.store.evidence(identity)
    if record is None:
        raise HTTPException(404, "Evidence unavailable")
    return record
