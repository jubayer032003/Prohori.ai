from sqlalchemy import String
from sqlalchemy.dialects.postgresql import JSONB, insert
from sqlalchemy.orm import Mapped, mapped_column

from prohori.adapters.persistence.agent_models import AgentBase
from prohori.application.agent.tools import fingerprint


class SimulatedTargetRow(AgentBase):
    __tablename__ = "simulated_targets"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    revision: Mapped[str] = mapped_column(String(64))
    data: Mapped[dict] = mapped_column(JSONB)


def value_at(configuration: dict, path: tuple[str, ...]):
    value = configuration
    for segment in path:
        if not isinstance(value, dict):
            return None
        value = value.get(segment)
    return value


class SqlSimulatedTargets:
    def __init__(self, database, clock, fallback=None):
        self.database, self.clock, self.fallback = database, clock, fallback

    async def read(self, target: dict) -> dict | None:
        async with self.database.session() as session:
            result = await self.read_in(session, target)
        return (
            result
            if result is not None or self.fallback is None
            else await self.fallback.read(target)
        )

    async def read_in(self, session, target, *, lock=False):
        row = await session.get(SimulatedTargetRow, fingerprint(target), with_for_update=lock)
        if row is None or row.data["target"] != target:
            return None
        return {
            "target": target,
            "revision": row.revision,
            "observed_at": self.clock.now(),
            "changed_at": self._at(row.data["changed_at"]),
            "actor_type": row.data["actor_type"],
            "emergency": row.data["emergency"],
            "change_message": row.data.get("change_message", ""),
            "owner": row.data.get("owner", "gitops"),
            "source": row.data.get("source", "git"),
            "drift": row.data["drift"],
            "reconciling": row.data.get("reconciling", False),
            "sync_allowed": row.data["sync_allowed"],
            "scope": row.data["scope"],
            "provenance": "postgres-simulated",
            "fields": {
                ".".join(path): value_at(row.data["applied"], path)
                for path in (
                    ("spec", "trafficPolicy", "connectionPool", "tcp", "maxConnections"),
                    ("spec", "trafficPolicy", "connectionPool", "http", "http1MaxPendingRequests"),
                )
            },
        }

    @staticmethod
    def _at(value):
        from datetime import datetime

        return datetime.fromisoformat(value)

    async def seed(
        self, target, configuration, revision, changed_at, *, emergency=False, sync_failure=False
    ):
        """Create a simulator target once. Loading a fixture cannot overwrite it."""
        identity = fingerprint(target)
        data = {
            "target": target,
            "applied": configuration,
            "desired": configuration,
            "desired_revision": revision,
            "changed_at": changed_at.isoformat(),
            "actor_type": "automation",
            "emergency": emergency,
            "change_message": "",
            "owner": "gitops",
            "source": "git",
            "drift": False,
            "reconciling": False,
            "sync_allowed": True,
            "scope": [target["service"]],
            "sync_failure": sync_failure,
            "owner_saga": None,
        }
        async with self.database.session() as session, session.begin():
            await session.execute(
                insert(SimulatedTargetRow)
                .values(id=identity, revision=revision, data=data)
                .on_conflict_do_nothing()
            )

    async def initialize_scenario_target(
        self,
        target: dict,
        configuration: dict,
        revision: str,
        changed_at,
        *,
        actor_type: str = "automation",
        emergency: bool = False,
        change_message: str = "",
        owner: str = "gitops",
        source: str = "git",
        drift: bool = False,
        reconciling: bool = False,
        sync_allowed: bool = True,
        sync_failure: bool = False,
    ) -> None:
        """Initialize or reset an unowned disposable scenario target for repeatable demos."""
        identity = fingerprint(target)
        data = {
            "target": target,
            "applied": configuration,
            "desired": configuration,
            "desired_revision": revision,
            "changed_at": changed_at.isoformat(),
            "actor_type": actor_type,
            "emergency": emergency,
            "change_message": change_message,
            "owner": owner,
            "source": source,
            "drift": drift,
            "reconciling": reconciling,
            "sync_allowed": sync_allowed,
            "scope": [target["service"]],
            "sync_failure": sync_failure,
            "owner_saga": None,
        }
        async with self.database.session() as session, session.begin():
            existing = await session.get(SimulatedTargetRow, identity, with_for_update=True)
            if existing is None:
                session.add(SimulatedTargetRow(id=identity, revision=revision, data=data))
            elif existing.data.get("owner_saga") is not None:
                raise ValueError(
                    "Simulator target is currently owned by an active remediation Saga"
                )
            else:
                existing.revision = revision
                existing.data = data
