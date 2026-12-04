from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from fractions import Fraction

from prohori.config import Settings
from prohori.domain.slo.counters import (
    CounterSample,
    RequestCounterSample,
    evaluate_counters,
    histogram_quantile,
    increments,
)
from prohori.domain.slo.detection import detect, upstream_impact
from prohori.domain.slo.evaluator import Attempt, Coverage, Evaluator

END = datetime(2026, 12, 4, 1, tzinfo=UTC)
SHORT = END - timedelta(minutes=5)


def attempt(index, failed=False, **kwargs):
    row = Attempt("run", "gateway-edge", "payment", str(index), 1, SHORT, failed, str(index))
    return replace(row, **kwargs)


def evaluate(rows, coverage=None, target=0.999, method="occurrences"):
    return Evaluator(
        rows,
        coverage if coverage is not None else [Coverage(SHORT, END, "coverage")],
        replace(Settings(_env_file=None).slo, target=target),
        edge=True,
        latency_ms=Decimal(250),
        latency_target=Fraction(99, 100),
        merchant_minimum=5,
    ).evaluate(END, 5, method=method, slice_minutes=5, slice_target=Fraction(999, 1000))


def test_weighted_burn_and_short_only_decision():
    rows = [attempt(i, i < 142) for i in range(1000)]
    before = END - timedelta(hours=1)
    rows += [attempt(i, at=before) for i in range(1000, 12000)]
    result = evaluate(rows, [Coverage(before, END, "coverage")])
    tier = result["tiers"][0]
    assert tier["short"]["burn"] == 142
    assert tier["long"]["burn"] == Fraction(71, 6)
    assert (tier["long_exceeds"], tier["short_exceeds"], tier["triggered"]) == (False, True, False)
    assert result["budget"]["allowed"] is None
    incomplete = evaluate(rows[:1000])
    assert incomplete["tiers"][0]["long_exceeds"] is None
    assert incomplete["tiers"][0]["short_exceeds"] is True
    assert incomplete["tiers"][0]["triggered"] is None
    changed = evaluate(rows[:1000], target=0.99)
    assert changed["window"]["sli"] == incomplete["window"]["sli"]
    assert changed["window"]["burn"] == Fraction(71, 5)


def test_corrected_canary_and_counterfactual():
    rows = [attempt(i, i < 4260, canary=i < 4242) for i in range(30000)]
    result = evaluate(rows)
    assert result["window"]["eligible"] == 25758
    assert result["window"]["failed"] == 18
    assert result["window"]["burn"] == Fraction(3000, 4293)
    canary = next(item for item in result["exclusions"] if item["rule"] == "active_canary_route")
    assert canary["observations"] == 4242
    assert canary["counterfactual"]["sli"] == Fraction(25740, 30000)


def test_overlapping_exclusions_and_threshold_precision():
    items = [
        attempt(1, failed=True, canary=True, shed=True),
        attempt(2, failed=True, shed=True),
        attempt(3, failed=True, edge=False),
        attempt(4),
    ]
    result = evaluate(items)
    counts = {item["rule"]: item["observations"] for item in result["exclusions"]}
    assert counts == {
        "outside_edge_path": 1,
        "active_canary_route": 1,
        "local_rate_limit": 1,
        "retry_deduplication": 0,
    }
    assert result["window"]["sli"] == 1
    assert result["window"]["state"] == "insufficient_traffic"
    assert result["exclusions"][1]["counterfactual"]["sli"] == 1
    calls = [attempt(i, i < 7) for i in range(1000)]
    assert evaluate(calls)["window"]["burn"] == 7
    calls = [attempt(i, i < 9) for i in range(625)]
    start = END - timedelta(hours=1)
    tier = evaluate(calls, [Coverage(start, END, "coverage")])["tiers"][0]
    assert tier["long"]["burn"] == Fraction(72, 5)
    assert tier["triggered"] is True


def test_retry_amplification_with_explicit_final_outcome():
    rows = [attempt(i, i < 1200, final=i >= 1200) for i in range(30000)]
    rows += [
        attempt(i, True, number=number, final=number == 3, evidence=f"{i}:{number}")
        for i in range(1200)
        for number in (2, 3)
    ]
    result = evaluate(rows)
    assert result["window"]["eligible"] == 30000
    assert result["window"]["failed"] == 1200
    assert result["impact"]["internal_error_rate"] == Fraction(3600, 32400)
    assert result["impact"]["load_amplification"] == Fraction(32400, 30000)
    assert result["impact"]["attempts_per_failed_request"] == 3
    assert result["impact"]["retry_attempts"] == 2400


