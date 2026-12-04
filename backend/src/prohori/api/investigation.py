from secrets import compare_digest
from typing import Annotated, Literal

from fastapi import APIRouter, Header, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from prohori.api.reliability import Identifier
from prohori.application.investigation import InvestigateIncident, Review
from prohori.domain.exceptions import InvalidTransition, ValidationError

router = APIRouter(prefix="/api/v1", tags=["investigation"])
Key = Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)]
Token = Annotated[str | None, Header(alias="X-Operator-Token", max_length=512)]


class StartInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dry_run: bool = False


class ReviewInput(StartInput):
    version: int = Field(ge=1)
    candidate_id: Identifier | None = None
    rationale: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=8, max_length=1000)
    ]


def service(request: Request) -> InvestigateIncident:
    return request.app.state.investigations


def demo_actor(request: Request, token: str | None) -> str:
    settings = request.app.state.settings
    configured = settings.investigation_demo_token
    if (
        settings.environment != "development"
        or configured is None
        or len(configured.get_secret_value()) < 20
    ):
        raise HTTPException(403, "Demo operator commands are disabled")
    if not token or not compare_digest(token.encode(), configured.get_secret_value().encode()):
        raise HTTPException(403, "Operator authorization required")
    return "demo-operator"


@router.post("/incidents/{incident_id}/investigate", status_code=202)
async def start(request: Request, incident_id: Identifier, payload: StartInput, _key: Key) -> dict:
    try:
        return await service(request).start(incident_id, payload.dry_run)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except InvalidTransition as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get("/incidents/{incident_id}/investigations")
async def history(request: Request, incident_id: Identifier) -> list[dict]:
    result = await service(request).history(incident_id)
    return [result] if result else []


@router.get("/investigations/{identity}")
async def detail(request: Request, identity: Identifier) -> dict:
    result = await service(request).detail(identity)
    if result is None:
        raise HTTPException(404, "Investigation unavailable")
    return result


@router.get("/investigations/{identity}/{section}")
async def section_view(
    request: Request,
    identity: Identifier,
    section: Literal["evidence", "changes", "candidates", "graph"],
    offset: Annotated[int, Query(ge=0, le=10000)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 40,
) -> dict:
    result = await detail(request, identity)
    package = result.get("correlation", {})
    items = {
        "evidence": package.get("signals", []),
        "changes": package.get("changes", []),
        "candidates": result.get("decision", {}).get("candidates", []),
        "graph": result.get("graph", package.get("links", [])),
    }[section]
    return {
        "items": items[offset : offset + limit],
        "total": len(items),
        "gaps": package.get("gaps", []),
    }


@router.get("/incidents/{incident_id}/attribution")
async def attribution(request: Request, incident_id: Identifier) -> dict:
    result = await service(request).history(incident_id)
    if result is None:
        raise HTTPException(404, "Investigation unavailable")
    return {
        key: result[key] for key in ("status", "version", "decision", "reviews") if key in result
    }


@router.post("/incidents/{incident_id}/attribution/{action}")
async def review(
    request: Request,
    incident_id: Identifier,
    action: Literal["confirm", "correct", "reject", "request_evidence"],
    payload: ReviewInput,
    key: Key,
    token: Token = None,
) -> dict:
    actor = demo_actor(request, token)
    if (action == "correct") != bool(payload.candidate_id):
        raise HTTPException(422, "Only correction accepts and requires a candidate ID")
    investigation = service(request)
    try:
        return await investigation.review(
            incident_id,
            Review(
                payload.version,
                action,
                payload.candidate_id,
                actor,
                "operator",
                payload.rationale,
                key,
                payload.dry_run,
            ),
        )
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except InvalidTransition as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(422, str(exc)) from exc
