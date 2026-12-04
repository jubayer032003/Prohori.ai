from typing import Protocol

from prohori.domain.entities.models import Incident
from prohori.domain.exceptions import InvalidTransition
from prohori.domain.ports.contracts import Clock


class AttributionStartStore(Protocol):
    async def begin_attribution(self, incident_id: str, actor: str, clock: Clock) -> Incident: ...


class StartInvestigation:
    """Internal implementation of the Phase 4 incident command boundary."""

    def __init__(self, store: AttributionStartStore, clock: Clock) -> None:
        self.store = store
        self.clock = clock

    async def handle(self, incident_id: str, command: str, actor: str) -> Incident:
        if command != "begin_attribution":
            raise InvalidTransition("Unsupported incident command")
        if not actor.strip() or len(actor) > 200:
            raise ValueError("A bounded actor identity is required")
        return await self.store.begin_attribution(incident_id, actor, self.clock)