def test_eventually_successful_and_ambiguous_requests():
    rows = [attempt(1, True, final=False), attempt(1, number=2, evidence="retry", final=True)]
    assert evaluate(rows)["window"]["sli"] == 1
    assert evaluate(rows[:1])["window"]["sli"] is None


def test_gray_failure_and_merchant_reliability():
    rows = [attempt(i, duration_ms=Decimal(400), merchant="slow") for i in range(150)]
    result = evaluate(rows)
    assert result["window"]["sli"] == 1
    assert result["latency"]["sli"] == 0
    assert result["latency"]["p99"] == 400
    assert detect(result, no_data_is_alert=True).condition == "latency_objective"
    rows = [attempt(i, i < 5, merchant="M-1007" if i < 5 else "other") for i in range(6000)]
    result = evaluate(rows)
    assert result["window"]["sli"] > Fraction(999, 1000)
    assert result["merchants"][0]["sli"] == 0
    assert detect(result, no_data_is_alert=True).condition == "merchant_degradation"


def test_complete_occurrence_budget_and_missing_timeslices():
    rows = [attempt(i, i == 0) for i in range(101)]
    full = [Coverage(END - timedelta(days=30), END, "coverage")]
    budget = evaluate(rows, full)["budget"]
    assert budget["allowed"] == Fraction(101, 1000)
    assert budget["remaining"] == Fraction(-899, 1000)
    assert evaluate(rows, full, method="timeslices")["budget"]["allowed"] is None


def test_counter_72_hours_resets_gaps_duplicates_and_histogram():
    minute = timedelta(minutes=1)
    points = [
        CounterSample(END - (4320 - i) * minute, i if i < 500 else i - 500, str(i))
        for i in range(4321)
        if i != 1000
    ]
    result = increments([points[10], *reversed(points)])
    assert len(result["deltas"]) == 4317
    assert {gap[2] for gap in result["gaps"]} == {"counter_reset", "scrape_gap"}
    assert (
        histogram_quantile([(Decimal(100), 10), (Decimal("Infinity"), 10)], Decimal("0.95")) == 95
    )
    assert increments([])["state"] == "no_data"


def test_counter_path_evaluates_all_four_tiers_over_72_hours():
    policy = Settings(_env_file=None).slo
    samples = [
        RequestCounterSample(END - timedelta(minutes=4320 - i), i * 100, i * 2, str(i))
        for i in range(4321)
    ]
    result = evaluate_counters(samples, END, policy)
    assert [tier["triggered"] for tier in result["tiers"]] == [True] * 4
    assert result["tiers"][-1]["long"]["eligible"] == 432000
    assert result["tiers"][-1]["long"]["burn"] == 20
    result = evaluate_counters(samples[:1000] + samples[1001:], END, policy)
    assert result["tiers"][0]["triggered"] is True
    assert result["tiers"][-1]["triggered"] is None
    assert result["no_data_alert"]


def test_one_failed_replica_five_observed_healthy_and_unknown():
    rows = [attempt(i, i == 0, pod=f"pod-{i}") for i in range(6)]
    rows.append(attempt(6, pod="unverified"))
    coverage = [
        Coverage(SHORT, END, "edge"),
        *(Coverage(SHORT, END, f"replica-{i}", pod=f"pod-{i}") for i in range(6)),
    ]
    result = evaluate(rows, coverage)
    replicas = {item["id"]: item["state"] for item in result["impact"]["replicas"]}
    assert replicas == {
        "pod-0": "affected",
        **{f"pod-{i}": "healthy" for i in range(1, 6)},
        "unverified": "unknown",
    }
    assert detect(result, no_data_is_alert=True).severity.value == "SEV-2"
    broad = evaluate(
        [attempt(i, i < 50, pod="pod-0") for i in range(150)],
        [Coverage(END - timedelta(hours=1), END, "edge")],
    )
    assert detect(broad, no_data_is_alert=True).severity.value == "SEV-1"


def test_known_zero_is_distinct_from_missing_traffic():
    assert evaluate([])["window"]["state"] == "zero_traffic"
    absent = evaluate([], [])
    assert absent["window"]["state"] == "no_data"
    assert absent["window"]["burn"] is None


def test_boundaries_and_dependency_direction():
    assert evaluate([attempt(1, at=END)])["window"]["eligible"] == 0
    assert (
        upstream_impact(
            "fx-rates-cache",
            [("payments-api", "fx-rates-service", True), ("payments-api", "fx-rates-cache", False)],
        )
        == []
    )
    assert upstream_impact(
        "ledger-service",
        [("gateway-edge", "payments-api", True), ("payments-api", "ledger-service", True)],
    ) == ["gateway-edge", "payments-api"]
