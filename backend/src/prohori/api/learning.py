"""API endpoints for the minimal Learn stage (R14)."""

from dataclasses import asdict

from fastapi import APIRouter, Query, Request

router = APIRouter(prefix="/api/v1/learning", tags=["learning"])


@router.get("/corrections")
async def corrections(
    request: Request,
    service: str | None = None,
    limit: int = Query(50, ge=1, le=200),
) -> list[dict]:
    items = await request.app.state.learning.list_corrections(limit=limit, service=service)
    return [asdict(item) for item in items]


@router.get("/summary")
async def summary(request: Request) -> dict:
    return await request.app.state.learning.summary_dict()
