import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

EXPECTED_SCHEMA = "20261205_0011"


class Database:
    def __init__(self, url: str) -> None:
        self.engine: AsyncEngine = create_async_engine(url, pool_pre_ping=True)
        self.session_factory = async_sessionmaker(self.engine, expire_on_commit=False)

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        async with self.session_factory() as session:
            yield session

    async def ready(self) -> bool:
        try:
            async with self.engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
            return True
        except Exception:
            return False

    async def schema_status(self) -> str:
        try:
            async with asyncio.timeout(0.8), self.engine.connect() as connection:
                # to_regclass keeps a clean uninitialized database distinct from an outage.
                result = await connection.scalar(text("SELECT to_regclass('alembic_version')"))
                if result is None:
                    return "migration_required"
                versions = (
                    await connection.scalars(text("SELECT version_num FROM alembic_version"))
                ).all()
                return "ready" if versions == [EXPECTED_SCHEMA] else "migration_required"
        except (TimeoutError, OSError, SQLAlchemyError):
            return "unavailable"

    async def close(self) -> None:
        await self.engine.dispose()
