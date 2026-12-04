from dataclasses import asdict

import pytest
from fastapi.testclient import TestClient

from prohori.adapters.reasoning.providers import RulesReasoning
from prohori.api.app import create_app
from prohori.application.agent.tools import InvestigationTools, ToolRefusal, catalog, validate_claim
from prohori.config import Settings
from prohori.domain.agent import AutonomyLevel, ReasoningInput, ToolRequest
from prohori.domain.learning import OperationalKnowledge


class StubLearning:
    def __init__(self) -> None:
        self.knowledge = OperationalKnowledge(
            id="know-abc",
            knowledge_key="pending_request_overflow:DestinationRule:CORRECTED",
            version=1,
            knowledge_kind="causal_mechanism",
            source_incident_id="inc-prev",
            source_investigation_id="inv-prev",
            source_correction_id="corr-prev",
            mechanism="pending_request_overflow",
            resource_kind="DestinationRule",
            field_paths=("spec.trafficPolicy.connectionPool.http.http1MaxPendingRequests",),
            response_flags=("UO",),
            reporter_direction="source",
            dependency_relationship="caller->upstream",
            metric_patterns=("upstream_rq_pending_overflow",),
            log_patterns=("status=503,flag=UO,reporter=source",),
            trace_patterns=("CLIENT:503",),
            change_sources=("git",),
            expected_effect="Verify DestinationRule pool overflow",
            known_counter_evidence=("Check DB saturation",),
            applicability_conditions=("Requires metric+log+trace",),
            limitations=("Advisory only",),
            eligibility="ELIGIBLE",
            supersedes_id=None,
            created_at="2026-12-05T00:00:00+00:00",
            last_validated_at="2026-12-05T00:00:00+00:00",
            provenance="specification-derived",
            source_evidence_ids=("ev-old-m", "ev-old-l", "ev-old-t"),
            service_context="payments-api",
        )
        self.invalidated = False
        self.evals: list[dict] = []

    async def list_corrections(self, limit: int = 50, service: str | None = None):
        return []

    async def summary_dict(self) -> dict:
        return {
            "total_investigations": 1,
            "reviewed_count": 1,
            "confirmed_count": 0,
            "corrected_count": 1,
            "rejected_count": 0,
            "abstained_count": 0,
            "evidence_path_complete_count": 1,
            "evidence_path_completeness_rate": 1.0,
            "correction_records_count": 1,
            "advisories_retrieved_count": 1,
            "model_retraining": False,
            "note": "No model retraining performed",
            "eligible_knowledge_count": 0 if self.invalidated else 1,
        }

    async def list_knowledge(self, **_kwargs):
        return [self.knowledge]

    async def get_knowledge(self, identity: str):
        if identity != self.knowledge.id:
            return None
        return asdict(self.knowledge) | {"versions": [], "retrievals": []}

    async def invalidate_knowledge(self, identity: str, actor: str, rationale: str):
        if identity != self.knowledge.id:
            raise LookupError("Operational knowledge entry unavailable")
        self.invalidated = True
        return asdict(self.knowledge) | {"eligibility": "INVALIDATED", "invalidated_by": actor}

    async def list_retrievals(self, **_kwargs):
        return []

    async def list_evaluations(self, **_kwargs):
        return self.evals

    async def get_evaluation(self, identity: str):
        return next((e for e in self.evals if e["id"] == identity), None)

    async def run_evaluation(self, *, actor: str, key: str):
        rec = {
            "id": "eval-stub-1",
            "dataset_version": "kolapata-eval-v1",
            "dataset_provenance": "specification-derived",
            "status": "completed",
            "created_at": "2026-12-05T00:00:00+00:00",
            "completed_at": "2026-12-05T00:00:00+00:00",
            "trace_id": None,
            "summary": {
                "attribution_precision": 1.0,
                "model_retraining": False,
                "ground_truth_cases": 8,
            },
            "cases": [],
        }
        self.evals.append(rec)
        return rec

    async def metrics_snapshot(self) -> dict:
        return {"knowledge_eligible": 0 if self.invalidated else 1, "model_retraining": False}

    async def post_incident_review(self, incident_id: str):
        if incident_id != "inc-1":
            return None
        return {
            "incident_id": "inc-1",
            "model_retraining": False,
            "learning_context": {"historical_retrievals_count": 0},
        }


class StubDb:
    async def ready(self) -> bool:
        return True

    async def close(self) -> None:
        return None


def _client():
    settings = Settings(
        _env_file=None,
        environment="development",
        investigation_demo_token="unit-test-operator-token-secret-2026",
    )
    app = create_app(settings, StubDb())
    app.state.learning = StubLearning()
    return TestClient(app), "unit-test-operator-token-secret-2026"


