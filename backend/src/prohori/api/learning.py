"""API endpoints for operational learning, knowledge library, retrievals, and R14 evaluations."""

from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, StringConstraints

from prohori.api.investigation import demo_actor
from prohori.api.reliability import Identifier
from prohori.domain.exceptions import InvalidTransition, ValidationError

router = APIRouter(prefix="/api/v1/learning", tags=["learning"])
Key = Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)]
Token = Annotated[str | None, Header(alias="X-Operator-Token", max_length=512)]


class InvalidateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rationale: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=8, max_length=500)
    ]


@router.get("/corrections")
async def corrections(
    request: Request,
    service: str | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[dict]:
    items = await request.app.state.learning.list_corrections(limit=limit, service=service)
    return [asdict(item) for item in items]


@router.get("/summary")
async def summary(request: Request) -> dict:
    return await request.app.state.learning.summary_dict()


@router.get("/knowledge")
async def knowledge_list(
    request: Request,
    eligibility: str | None = None,
    mechanism: str | None = None,
    kind: str | None = None,
    offset: Annotated[int, Query(ge=0, le=5000)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> dict:
    items = await request.app.state.learning.list_knowledge(
        limit=limit,
        offset=offset,
        eligibility=eligibility,
        mechanism=mechanism,
        kind=kind,
    )
    return {
        "items": [asdict(item) for item in items],
        "count": len(items),
        "offset": offset,
        "limit": limit,
    }


@router.get("/knowledge/{identity}")
async def knowledge_detail(request: Request, identity: Identifier) -> dict:
    item = await request.app.state.learning.get_knowledge(identity)
    if item is None:
        raise HTTPException(404, "Operational knowledge entry unavailable")
    return item


@router.post("/knowledge/{identity}/invalidate")
async def knowledge_invalidate(
    request: Request,
    identity: Identifier,
    payload: InvalidateInput,
    _key: Key,
    token: Token = None,
) -> dict:
    actor = demo_actor(request, token)
    try:
        return await request.app.state.learning.invalidate_knowledge(
            identity, actor=actor, rationale=payload.rationale
        )
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except InvalidTransition as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/retrievals")
async def retrievals(
    request: Request,
    incident_id: str | None = None,
    knowledge_id: str | None = None,
    outcome: str | None = None,
    offset: Annotated[int, Query(ge=0, le=5000)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> dict:
    items = await request.app.state.learning.list_retrievals(
        limit=limit,
        offset=offset,
        incident_id=incident_id,
        knowledge_id=knowledge_id,
        outcome=outcome,
    )
    return {"items": items, "count": len(items), "offset": offset, "limit": limit}


@router.get("/evaluations")
async def evaluations(
    request: Request,
    offset: Annotated[int, Query(ge=0, le=1000)] = 0,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> dict:
    items = await request.app.state.learning.list_evaluations(limit=limit, offset=offset)
    return {"items": items, "count": len(items), "offset": offset, "limit": limit}


@router.get("/evaluations/{identity}")
async def evaluation_detail(request: Request, identity: Identifier) -> dict:
    item = await request.app.state.learning.get_evaluation(identity)
    if item is None:
        raise HTTPException(404, "Learning evaluation run unavailable")
    return item


@router.post("/evaluations", status_code=201)
async def run_evaluation(
    request: Request,
    key: Key,
    token: Token = None,
) -> dict:
    actor = demo_actor(request, token)
    return await request.app.state.learning.run_evaluation(actor=actor, key=key)


@router.get("/metrics")
async def learning_metrics(request: Request) -> dict:
    return await request.app.state.learning.metrics_snapshot()


@router.get("/incidents/{incident_id}/post-incident-review")
async def post_incident_review(request: Request, incident_id: Identifier) -> dict:
    review = await request.app.state.learning.post_incident_review(incident_id)
    if review is None:
        raise HTTPException(404, "Incident unavailable")
    return review
