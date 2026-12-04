from prohori.domain.learning import (
    CorrectionRecord,
    compute_calibration_summary,
    match_prior_corrections,
)


def test_prior_corrections_are_advisory_only_and_service_scoped() -> None:
    correction = CorrectionRecord(
        id="corr-1",
        incident_id="inc-0",
        service="gateway-edge",
        actor="demo-operator",
        corrected_at="2026-12-04T12:00:00+00:00",
        original_proposal=None,
        corrected_candidate_id="cand-0",
        mechanism="pending_request_overflow",
        target_object={
            "kind": "DestinationRule",
            "namespace": "payments",
            "name": "ledger-service",
            "service": "ledger-service",
        },
        fields=(),
        evidence_ids=("ev-1", "ev-2", "ev-3"),
        rationale="Confirmed pool limit reduction",
    )
    unrelated = CorrectionRecord(
        id="corr-2",
        incident_id="inc-9",
        service="settlement-service",
        actor="demo-operator",
        corrected_at="2026-12-04T12:00:00+00:00",
        original_proposal=None,
        corrected_candidate_id="cand-9",
        mechanism="application_failure",
        target_object=None,
        fields=(),
        evidence_ids=("ev-9",),
        rationale="Batch job issue",
    )
    advisories = match_prior_corrections(
        ("gateway-edge", "payments-api", "ledger-service"),
        [{"mechanism": "pending_request_overflow", "target": "ledger-service"}],
        [correction, unrelated],
    )
    assert len(advisories) == 1
    assert advisories[0].advisory is True
    assert advisories[0].corroborated_by_current_candidates is True


def test_calibration_summary_uses_exact_denominators_without_model_retraining() -> None:
    investigations = [
        {
            "status": "corrected",
            "reviews": [{"action": "correct"}],
            "correlation": {"signals": [{"kind": "metric"}, {"kind": "log"}, {"kind": "trace"}]},
            "learning": {"retrieved_count": 1},
        },
        {
            "status": "abstained",
            "reviews": [],
            "correlation": {"signals": [{"kind": "metric"}, {"kind": "log"}]},
            "learning": {"retrieved_count": 0},
        },
    ]
    summary = compute_calibration_summary(investigations, [])
    assert summary.total_investigations == 2
    assert summary.reviewed_count == 1
    assert summary.corrected_count == 1
    assert summary.abstained_count == 1
    assert summary.evidence_path_complete_count == 1
    assert summary.evidence_path_completeness_rate == 0.5
    assert summary.advisories_retrieved_count == 1
    assert summary.model_retraining is False