def test_learning_api_endpoints_and_operator_token_enforcement() -> None:
    api, token = _client()
    with api:
        assert api.get("/api/v1/learning/knowledge").status_code == 200
        assert api.get("/api/v1/learning/knowledge/know-abc").status_code == 200
        assert api.get("/api/v1/learning/knowledge/missing-id").status_code == 404
        assert api.get("/api/v1/learning/retrievals").status_code == 200
        assert api.get("/api/v1/learning/evaluations").status_code == 200
        assert api.get("/api/v1/learning/metrics").json()["model_retraining"] is False
        assert api.get("/api/v1/learning/incidents/inc-1/post-incident-review").status_code == 200

        # Mutations require valid operator token
        unauth = api.post(
            "/api/v1/learning/evaluations",
            headers={"Idempotency-Key": "eval-key-123456"},
        )
        assert unauth.status_code == 403

        ev_res = api.post(
            "/api/v1/learning/evaluations",
            headers={"Idempotency-Key": "eval-key-123456", "X-Operator-Token": token},
        )
        assert ev_res.status_code == 201
        assert ev_res.json()["id"] == "eval-stub-1"
        assert api.get("/api/v1/learning/evaluations/eval-stub-1").status_code == 200

        inv_res = api.post(
            "/api/v1/learning/knowledge/know-abc/invalidate",
            json={"rationale": "Superseded by newer verified postmortem"},
            headers={"Idempotency-Key": "inv-key-123456", "X-Operator-Token": token},
        )
        assert inv_res.status_code == 200
        assert inv_res.json()["eligibility"] == "INVALIDATED"


async def test_agent_retrieve_knowledge_keeps_historical_evidence_out_of_scope() -> None:
    tools = InvestigationTools(reliability=None, evidence=None, learning=None)
    report = {
        "id": "inv-cur",
        "context": {
            "incident": {"id": "inc-cur", "service": "payments-api"},
            "evaluation": {"id": "ev-cur", "window": {}, "impact": {}},
            "services": ["payments-api"],
            "dependencies": [],
        },
        "correlation": {
            "signals": [
                {"id": "cur-m", "kind": "metric", "service": "payments-api", "attributes": {}},
            ],
            "changes": [],
            "coverage": [],
        },
        "decision": {"candidates": []},
        "learning": {
            "knowledge_matches": [
                {
                    "knowledge_id": "know-1",
                    "version": 1,
                    "knowledge_kind": "causal_mechanism",
                    "mechanism": "pending_request_overflow",
                    "resource_kind": "DestinationRule",
                    "field_paths": [
                        "spec.trafficPolicy.connectionPool.http.http1MaxPendingRequests"
                    ],
                    "applicability": "applicable_advisory",
                    "matching_features": ["mechanism:pending_request_overflow"],
                    "known_limitations": ["Advisory only"],
                    "missing_current_evidence": [],
                    "source_incident_id": "inc-prev",
                    "historical_evidence_refs": ["hist-ev-1"],
                }
            ]
        },
    }
    res = await tools.execute("retrieve_operational_knowledge", {"limit": 3}, report, {"cur-m"}, 5)
    assert res.state == "ok"
    assert res.evidence_ids == ()
    assert res.data["advisory_only"] is True
    assert res.data["trust"] == "historical_advisory_not_current_evidence"
    assert res.data["items"][0]["historical_evidence_refs"] == ["hist-ev-1"]

    # Historical evidence ID cannot be cited to validate a current attribution claim
    with pytest.raises(ToolRefusal, match="evidence_out_of_scope"):
        validate_claim(report, "cand-1", ["hist-ev-1"], {"cur-m", "hist-ev-1"})


async def test_rules_reasoning_consumes_retrieve_operational_knowledge_when_advisories_exist() -> (
    None
):
    rules = RulesReasoning()
    tool_catalog = catalog(AutonomyLevel.L1_SUGGEST, 10, 4, compact=True)
    reply = await rules.decide(
        ReasoningInput(
            session_id="sess-1",
            step=5,
            autonomy=AutonomyLevel.L1_SUGGEST,
            tools=tool_catalog,
            facts={
                "completed_tools": [
                    "query_metrics",
                    "query_logs",
                    "search_traces",
                    "list_change_events",
                ],
                "learning_advisories": [
                    {
                        "knowledge_id": "know-1",
                        "version": 1,
                        "mechanism": "pending_request_overflow",
                        "applicability": "applicable_advisory",
                    }
                ],
            },
            results=(),
            remaining={},
            truncated=False,
            output_tokens=400,
        )
    )
    assert reply.call == ToolRequest("retrieve_operational_knowledge", {})
