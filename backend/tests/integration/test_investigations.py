import asyncio
import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import delete, select

from prohori.adapters.persistence.database import Database
from prohori.adapters.persistence.investigation import SqlInvestigationStore
from prohori.adapters.persistence.models import (
    EventStoreRow,
    IncidentProjectionRow,
    IncidentRow,
    InvestigationRow,
    OutboxRow,
    ServiceRow,
)
from prohori.adapters.persistence.reliability import SqlReliabilityStore
from prohori.adapters.persistence.reliability_models import EvaluationRow
from prohori.application.incident_commands import StartInvestigation
from prohori.application.investigation import Review
from prohori.application.reliability import ReliabilityService
from prohori.config import Settings
from prohori.domain.exceptions import InvalidTransition

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not os.getenv("TEST_DATABASE_URL"), reason="Requires migrated PostgreSQL test database"
    ),
]


class Clock:
    def now(self):
        return datetime.now(UTC)


@pytest.mark.parametrize("review_action", ("confirm", "correct", "reject"))
async def test_investigation_lease_review_and_outbox(review_action):
    db = Database(os.environ["TEST_DATABASE_URL"])
    reliability_store = SqlReliabilityStore(db)
    state = SqlInvestigationStore(db)
    clock = Clock()
    service = f"attribution-test-{uuid4().hex}"
    incident_id = investigation_id = evaluation_id = None
    try:
        async with db.session() as session, session.begin():
            session.add(
                ServiceRow(
                    id=service,
                    name=service,
                    owning_team="test",
                    edge_path=True,
                    critical_path=False,
                    created_at=clock.now(),
                )
            )
        reliability = ReliabilityService(reliability_store, clock, Settings().slo)
        evaluation = await reliability.evaluate(service, end=clock.now(), dry_run=False)
        incident_id, evaluation_id = evaluation["incident_id"], evaluation["id"]
        incident = await reliability_store.incident(incident_id)
        context = {"incident": incident, "evaluation_id": evaluation_id}
        first, second = await asyncio.gather(
            *(state.queue(incident_id, context, clock.now()) for _ in range(2))
        )
        assert first["id"] == second["id"]
        investigation_id = first["id"]
        initial = await state.claim(clock.now(), 1)
        assert initial and initial[0] == investigation_id
        expired = clock.now() + timedelta(seconds=2)
        recovered = await SqlInvestigationStore(db).claim(expired, 40)
        assert recovered and recovered[2] != initial[2]
        await state.finish(investigation_id, initial[2], {}, expired)
        assert (await state.get(investigation_id))["status"] == "running"
        await StartInvestigation(reliability_store, clock).handle(
            incident_id, "begin_attribution", "test-worker"
        )
        # Isolate persistence of a verified decision from causal-policy tests.
        result = {
            "context": context,
            "decision": {
                "proposal": "selected",
                "candidates": [
                    {"id": "selected", "eligible": True},
                    {"id": "alternative", "eligible": True},
                ],
            },
        }
        await state.finish(investigation_id, recovered[2], result, expired)
        proposed = await state.get(investigation_id)
        assert proposed["status"] == "proposed"
        selection = "alternative" if review_action == "correct" else None
        request = Review(
            proposed["version"],
            review_action,
            selection,
            "reviewer",
            "operator",
            "Checked the independently scoped evidence",
            "decision-key-1",
            False,
        )
        alternate = Review(
            proposed["version"],
            "reject",
            None,
            "other-reviewer",
            "operator",
            "A conflicting concurrent decision",
            "decision-key-2",
            False,
        )
        first_result, second_result = await asyncio.gather(
            state.review(incident_id, request, expired),
            state.review(incident_id, alternate, expired),
            return_exceptions=True,
        )
        assert isinstance(first_result, InvalidTransition) != isinstance(
            second_result, InvalidTransition
        )
        winner = alternate if isinstance(first_result, InvalidTransition) else request
        reviewed = await state.review(incident_id, winner, expired)
        assert len(reviewed["reviews"]) == 1 and reviewed["decision"] == result["decision"]
        expected = "NEEDS_REVIEW" if winner.action == "reject" else "ATTRIBUTED"
        assert (await reliability_store.incident(incident_id))["status"] == expected
        async with db.session() as session:
            events = list(
                await session.scalars(
                    select(EventStoreRow)
                    .where(EventStoreRow.aggregate_id == investigation_id)
                    .order_by(EventStoreRow.aggregate_version)
                )
            )
            assert [event.aggregate_version for event in events] == list(range(1, 6))
            assert all([await session.get(OutboxRow, event.event_id) for event in events])
    finally:
        async with db.session() as session, session.begin():
            aggregates = [identity for identity in (incident_id, investigation_id) if identity]
            await session.execute(delete(OutboxRow).where(OutboxRow.aggregate_id.in_(aggregates)))
            await session.execute(
                delete(EventStoreRow).where(EventStoreRow.aggregate_id.in_(aggregates))
            )
            await session.execute(
                delete(InvestigationRow).where(InvestigationRow.id == investigation_id)
            )
            await session.execute(
                delete(IncidentProjectionRow).where(
                    IncidentProjectionRow.incident_id == incident_id
                )
            )
            await session.execute(delete(IncidentRow).where(IncidentRow.id == incident_id))
            await session.execute(delete(EvaluationRow).where(EvaluationRow.id == evaluation_id))
            await session.execute(delete(ServiceRow).where(ServiceRow.id == service))
        await db.close()
