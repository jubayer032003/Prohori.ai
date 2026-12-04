"""PostgreSQL persistence for Scenario Lab execution runs."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, String, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from prohori.adapters.persistence.agent_models import AgentBase
from prohori.adapters.persistence.database import Database


class ScenarioRunRow(AgentBase):
    __tablename__ = "scenario_runs"
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    scenario_id: Mapped[str] = mapped_column(String(40), index=True)
    status: Mapped[str] = mapped_column(String(30), index=True)
    reasoning_mode: Mapped[str] = mapped_column(String(40))
    replay_session_id: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    data: Mapped[dict[str, Any]] = mapped_column(JSONB)


def public_run(row: ScenarioRunRow) -> dict[str, Any]:
    return {
        "id": row.id,
        "scenario_id": row.scenario_id,
        "status": row.status,
        "reasoning_mode": row.reasoning_mode,
        "replay_session_id": row.replay_session_id,
        "created_at": row.created_at.isoformat(),
        "updated_at": row.updated_at.isoformat(),
        **row.data,
    }


class SqlScenarioStore:
    def __init__(self, database: Database) -> None:
        self.database = database

    async def create(
        self,
        *,
        run_id: str,
        scenario_id: str,
        status: str,
        reasoning_mode: str,
        replay_session_id: str,
        now: datetime,
        data: dict[str, Any],
    ) -> dict[str, Any]:
        row = ScenarioRunRow(
            id=run_id,
            scenario_id=scenario_id,
            status=status,
            reasoning_mode=reasoning_mode,
            replay_session_id=replay_session_id,
            created_at=now,
            updated_at=now,
            data=data,
        )
        async with self.database.session() as session, session.begin():
            session.add(row)
        return public_run(row)

    async def get(self, run_id: str) -> dict[str, Any] | None:
        async with self.database.session() as session:
            row = await session.get(ScenarioRunRow, run_id)
            return public_run(row) if row else None

    async def find_by_key(self, idempotency_key: str) -> dict[str, Any] | None:
        async with self.database.session() as session:
            row = await session.scalar(
                select(ScenarioRunRow).where(
                    ScenarioRunRow.data["idempotency_key"].astext == idempotency_key
                )
            )
            return public_run(row) if row else None

    async def list_runs(self, limit: int = 30) -> list[dict[str, Any]]:
        async with self.database.session() as session:
            rows = list(
                (
                    await session.scalars(
                        select(ScenarioRunRow)
                        .order_by(ScenarioRunRow.created_at.desc(), ScenarioRunRow.id)
                        .limit(limit)
                    )
                ).all()
            )
            return [public_run(row) for row in rows]

    async def latest_by_scenario(self) -> dict[str, dict[str, Any]]:
        runs = await self.list_runs(limit=100)
        latest: dict[str, dict[str, Any]] = {}
        for item in runs:
            latest.setdefault(item["scenario_id"], item)
        return latest

    async def active_runs(self) -> list[dict[str, Any]]:
        async with self.database.session() as session:
            rows = list(
                (
                    await session.scalars(
                        select(ScenarioRunRow)
                        .where(
                            ScenarioRunRow.status.in_(
                                ("replaying", "investigating", "agent_running", "awaiting_human")
                            )
                        )
                        .order_by(ScenarioRunRow.updated_at, ScenarioRunRow.id)
                        .limit(20)
                    )
                ).all()
            )
            return [public_run(row) for row in rows]

    async def update(
        self,
        run_id: str,
        *,
        status: str | None = None,
        now: datetime,
        updates: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        async with self.database.session() as session, session.begin():
            row = await session.get(ScenarioRunRow, run_id, with_for_update=True)
            if row is None:
                return None
            if status is not None:
                row.status = status
            row.updated_at = now
            if updates:
                row.data = row.data | updates
            return public_run(row)
