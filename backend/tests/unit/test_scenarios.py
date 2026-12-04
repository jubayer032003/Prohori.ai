from pathlib import Path

from prohori.adapters.fixtures.loader import FixtureLoader
from prohori.domain.scenarios import SCENARIOS, evaluate_acceptance, get_scenario


def test_scenario_registry_covers_all_eighteen_scenarios() -> None:
    ids = [spec.id for spec in SCENARIOS]
    assert ids == list("ABCDEFGHIJKLMNOPQR")
    assert len({spec.fixture_id for spec in SCENARIOS}) == 18
    assert get_scenario("a") is SCENARIOS[0]
    assert get_scenario("A").flagship is True


def test_all_scenario_fixtures_pass_manifest_and_checksum_validation() -> None:
    root = Path(__file__).resolve().parents[3] / "fixtures"
    loader = FixtureLoader(root)
    for spec in SCENARIOS:
        loaded = loader.load(spec.fixture_id)
        assert loaded.report.valid is True
        assert loaded.manifest["provenance"] == "specification-derived"
        assert len(loaded.records) >= 300


def test_acceptance_evaluator_marks_flagship_pass_only_when_all_records_match() -> None:
    spec = get_scenario("A")
    assert spec is not None
    incomplete = evaluate_acceptance(spec, {"terminal": False})
    assert incomplete["status"] == "IN_PROGRESS"

    full = evaluate_acceptance(
        spec,
        {
            "terminal": True,
            "evaluation": {"detection": {"severity": "SEV-1", "condition": "availability_burn"}},
            "incident": {"id": "inc-1", "status": "RESOLVED"},
            "investigation": {
                "decision": {
                    "proposal": "cand-1",
                    "candidates": [
                        {
                            "id": "cand-1",
                            "mechanism": "pending_request_overflow",
                            "target": "ledger-service",
                        }
                    ],
                }
            },
            "safety": {"decision": {"status": "authorized", "authorization": {"id": "auth-1"}}},
            "saga": {
                "id": "saga-1",
                "status": "completed",
                "applied_revision": "rev-new",
                "sync": "applied",
                "verification": {
                    "status": "verified_recovery",
                    "cause_removed": True,
                    "symptoms_resolved": True,
                    "window": {"coverage_seconds": 300, "failed": 0},
                },
            },
        },
    )
    assert full["status"] == "PASS"
    assert full["passed_count"] == full["total_count"]
