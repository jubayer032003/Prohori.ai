from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from prohori.adapters.persistence.models import ServiceRow
from prohori.domain.entities.models import Service
from prohori.domain.value_objects import ServiceId


class SqlServiceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list(self) -> tuple[Service, ...]:
        rows = (await self._session.execute(select(ServiceRow).order_by(ServiceRow.id))).scalars()
        return tuple(
            Service(
                id=ServiceId(row.id),
                name=row.name,
                owning_team=row.owning_team,
                edge_path=row.edge_path,
                critical_path=row.critical_path,
                application_id=row.application_id,
                logical_name=row.logical_name,
                environment=row.environment,
            )
            for row in rows
        )

    async def count(self) -> int:
        return len(await self.list())
