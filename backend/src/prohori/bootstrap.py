from dataclasses import dataclass

from prohori.adapters.persistence import Database
from prohori.config import Settings, get_settings


@dataclass(slots=True)
class Container:
    settings: Settings
    database: Database


def build_container(settings: Settings | None = None) -> Container:
    resolved = settings or get_settings()
    return Container(settings=resolved, database=Database(resolved.database_url))
