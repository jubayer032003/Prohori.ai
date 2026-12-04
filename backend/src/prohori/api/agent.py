from collections.abc import Awaitable
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from prohori.api.investigation import Key, Token, demo_actor
from prohori.api.reliability import Identifier
from prohori.application.agent.runtime import AgentRuntime
from prohori.application.agent.tools import ToolRefusal, catalog
from prohori.domain.agent import OperatorDecision
from prohori.domain.exceptions import InvalidTransition
from prohori.domain.value_objects import AutonomyLevel

router = APIRouter(prefix="/api/v1", tags=["agent"])
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=10000)]


class StartInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dry_run: bool = False


class AgentStartInput(StartInput):
    reasoning_mode: (
        Literal[
            "deterministic",
            "live_ai",
            "fault:mixed",
            "fault:loop",
            "fault:prompt-injection",
        ]
        | None
    ) = None


class VersionedInput(StartInput):
    version: int = Field(ge=0)


class AutonomyInput(VersionedInput):
    autonomy: AutonomyLevel


class ReasonInput(VersionedInput):
    rationale: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=8, max_length=500)
    ]


class CheckpointInput(ReasonInput):
    session_id: Identifier
    action: Literal["approve", "reject", "correct", "request_evidence"]
    candidate_id: Identifier | None = None


def runtime(request: Request) -> AgentRuntime:
    return request.app.state.agent


async def command(operation: Awaitable[dict]) -> dict:
    try:
        return await operation
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (InvalidTransition, ToolRefusal) as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get("/agent/status")
async def status(request: Request) -> dict:
    agent = runtime(request)
    return {
        "controls": await agent.store.controls(agent.autonomy),
        "providers": await agent.providers(),
        "automatic_severities": agent.automatic,
    }


@router.get("/agent/providers")
async def providers(request: Request) -> dict:
    return await runtime(request).providers()


@router.get("/agent/tools")
async def tools(request: Request) -> dict:
    agent = runtime(request)
    control = await agent.store.controls(agent.autonomy)
    level = AutonomyLevel(control["effective_autonomy"])
    allowed = {
        entry["name"]
        for entry in catalog(level, agent.limits.result_limit, agent.limits.tool_seconds)
    }
    return {
        "items": [
            entry | {"permitted": entry["name"] in allowed and not control["stopped"]}
            for entry in catalog(
                level, agent.limits.result_limit, agent.limits.tool_seconds, all_tools=True
            )
        ]
    }


@router.post("/incidents/{incident_id}/agent/start", status_code=202)
async def start(
    request: Request,
    incident_id: Identifier,
    payload: AgentStartInput,
    _key: Key,
    token: Token = None,
) -> dict:
    actor = demo_actor(request, token)
    if (
        payload.reasoning_mode
        and payload.reasoning_mode.startswith("fault:")
        and request.app.state.settings.environment != "development"
    ):
        raise HTTPException(403, "Fault reasoning is available only in development")
    return await command(
        runtime(request).start(
            incident_id, actor, payload.dry_run, reasoning_mode=payload.reasoning_mode
        )
    )


@router.get("/agent/sessions")
async def sessions(request: Request, limit: Limit = 30, offset: Offset = 0) -> list[dict]:
    return await runtime(request).store.list_sessions(limit, offset)


@router.get("/agent/sessions/{identity}")
async def session(request: Request, identity: Identifier) -> dict:
    found = await runtime(request).store.get(identity)
    if found is None:
        raise HTTPException(404, "Agent session unavailable")
    return found


@router.get("/agent/sessions/{identity}/trajectory")
async def trajectory(
    request: Request, identity: Identifier, limit: Limit = 100, offset: Offset = 0
) -> list[dict]:
    await session(request, identity)
    return await runtime(request).store.trajectory(identity, limit, offset)


@router.get("/agent/sessions/{identity}/checkpoints")
async def checkpoints(request: Request, identity: Identifier) -> list[dict]:
    result = await session(request, identity)
    return [result["checkpoint"]] if result["checkpoint"] else []


@router.post("/agent/sessions/{identity}/cancel")
async def cancel(
    request: Request, identity: Identifier, payload: ReasonInput, key: Key, token: Token = None
) -> dict:
    actor = demo_actor(request, token)
    agent = runtime(request)
    return await command(
        agent.store.cancel(
            identity,
            OperatorDecision(
                payload.version, "cancel", payload.rationale, actor, key, dry_run=payload.dry_run
            ),
            agent.clock.now(),
        )
    )


@router.post("/agent/checkpoints/{identity}/respond")
async def checkpoint(
    request: Request, identity: Identifier, payload: CheckpointInput, key: Key, token: Token = None
) -> dict:
    actor = demo_actor(request, token)
    if (payload.action == "correct") != bool(payload.candidate_id):
        raise HTTPException(422, "Only correction accepts and requires a candidate ID")
    return await command(
        runtime(request).respond(
            payload.session_id,
            identity,
            OperatorDecision(
                payload.version,
                payload.action,
                payload.rationale,
                actor,
                key,
                payload.candidate_id,
                payload.dry_run,
            ),
        )
    )


@router.get("/agent/autonomy")
async def autonomy(request: Request) -> dict:
    agent = runtime(request)
    return await agent.store.controls(agent.autonomy)


@router.put("/agent/autonomy")
async def update_autonomy(
    request: Request, payload: AutonomyInput, key: Key, token: Token = None
) -> dict:
    actor = demo_actor(request, token)
    agent = runtime(request)
    await agent.store.controls(agent.autonomy)
    return await command(
        agent.store.change_controls(
            payload.version, payload.autonomy, None, actor, key, payload.dry_run, agent.clock.now()
        )
    )


@router.post("/agent/kill-switch/{action}")
async def kill_switch(
    request: Request,
    action: Literal["activate", "deactivate"],
    payload: VersionedInput,
    key: Key,
    token: Token = None,
) -> dict:
    actor = demo_actor(request, token)
    agent = runtime(request)
    await agent.store.controls(agent.autonomy)
    return await command(
        agent.store.change_controls(
            payload.version,
            None,
            action == "activate",
            actor,
            key,
            payload.dry_run,
            agent.clock.now(),
        )
    )
