from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import StringConstraints

from prohori.api.agent import StartInput, VersionedInput, command
from prohori.api.investigation import Key, Token, demo_actor
from prohori.api.reliability import Identifier

router = APIRouter(prefix="/api/v1/remediation", tags=["development remediation"])


class ExecuteInput(StartInput):
    accelerated_replay: bool = False


class ReviewInput(VersionedInput):
    action: Literal["approve", "reject", "cancel", "close"]
    rationale: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=8, max_length=500)
    ]


def service(request):
    value = request.app.state.remediation
    if value is None:
        raise HTTPException(503, "Development remediation simulator is disabled")
    return value


@router.get("/status")
async def status(request: Request) -> dict:
    return {
        "enabled": request.app.state.remediation is not None,
        "provenance": "postgres-simulated",
    }


@router.post("/authorizations/{identity}/execute", status_code=202)
async def execute(
    request: Request, identity: Identifier, payload: ExecuteInput, key: Key, token: Token = None
) -> dict:
    actor = demo_actor(request, token)
    return await command(
        service(request).enqueue(
            identity,
            actor,
            payload.dry_run,
            key,
            accelerated_replay=payload.accelerated_replay,
        )
    )


@router.get("/sagas")
async def sagas(
    request: Request,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0, le=10000)] = 0,
) -> list[dict]:
    return await service(request).list(limit, offset) if request.app.state.remediation else []


@router.get("/sagas/{identity}")
async def detail(request: Request, identity: Identifier) -> dict:
    return await command(service(request).detail(identity))


@router.post("/sagas/{identity}/review")
async def review(
    request: Request, identity: Identifier, payload: ReviewInput, key: Key, token: Token = None
) -> dict:
    actor = demo_actor(request, token)
    return await command(
        service(request).review(
            identity,
            payload.version,
            payload.action,
            actor,
            payload.rationale,
            key,
            payload.dry_run,
        )
    )
