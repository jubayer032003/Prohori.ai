from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request
from pydantic import StringConstraints

from prohori.api.agent import StartInput, VersionedInput, command
from prohori.api.investigation import Key, Token, demo_actor
from prohori.api.reliability import Identifier
from prohori.application.safety_authority import POLICY

router = APIRouter(prefix="/api/v1", tags=["operational safety"])


class ApprovalInput(VersionedInput):
    action: Literal["approve", "reject", "revoke"]
    rationale: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=8, max_length=500)
    ]


class ProposalInput(StartInput):
    agent_session_id: Identifier | None = None


@router.get("/safety/policies")
async def policies() -> dict:
    return {
        "version": POLICY,
        "action": "restore_prior_fields",
        "approval_required": True,
        "execution_available": False,
        "mandatory_order": [
            "human_recency",
            "emergency",
            "self_heal_ownership",
            "sync_window",
            "idempotency",
            "blast_radius",
            "autonomy",
            "approval",
        ],
    }


@router.post("/incidents/{incident}/remediation-proposals", status_code=201)
async def propose(
    request: Request, incident: Identifier, payload: ProposalInput, key: Key, token: Token = None
) -> dict:
    actor = demo_actor(request, token)
    await request.app.state.agent.store.controls(request.app.state.agent.autonomy)
    return await command(
        request.app.state.safety.start(
            incident, actor, key, payload.dry_run, payload.agent_session_id
        )
    )


@router.get("/safety/evaluations")
@router.get("/incidents/{incident}/remediation-proposals")
async def evaluations(
    request: Request,
    incident: Identifier | None = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0, le=10000)] = 0,
) -> list[dict]:
    return await request.app.state.safety.list(incident, limit, offset)


@router.post("/remediation-proposals/{identity}/evaluate")
async def evaluate(
    request: Request, identity: Identifier, payload: StartInput, _key: Key, token: Token = None
) -> dict:
    demo_actor(request, token)
    return await command(request.app.state.safety.update(identity, dry_run=payload.dry_run))


@router.get("/safety/evaluations/{identity}")
async def history(request: Request, identity: Identifier) -> dict:
    return await command(request.app.state.safety.history(identity))


@router.post("/remediation-proposals/{identity}/approval")
async def approve(
    request: Request, identity: Identifier, payload: ApprovalInput, key: Key, token: Token = None
) -> dict:
    actor = demo_actor(request, token)
    return await command(
        request.app.state.safety.update(
            identity,
            version=payload.version,
            action=payload.action,
            key=key,
            actor=actor,
            rationale=payload.rationale,
            dry_run=payload.dry_run,
        )
    )
