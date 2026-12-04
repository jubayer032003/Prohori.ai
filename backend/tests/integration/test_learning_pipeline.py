import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import delete, select

from prohori.adapters.persistence.database import Database
from prohori.adapters.persistence.investigation import SqlInvestigationStore
from prohori.adapters.persistence.learning import SqlLearningStore
from prohori.adapters.persistence.models import (
    EventStoreRow,
    IncidentProjectionRow,
    IncidentRow,
    InvestigationRow,
    LearningEvaluationRow,
    LearningRetrievalRow,
    OperationalKnowledgeRow,
    OperatorCorrectionRow,
    OutboxRow,
    ServiceRow,
)
from prohori.adapters.persistence.reliability import SqlReliabilityStore
from prohori.adapters.persistence.reliability_models import EvaluationRow
from prohori.application.investigation import Review
from prohori.application.learning import LearningService
from prohori.application.reliability import ReliabilityService
from prohori.config import Settings
from prohori.domain.attribution.investigation import (
    Change,
    Coverage,
    FieldChange,
    ObjectIdentity,
    Signal,
    correlate,
    rank,
)

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not os.getenv("TEST_DATABASE_URL"), reason="Requires migrated PostgreSQL test database"
    ),
]


class _Clock:
    def __init__(self) -> None:
        self._now = datetime.now(UTC)

    def now(self) -> datetime:
        return self._now


