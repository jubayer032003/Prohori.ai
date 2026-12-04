from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Header, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from prohori.adapters.fixtures.loader import FixtureLoader
from prohori.adapters.persistence.models import EvidenceRow, ObservationRow
from prohori.application.replay import ReplayKeyConflict

router = APIRouter(prefix="/api/v1", tags=["telemetry"])


class ReplayRequest(BaseModel):
    scenario_id: str = Field(pattern=r"^[a-z0-9_-]+$")


def _window(minutes: int) -> tuple[datetime, datetime]:
    end = datetime.now(UTC)
    return end - timedelta(minutes=min(max(minutes, 1), 1440)), end


def _session(row: Any) -> dict[str, Any]:
    return {
        "id": row.id,
        "scenario_id": row.scenario_id,
        "status": row.status,
        "checkpoint": row.checkpoint,
        "emitted_count": row.emitted_count,
        "manifest_checksum": row.manifest_checksum,
        "created_at": row.created_at,
        "started_at": row.started_at,
        "completed_at": row.completed_at,
        "last_error": row.last_error,
    }


@router.get("/telemetry/status")
async def telemetry_status(request: Request) -> dict[str, Any]:
    return {
        "providers": {
            "metrics": request.app.state.settings.metrics_provider,
            "logs": request.app.state.settings.logs_provider,
            "traces": request.app.state.settings.traces_provider,
        },
        "components": await request.app.state.telemetry.status(),
        "query_limit": request.app.state.settings.telemetry_query_limit,
        "fallback": "none",
    }


@router.get("/telemetry/metrics")
async def metrics(
    request: Request, service_id: str, minutes: int = Query(15, ge=1, le=1440)
) -> dict[str, Any]:
    start, end = _window(minutes)
    try:
        return await request.app.state.telemetry.metrics(service_id, start, end)
    except Exception as exc:
        return {
            "source": "prometheus",
            "items": [],
            "gaps": [{"source": "prometheus", "reason": str(exc), "retryable": True}],
        }


@router.get("/telemetry/logs")
async def logs(
    request: Request, service_id: str, minutes: int = Query(15, ge=1, le=1440)
) -> dict[str, Any]:
    start, end = _window(minutes)
    try:
        return await request.app.state.telemetry.logs(service_id, start, end)
    except Exception as exc:
        return {
            "source": "loki",
            "items": [],
            "gaps": [{"source": "loki", "reason": str(exc), "retryable": True}],
        }


@router.get("/telemetry/traces")
async def traces(
    request: Request, service_id: str, minutes: int = Query(15, ge=1, le=1440)
) -> dict[str, Any]:
    start, end = _window(minutes)
    try:
        gateway = request.app.state.telemetry
        result = await gateway.traces(service_id, start, end)
        if result["items"] or result["source"] != "tempo":
            return result
        try:
            async with request.app.state.database.session() as session:
                records = await session.scalars(
                    select(ObservationRow.payload["emitted_trace_id"].astext)
                    .where(
                        ObservationRow.service_id == service_id,
                        ObservationRow.observation_type == "trace",
                        ObservationRow.observed_at.between(start, end),
                        ObservationRow.payload["emitted_trace_id"].astext.is_not(None),
                    )
                    .order_by(ObservationRow.observed_at.desc())
                    .limit(3)
                )
                identities = tuple(dict.fromkeys(records))
        except SQLAlchemyError:
            return result
        found = await gateway.exact_replay_traces(identities)
        if found:
            result = result | {
                "items": found,
                "provenance": "fixture-replay",
                "query_mode": "exact_id",
                "gaps": [{"source": "tempo", "reason": "service search empty", "retryable": True}],
            }
        return result
    except Exception as exc:
        return {
            "source": "tempo",
            "items": [],
            "gaps": [{"source": "tempo", "reason": str(exc), "retryable": True}],
        }


@router.get("/scenarios")
async def scenarios(request: Request) -> list[dict[str, Any]]:
    return FixtureLoader(request.app.state.settings.fixture_root).list()


@router.post("/replay", status_code=202)
async def create_replay(
    payload: ReplayRequest,
    request: Request,
    idempotency_key: str = Header(min_length=8, max_length=128),
) -> dict[str, Any]:
    try:
        return _session(await request.app.state.replay.create(payload.scenario_id, idempotency_key))
    except ReplayKeyConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except (OSError, ValueError, KeyError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/replay")
async def replay_sessions(request: Request) -> list[dict[str, Any]]:
    return [_session(row) for row in await request.app.state.replay.list()]


@router.get("/evidence")
async def evidence(
    request: Request,
    service_id: str | None = None,
    limit: int = Query(100, ge=1, le=200),
) -> dict[str, Any]:
    statement = select(EvidenceRow).order_by(EvidenceRow.occurred_at.desc()).limit(limit)
    if service_id:
        statement = statement.where(EvidenceRow.payload["service_id"].astext == service_id)
    async with request.app.state.database.session() as session:
        rows = list((await session.scalars(statement)).all())
    items = [
        {
            "id": row.id,
            "type": row.evidence_type,
            "source": row.source,
            "locator": row.locator,
            "occurred_at": row.occurred_at,
            "provenance": row.payload.get("provenance", "unknown"),
            "attributes": row.payload.get("attributes", {}),
        }
        for row in rows
    ]
    return {
        "items": items,
        "gaps": []
        if items
        else [
            {"source": "evidence-registry", "reason": "no persisted evidence", "retryable": False}
        ],
    }


@router.get("/correlation/{request_id}")
async def correlation(request_id: str, request: Request) -> dict[str, Any]:
    statement = (
        select(EvidenceRow)
        .where(EvidenceRow.payload["attributes"]["request_id"].astext == request_id)
        .order_by(EvidenceRow.occurred_at)
        .limit(request.app.state.settings.telemetry_query_limit)
    )
    async with request.app.state.database.session() as session:
        rows = list((await session.scalars(statement)).all())
    signal_types = {row.evidence_type for row in rows}
    gaps = [
        {"source": signal, "reason": "missing exact request_id join", "retryable": False}
        for signal in ("metric", "log", "trace")
        if signal not in signal_types
    ]
    return {
        "request_id": request_id,
        "join": "exact",
        "evidence_ids": [row.id for row in rows],
        "trace_ids": sorted(
            {row.payload.get("trace_id") for row in rows if row.payload.get("trace_id")}
        ),
        "emitted_trace_ids": sorted(
            {row.payload["emitted_trace_id"] for row in rows if row.payload.get("emitted_trace_id")}
        ),
        "gaps": gaps,
    }


@router.get("/telemetry/exemplars")
async def telemetry_exemplars(
    request: Request,
    service_id: str,
    metric: str = Query(
        "prohori_exemplar_requests_total", pattern=r"^[a-zA-Z_:][a-zA-Z0-9_:]{0,120}$"
    ),
    minutes: int = Query(15, ge=1, le=1440),
) -> dict[str, Any]:
    start, end = _window(minutes)
    try:
        return await request.app.state.telemetry.query_exemplars(
            service_id, start, end, metric=metric
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        return {
            "source": "prometheus-exemplars",
            "items": [],
            "gaps": [{"source": "prometheus-exemplars", "reason": str(exc), "retryable": True}],
        }
