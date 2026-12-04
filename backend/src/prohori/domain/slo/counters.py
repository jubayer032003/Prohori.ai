from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from itertools import pairwise

from prohori.domain.slo.policy import SLOConfiguration
from prohori.domain.value_objects import ensure_aware


@dataclass(frozen=True, slots=True)
class CounterSample:
    timestamp: datetime
    value: int
    evidence_id: str


@dataclass(frozen=True, slots=True)
class RequestCounterSample:
    timestamp: datetime
    total: int
    failed: int
    evidence_id: str


def evaluate_counters(
    series: list[RequestCounterSample],
    end: datetime,
    policy: SLOConfiguration,
) -> dict:
    end = ensure_aware(end)
    total = increments([CounterSample(s.timestamp, s.total, s.evidence_id) for s in series])
    failed = increments([CounterSample(s.timestamp, s.failed, s.evidence_id) for s in series])
    failures = {(a, b): value for a, b, value, _, _ in failed["deltas"]}
    gaps = set(total["gaps"]) | set(failed["gaps"])
    paired = []
    for start, stop, count, left, right in total["deltas"]:
        errors = failures.get((start, stop))
        if errors is None:
            continue
        if errors > count:
            gaps.add((start, stop, "failures_exceed_requests"))
            continue
        paired.append((start, stop, count, errors, left, right))

    def window(minutes: int) -> dict:
        start = end - timedelta(minutes=minutes)
        rows = [(n, f) for a, b, n, f, _, _ in paired if start <= a and b <= end]
        requests = sum(n for n, _ in rows)
        errors = sum(f for _, f in rows)
        complete = len(rows) == minutes
        burn = Fraction(errors, requests) / (1 - Fraction(str(policy.target))) if requests else None
        if not series:
            state = "no_data"
        elif not complete:
            state = "incomplete_window"
        elif requests < policy.low_traffic.minimum_requests:
            state = "insufficient_traffic"
        else:
            state = "valid"
        return {
            "start": start,
            "end": end,
            "eligible": requests,
            "failed": errors,
            "burn": burn,
            "sli": 1 - Fraction(errors, requests) if requests else None,
            "state": state,
            "complete": complete,
            "coverage_seconds": len(rows) * 60,
        }

    tiers = []
    for tier in policy.tiers:
        long, short = window(tier.long_window_minutes), window(tier.short_window_minutes)
        threshold = Fraction(str(tier.threshold))
        flags = [w["burn"] >= threshold if w["state"] == "valid" else None for w in (long, short)]
        tiers.append(
            {
                "tier": tier.tier,
                "long": long,
                "short": short,
                "threshold": threshold,
                "long_exceeds": flags[0],
                "short_exceeds": flags[1],
                "triggered": all(flags) if None not in flags else None,
            }
        )
    return {
        "tiers": tiers,
        "gaps": sorted(gaps),
        "no_data_alert": policy.low_traffic.no_data_is_alert
        and (not series or not paired or bool(gaps) or not any(b == end for _, b, *_ in paired)),
        "evidence_ids": sorted({s.evidence_id for s in series}),
    }


def increments(samples: list[CounterSample], step: timedelta = timedelta(minutes=1)) -> dict:
    if step <= timedelta():
        raise ValueError("Step must be positive")
    points = {}
    conflicted = set()
    for sample in samples:
        timestamp = ensure_aware(sample.timestamp)
        existing = points.get(timestamp)
        if (
            type(sample.value) is not int
            or sample.value < 0
            or (existing and existing.value != sample.value)
        ):
            conflicted.add(timestamp)
        if existing is None or sample.evidence_id < existing.evidence_id:
            points[timestamp] = sample
    deltas, gaps = [], []
    for start, end in pairwise(sorted(points)):
        first, last = points[start], points[end]
        if end - start != step or start in conflicted or end in conflicted:
            gaps.append(
                (start, end, "invalid_sample" if {start, end} & conflicted else "scrape_gap")
            )
        elif last.value < first.value:
            gaps.append((start, end, "counter_reset"))
        else:
            deltas.append(
                (start, end, last.value - first.value, first.evidence_id, last.evidence_id)
            )
    return {
        "state": "valid" if deltas and not gaps else "partial" if deltas else "no_data",
        "deltas": deltas,
        "gaps": gaps,
        "invalid_timestamps": sorted(conflicted),
    }


def histogram_quantile(buckets: list[tuple[Decimal, int]], percentile: Decimal) -> Decimal | None:
    if not 0 < percentile <= 1:
        raise ValueError("Percentile must be in (0, 1]")
    if not buckets:
        return None
    previous_bound, previous_count = Decimal(0), 0
    for bound, count in buckets:
        if bound.is_nan() or bound <= previous_bound or count < previous_count:
            raise ValueError("Histogram bounds and cumulative counts must increase")
        previous_bound, previous_count = bound, count
    if not previous_bound.is_infinite() or not previous_count:
        return None
    rank = percentile * previous_count
    previous_bound, previous_count = Decimal(0), 0
    for bound, count in buckets:
        if count >= rank:
            if bound.is_infinite():
                return None
            return previous_bound + (bound - previous_bound) * (
                (rank - previous_count) / (count - previous_count)
            )
        previous_bound, previous_count = bound, count
    return None
