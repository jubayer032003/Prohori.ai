import asyncio
from datetime import UTC, datetime

from sqlalchemy.dialects.postgresql import insert

from prohori.adapters.persistence.database import Database
from prohori.adapters.persistence.models import ServiceDependencyRow, ServiceRow
from prohori.config import get_settings

SERVICES = (
    ("gateway-edge", "Edge gateway", "TEAM-PLATFORM", True, True),
    ("payments-api", "Payments API", "TEAM-PAYMENTS", True, True),
    ("ledger-service", "Ledger core", "TEAM-LEDGER", True, True),
    ("settlement-service", "Settlement", "TEAM-SETTLEMENT", False, False),
    ("kyc-service", "Identity and KYC", "TEAM-RISK", True, True),
    ("notification-service", "Notifications", "TEAM-PLATFORM", False, False),
    ("fx-rates-service", "FX rates", "TEAM-PLATFORM", True, True),
    ("fx-rates-cache", "FX rates cache", "TEAM-PLATFORM", False, False),
)

DEPENDENCIES = (
    ("gateway-edge", "payments-api", "edge-payment", True),
    ("payments-api", "ledger-service", "ledger-write", True),
    ("payments-api", "kyc-service", "kyc-authorisation", True),
    ("payments-api", "fx-rates-service", "fx-rate", True),
    ("payments-api", "notification-service", "notification-fanout", False),
)


async def seed(database: Database) -> None:
    now = datetime.now(UTC)
    async with database.session() as session, session.begin():
        for service_id, name, team, edge_path, critical_path in SERVICES:
            statement = insert(ServiceRow).values(
                id=service_id,
                name=name,
                owning_team=team,
                edge_path=edge_path,
                critical_path=critical_path,
                created_at=now,
            )
            await session.execute(
                statement.on_conflict_do_update(
                    index_elements=[ServiceRow.id],
                    set_={
                        "name": statement.excluded.name,
                        "owning_team": statement.excluded.owning_team,
                        "edge_path": statement.excluded.edge_path,
                        "critical_path": statement.excluded.critical_path,
                    },
                )
            )
        for upstream, downstream, route, user_visible in DEPENDENCIES:
            statement = insert(ServiceDependencyRow).values(
                upstream_id=upstream,
                downstream_id=downstream,
                route=route,
                user_visible=user_visible,
            )
            await session.execute(
                statement.on_conflict_do_update(
                    index_elements=[
                        ServiceDependencyRow.upstream_id,
                        ServiceDependencyRow.downstream_id,
                        ServiceDependencyRow.route,
                    ],
                    set_={"user_visible": statement.excluded.user_visible},
                )
            )


async def main() -> None:
    database = Database(get_settings().database_url)
    try:
        await seed(database)
    finally:
        await database.close()


if __name__ == "__main__":
    asyncio.run(main())
