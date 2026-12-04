"""Scenario Lab API endpoints for catalog, readiness, launch, and execution details."""

from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from prohori.api.investigation import Key, Token, demo_actor

router = APIRouter(prefix="/api/v1/scenario-lab", tags=["scenario-lab"])


class LaunchScenarioInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scenario_id: str = Field(min_length=1, max_length=10, pattern=r"^[A-Ra-r]$")
    reasoning_mode: Literal["deterministic", "live_ai"] = "deterministic"


@router.get("/catalog")
async def catalog(request: Request) -> list[dict]:
    return await request.app.state.scenario_lab.catalog()


@router.get("/readiness")
async def readiness(request: Request) -> dict:
    return await request.app.state.scenario_lab.readiness(request.app.state.container)


@router.get("/runs")
async def list_runs(request: Request, limit: int = 30) -> list[dict]:
    return await request.app.state.scenario_lab.list_runs(min(max(limit, 1), 100))


@router.post("/runs", status_code=202)
async def launch_run(
    request: Request,
    payload: LaunchScenarioInput,
    key: Key,
    token: Token = None,
) -> dict:
    actor = demo_actor(request, token)
    try:
        return await request.app.state.scenario_lab.launch(
            payload.scenario_id.upper(), payload.reasoning_mode, actor, key
        )
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/runs/{run_id}")
async def run_detail(request: Request, run_id: str) -> dict:
    try:
        return await request.app.state.scenario_lab.detail(run_id)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