async def test_postgresql_end_to_end_learning_reuse_idempotency_and_invalidation() -> None:
    db = Database(os.environ["TEST_DATABASE_URL"])
    clock = _Clock()
    rel_store = SqlReliabilityStore(db)
    rel_svc = ReliabilityService(rel_store, clock, Settings().slo)
    store_replica_a = SqlLearningStore(db)
    store_replica_b = SqlLearningStore(db)
    learn_a = LearningService(store_replica_a, db, rel_store, clock)
    learn_b = LearningService(store_replica_b, db, rel_store, clock)
    inv_store = SqlInvestigationStore(db, learning=learn_a)

    svc_1 = f"learn-svc-a-{uuid4().hex[:8]}"
    svc_2 = f"learn-svc-b-{uuid4().hex[:8]}"
    inc_1 = inc_2 = eval_1 = eval_2 = inv_1 = inv_2 = knowledge_id = None
    eval_run_id = None
    try:
        async with db.session() as session, session.begin():
            for sid in (svc_1, svc_2):
                session.add(
                    ServiceRow(
                        id=sid,
                        name=sid,
                        owning_team="test",
                        edge_path=True,
                        critical_path=False,
                        created_at=clock.now(),
                    )
                )
        ev1 = await rel_svc.evaluate(svc_1, end=clock.now(), dry_run=False)
        ev2 = await rel_svc.evaluate(svc_2, end=clock.now(), dry_run=False)
        inc_1, eval_1 = ev1["incident_id"], ev1["id"]
        inc_2, eval_2 = ev2["incident_id"], ev2["id"]
        inc1_obj = await rel_store.incident(inc_1)
        inc2_obj = await rel_store.incident(inc_2)

        q1 = await inv_store.queue(
            inc_1, {"incident": inc1_obj, "evaluation_id": eval_1}, clock.now()
        )
        inv_1 = q1["id"]
        _, _, lease_1, _ = await inv_store.claim(clock.now(), 60)

        t0 = clock.now()
        sigs_1 = (
            {
                "id": "m1",
                "kind": "metric",
                "source": "prom",
                "locator": "l1",
                "provenance": "specification-derived",
                "service": svc_1,
                "at": t0.isoformat(),
                "attributes": {
                    "name": "upstream_rq_pending_overflow",
                    "value": 10,
                    "upstream_service": svc_1,
                    "request_id": "r1",
                },
            },
            {
                "id": "l1",
                "kind": "log",
                "source": "loki",
                "locator": "l2",
                "provenance": "specification-derived",
                "service": svc_1,
                "at": t0.isoformat(),
                "attributes": {
                    "status_code": 503,
                    "response_flags": "UO",
                    "reporter": "source",
                    "upstream_service": svc_1,
                    "request_id": "r1",
                    "trace_id": "t1",
                    "object_kind": "DestinationRule",
                    "object_namespace": "pay",
                    "object_name": svc_1,
                },
            },
            {
                "id": "t1",
                "kind": "trace",
                "source": "tempo",
                "locator": "l3",
                "provenance": "specification-derived",
                "service": svc_1,
                "at": t0.isoformat(),
                "attributes": {
                    "trace_id": "t1",
                    "span_id": "sp1",
                    "span_kind": "CLIENT",
                    "upstream_service": svc_1,
                },
            },
        )
        chg_1 = {
            "id": "chg-1",
            "source": "git",
            "object": {
                "kind": "DestinationRule",
                "namespace": "pay",
                "name": svc_1,
                "service": svc_1,
            },
            "effective_at": (t0 - timedelta(minutes=10)).isoformat(),
            "fields": [
                {
                    "path": [
                        "spec",
                        "trafficPolicy",
                        "connectionPool",
                        "http",
                        "http1MaxPendingRequests",
                    ],
                    "before": 100,
                    "after": 10,
                    "operation": "modified",
                }
            ],
            "locator": "git://1",
            "provenance": "specification-derived",
        }
        cand_1 = {
            "id": "cand-pool-1",
            "change_id": "chg-1",
            "target": svc_1,
            "mechanism": "pending_request_overflow",
            "fields": chg_1["fields"],
            "evidence": ["m1", "l1", "t1"],
            "contradictions": [],
            "missing": [],
            "reasons": ["Linked metric, log and trace"],
            "score": 5,
            "eligible": True,
        }
        await inv_store.finish(
            inv_1,
            lease_1,
            {
                "context": {
                    "incident": inc1_obj,
                    "evaluation": ev1,
                    "services": [svc_1],
                    "dependencies": [],
                },
                "correlation": {
                    "signals": list(sigs_1),
                    "changes": [chg_1],
                    "links": [],
                    "coverage": [{"source": "git", "status": "complete"}],
                    "gaps": [],
                },
                "decision": {
                    "candidates": [cand_1],
                    "proposal": "cand-pool-1",
                    "reason": "supported_proposal",
                    "review_question": "ok?",
                },
                "provenance": "specification-derived",
            },
            clock.now(),
        )
        # Operator corrects/confirms through Learn pipeline
        await inv_store.review(
            inc_1,
            Review(
                version=3,
                action="correct",
                candidate_id="cand-pool-1",
                actor="demo-operator",
                role="operator",
                rationale="Confirmed pool limit regression with all 3 signals.",
                key=f"rev-{uuid4().hex}",
                dry_run=False,
            ),
            clock.now(),
        )

        # Replica B immediately sees eligible knowledge created via Replica A
        eligible = await store_replica_b.list_eligible_knowledge(limit=20)
        created = next((k for k in eligible if k.source_incident_id == inc_1), None)
        assert created is not None
        knowledge_id = created.id

        # Subsequent distinct incident (svc_2) retrieves and applies historical knowledge
        q2 = await inv_store.queue(
            inc_2, {"incident": inc2_obj, "evaluation_id": eval_2}, clock.now()
        )
        inv_2 = q2["id"]
        sig_objs = (
            Signal(
                "m2",
                "metric",
                "prom",
                "l1",
                "specification-derived",
                svc_2,
                t0,
                {
                    "name": "upstream_rq_pending_overflow",
                    "value": 8,
                    "upstream_service": svc_2,
                    "request_id": "r2",
                },
            ),
            Signal(
                "l2",
                "log",
                "loki",
                "l2",
                "specification-derived",
                svc_2,
                t0,
                {
                    "status_code": 503,
                    "response_flags": "UO",
                    "reporter": "source",
                    "upstream_service": svc_2,
                    "request_id": "r2",
                    "trace_id": "t2",
                    "object_kind": "DestinationRule",
                    "object_namespace": "pay",
                    "object_name": svc_2,
                },
            ),
            Signal(
                "t2",
                "trace",
                "tempo",
                "l3",
                "specification-derived",
                svc_2,
                t0,
                {
                    "trace_id": "t2",
                    "span_id": "sp2",
                    "span_kind": "CLIENT",
                    "upstream_service": svc_2,
                },
            ),
        )
        chg_objs = (
            Change(
                "chg-2",
                "git",
                ObjectIdentity("DestinationRule", "pay", svc_2, svc_2),
                t0 - timedelta(minutes=8),
                (
                    FieldChange(
                        (
                            "spec",
                            "trafficPolicy",
                            "connectionPool",
                            "http",
                            "http1MaxPendingRequests",
                        ),
                        100,
                        10,
                        "modified",
                    ),
                ),
                "git://2",
                "specification-derived",
            ),
        )
        links_2 = correlate(sig_objs)
        dec_2 = rank(sig_objs, chg_objs, links_2, history_complete=True, limit=5)
        res_2 = await learn_b.retrieve_and_revalidate(
            incident_id=inc_2,
            investigation_id=inv_2,
            services=(svc_2,),
            signals=sig_objs,
            changes=chg_objs,
            candidates=dec_2.candidates,
            dependencies=(),
            coverage=(
                Coverage(
                    "git",
                    "complete",
                    t0 - timedelta(minutes=30),
                    t0,
                    1,
                    "git",
                    "specification-derived",
                    t0,
                ),
            ),
            persist_records=True,
        )
        assert any(m.knowledge_id == knowledge_id for m in res_2["matches"])
        retrievals = await learn_b.list_retrievals(incident_id=inc_2, limit=10)
        assert len(retrievals) >= 1
        assert retrievals[0]["outcome"] == "applied"

        # R14 Post-incident review and reproducible evaluation dataset
        pir = await learn_b.post_incident_review(inc_2)
        assert pir is not None
        assert pir["model_retraining"] is False
        assert pir["learning_context"]["historical_retrievals_count"] >= 1

        ev_run = await learn_b.run_evaluation(actor="test-op", key=f"ev-{uuid4().hex}")
        eval_run_id = ev_run["id"]
        assert ev_run["dataset_version"] == "kolapata-eval-v2"
        assert ev_run["summary"]["ground_truth_cases"] == 14
        assert ev_run["summary"]["correct_predictions"] == 10
        assert ev_run["summary"]["inappropriate_abstentions"] == 1
        assert ev_run["summary"]["before_after_comparison"]["knowledge_retrieved"] is True
        assert ev_run["summary"]["before_after_comparison"]["correct_after_learning"] is True

        # Invalidate via replica A -> excluded from eligible list, history preserved
        await learn_a.invalidate_knowledge(
            knowledge_id, actor="demo-operator", rationale="Retired test knowledge entry"
        )
        still_eligible = await store_replica_b.list_eligible_knowledge(limit=50)
        assert all(k.id != knowledge_id for k in still_eligible)
        assert len(await learn_b.list_retrievals(knowledge_id=knowledge_id)) >= 1
    finally:
        valid_ids = [i for i in (inc_1, inc_2) if i]
        async with db.session() as session, session.begin():
            if valid_ids:
                know_subq = select(OperationalKnowledgeRow.id).where(
                    OperationalKnowledgeRow.source_incident_id.in_(valid_ids)
                )
                await session.execute(
                    delete(LearningRetrievalRow).where(
                        LearningRetrievalRow.incident_id.in_(valid_ids)
                        | LearningRetrievalRow.knowledge_id.in_(know_subq)
                    )
                )
                await session.execute(
                    delete(OperationalKnowledgeRow).where(
                        OperationalKnowledgeRow.source_incident_id.in_(valid_ids)
                    )
                )
                await session.execute(
                    delete(OperatorCorrectionRow).where(
                        OperatorCorrectionRow.incident_id.in_(valid_ids)
                    )
                )
                await session.execute(
                    delete(InvestigationRow).where(InvestigationRow.incident_id.in_(valid_ids))
                )
                await session.execute(
                    delete(IncidentProjectionRow).where(
                        IncidentProjectionRow.incident_id.in_(valid_ids)
                    )
                )
                await session.execute(
                    delete(EventStoreRow).where(EventStoreRow.correlation_id.in_(valid_ids))
                )
                await session.execute(
                    delete(OutboxRow).where(OutboxRow.correlation_id.in_(valid_ids))
                )
                await session.execute(delete(IncidentRow).where(IncidentRow.id.in_(valid_ids)))
            for eid in [e for e in (eval_1, eval_2) if e]:
                await session.execute(delete(EvaluationRow).where(EvaluationRow.id == eid))
            if eval_run_id:
                await session.execute(
                    delete(LearningEvaluationRow).where(LearningEvaluationRow.id == eval_run_id)
                )
                await session.execute(
                    delete(EventStoreRow).where(EventStoreRow.correlation_id == eval_run_id)
                )
                await session.execute(
                    delete(OutboxRow).where(OutboxRow.correlation_id == eval_run_id)
                )
            for sid in (svc_1, svc_2):
                await session.execute(delete(ServiceRow).where(ServiceRow.id == sid))
        await db.close()
