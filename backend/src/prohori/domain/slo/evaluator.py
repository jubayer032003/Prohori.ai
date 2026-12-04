from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from itertools import pairwise
from typing import Literal

from prohori.domain.slo.policy import SLOConfiguration
from prohori.domain.value_objects import ensure_aware

RULES = (
    "outside_edge_path",
    "active_canary_route",
    "local_rate_limit",
    "retry_deduplication",
)
EXPLANATIONS = {
    "outside_edge_path": "Traffic outside the measured user-facing path",
    "active_canary_route": "Requests on an active canary rollout",
    "local_rate_limit": "Requests explicitly rejected by a mesh-local limiter",
    "retry_deduplication": "Additional attempts for one logical user request",
}


@dataclass(frozen=True, slots=True)
class Attempt:
    context: str
    service: str
    route: str
    request: str
    number: int
    at: datetime
    failed: bool | None
    evidence: str
    edge: bool = True
    canary: bool = False
    shed: bool = False
    final: bool | None = None
    merchant: str | None = None
    duration_ms: Decimal | None = None
    pod: str | None = None
    status: int | None = None


@dataclass(frozen=True, slots=True)
class Coverage:
    start: datetime
    end: datetime
    evidence: str
    pod: str | None = None


@dataclass(frozen=True, slots=True)
class LogicalRequest:
    attempts: tuple[Attempt, ...]
    outcome: Attempt | None


def ratio(numerator: int, denominator: int) -> Fraction | None:
    return Fraction(numerator, denominator) if denominator else None


def reconstruct(attempts: list[Attempt]) -> tuple[list[LogicalRequest], list[str]]:
    groups = defaultdict(list)
    invalid = []
    for item in attempts:
        if not all((item.context, item.service, item.route, item.request)) or item.number < 1:
            invalid.append(item.evidence)
            continue
        groups[item.context, item.service, item.route, item.request].append(item)
    requests = []
    for key in sorted(groups):
        ordered = tuple(sorted(groups[key], key=lambda a: (a.number, a.at, a.evidence)))
        explicit = [item for item in ordered if item.final is True]
        last = ordered[-1]
        consistent = (
            [item.number for item in ordered] == list(range(1, len(ordered) + 1))
            and len({(item.merchant, item.canary, item.edge) for item in ordered}) == 1
            and all(a.at <= b.at for a, b in pairwise(ordered))
        )
        standalone = len(ordered) == 1 and last.final is None
        outcome = last if consistent and (explicit == [last] or standalone) else None
        requests.append(LogicalRequest(ordered, outcome))
    return requests, sorted(invalid)


def classify(item: Attempt, retry: bool) -> set[str]:
    return {
        rule
        for rule, matched in zip(RULES, (not item.edge, item.canary, item.shed, retry), strict=True)
        if matched
    }


def coverage_seconds(coverage: list[Coverage], start: datetime, end: datetime) -> int:
    cursor = start
    total = timedelta()
    for interval in sorted(coverage, key=lambda item: item.start):
        left, right = max(cursor, interval.start), min(end, interval.end)
        if right > left:
            total += right - left
            cursor = right
    return int(total.total_seconds())


def latency(items: list[Attempt], limit_ms: Decimal, target: Fraction) -> dict:
    values = sorted(item.duration_ms for item in items if item.duration_ms is not None)
    good = sum(value <= limit_ms for value in values)
    sli = ratio(good, len(values))
    return {
        "measured": len(values),
        "missing": len(items) - len(values),
        "good": good,
        "sli": sli,
        "target": target,
        "threshold_ms": limit_ms,
        "violated": sli < target if sli is not None else None,
        **{
            f"p{p}": values[(len(values) * p + 99) // 100 - 1] if values else None
            for p in (50, 95, 99)
        },
    }


class Evaluator:
    def __init__(
        self,
        attempts: list[Attempt],
        coverage: list[Coverage],
        config: SLOConfiguration,
        *,
        edge: bool,
        latency_ms: Decimal,
        latency_target: Fraction,
        merchant_minimum: int,
    ) -> None:
        self.attempts = attempts
        self.requests, self.invalid = reconstruct(attempts)
        self.coverage = coverage
        self.config = config
        self.edge = edge
        self.allowed = 1 - Fraction(str(config.target))
        self.active = set(config.exclusions) | {"outside_edge_path"}
        self.latency_ms = latency_ms
        self.latency_target = latency_target
        self.merchant_minimum = merchant_minimum

    def population(self, start: datetime, end: datetime, disabled: str | None = None):
        active = self.active - {disabled}
        deduplicate = "retry_deduplication" in active
        eligible = []
        excluded = defaultdict(list)
        ambiguous = []
        for logical in self.requests:
            first = logical.attempts[0]
            if not start <= first.at < end:
                continue
            outcome = logical.outcome
            if outcome and outcome.at >= end:
                outcome = None
            representative = outcome or first
            candidates = [(representative, False)]
            candidates.extend((a, True) for a in logical.attempts[1:] if a.at < end)
            # When evaluating the no-dedup counterfactual, count each actual attempt.
            if not deduplicate:
                candidates = [(a, i > 0) for i, a in enumerate(logical.attempts) if a.at < end]
            for item, retry in candidates:
                matches = classify(item, retry)
                rule = next((r for r in RULES if r in matches and r in active), None)
                if rule:
                    credited = first if not retry and deduplicate else item
                    excluded[rule].append((credited, first))
                elif item.failed is None or (outcome is None and deduplicate):
                    ambiguous.append(item.evidence)
                else:
                    eligible.append(item)
        return eligible, excluded, ambiguous

    def window(self, start: datetime, end: datetime) -> dict:
        eligible, _, ambiguous = self.population(start, end)
        raw = [a for a in self.attempts if start <= a.at < end]
        failed = sum(item.failed is True for item in eligible)
        covered = coverage_seconds([item for item in self.coverage if item.pod is None], start, end)
        complete = covered == (end - start).total_seconds() and not ambiguous and not self.invalid
        state = (
            "not_applicable"
            if not self.edge
            else "invalid_data"
            if self.invalid or ambiguous
            else "no_data"
            if not raw and not covered
            else "incomplete_window"
            if not complete
            else "zero_traffic"
            if not raw
            else "insufficient_traffic"
            if len(eligible) < self.config.low_traffic.minimum_requests
            else "valid"
        )
        error = ratio(failed, len(eligible)) if self.edge else None
        return {
            "start": start,
            "end": end,
            "state": state,
            "complete": complete,
            "coverage_seconds": covered,
            "eligible": len(eligible),
            "failed": failed,
            "successful": len(eligible) - failed,
            "error_rate": error,
            "sli": 1 - error if error is not None else None,
            "burn": error / self.allowed if error is not None else None,
            "minimum_requests": self.config.low_traffic.minimum_requests,
            "gaps": sorted(set(ambiguous + self.invalid)),
            "coverage_gap_seconds": max(0, int((end - start).total_seconds()) - covered),
        }

    def evaluate(
        self,
        end: datetime,
        minutes: int,
        *,
        method: Literal["occurrences", "timeslices"],
        slice_minutes: int,
        slice_target: Fraction,
    ) -> dict:
        end = ensure_aware(end)
        start = end - timedelta(minutes=minutes)
        observed = self.window(start, end)
        eligible, excluded, _ = self.population(start, end)
        raw = [a for a in self.attempts if start <= a.at < end]
        tiers = []
        for tier in self.config.tiers:
            long = self.window(end - timedelta(minutes=tier.long_window_minutes), end)
            short = self.window(end - timedelta(minutes=tier.short_window_minutes), end)
            threshold = Fraction(str(tier.threshold))
            comparisons = [
                w["burn"] >= threshold if w["state"] == "valid" and w["burn"] is not None else None
                for w in (long, short)
            ]
            tiers.append(
                {
                    "tier": tier.tier,
                    "threshold": threshold,
                    "long": long,
                    "short": short,
                    "long_exceeds": comparisons[0],
                    "short_exceeds": comparisons[1],
                    "triggered": all(comparisons) if None not in comparisons else None,
                    "decision": (
                        "undetermined"
                        if None in comparisons
                        else "both"
                        if all(comparisons)
                        else "long_only"
                        if comparisons[0]
                        else "short_only"
                        if comparisons[1]
                        else "neither"
                    ),
                }
            )
        budget_start = end - timedelta(days=self.config.error_budget_window_days)
        budget_window = self.window(budget_start, end)
        budget_items, _, _ = self.population(budget_start, end)
        count, failures = budget_window["eligible"], budget_window["failed"]
        missing_slices = 0
        if method == "timeslices":
            slices = defaultdict(list)
            width = timedelta(minutes=slice_minutes)
            for item in budget_items:
                slices[(item.at - budget_start) // width].append(item)
            valid = [
                items
                for items in slices.values()
                if len(items) >= self.config.low_traffic.minimum_requests
            ]
            count = len(valid)
            failures = sum(
                Fraction(sum(not a.failed for a in s), len(s)) < slice_target for s in valid
            )
            missing_slices = (end - budget_start) // width - count
        allowed = (
            count * self.allowed
            if budget_window["complete"] and not missing_slices and count and self.edge
            else None
        )
        consumed = failures / allowed if allowed else None
        merchants = defaultdict(list)
        routes = defaultdict(list)
        for item in eligible:
            if item.merchant:
                merchants[item.merchant].append(item)
            routes[item.route].append(item)
        merchant_rows = [
            {
                "id": key,
                **self._segment(items),
                "minimum_requests": self.merchant_minimum,
                "routes": sorted({a.route for a in items}),
            }
            for key, items in sorted(
                merchants.items(),
                key=lambda pair: (-sum(a.failed is True for a in pair[1]), pair[0]),
            )[:100]
        ]
        failed_ids = {(a.context, a.service, a.route, a.request) for a in eligible if a.failed}
        failed_attempts = sum(a.failed is True for a in raw)
        originals = sum(a.number == 1 for a in raw)
        canary = [a for a in raw if a.canary and a.number == 1]
        by_pod = defaultdict(list)
        pod_coverage = defaultdict(list)
        for item in raw:
            if item.pod:
                by_pod[item.pod].append(item)
        for item in self.coverage:
            if item.pod and item.start < end and item.end > start:
                pod_coverage[item.pod].append(item)
        replicas = []
        for pod in sorted(by_pod.keys() | pod_coverage.keys()):
            items = by_pod[pod]
            failures = sum(item.failed is True for item in items)
            covered = coverage_seconds(pod_coverage[pod], start, end)
            verified_healthy = (
                items
                and all(item.failed is False for item in items)
                and covered == (end - start).total_seconds()
            )
            replicas.append(
                {
                    "id": pod,
                    "attempts": len(items),
                    "failed_attempts": failures,
                    "state": "affected"
                    if failures
                    else "healthy"
                    if verified_healthy
                    else "unknown",
                    "coverage_seconds": covered,
                    "evidence_ids": sorted(
                        {a.evidence for a in items} | {item.evidence for item in pod_coverage[pod]}
                    ),
                }
            )
        counterfactual = {}
        for rule in RULES:
            items, _, unknown = self.population(start, end, rule)
            counterfactual[rule] = {
                "eligible": len(items),
                "failed": sum(a.failed is True for a in items),
                "sli": ratio(sum(a.failed is False for a in items), len(items))
                if not unknown and self.edge
                else None,
            }
        return {
            "window": observed,
            "objective": Fraction(str(self.config.target)),
            "tiers": tiers,
            "attempts": len(raw),
            "logical_requests": sum(start <= group.attempts[0].at < end for group in self.requests),
            "raw_sli": ratio(
                sum(a.failed is False for a in raw), sum(a.failed is not None for a in raw)
            ),
            "exclusions": [
                {
                    "rule": rule,
                    "explanation": EXPLANATIONS[rule],
                    "observations": len(excluded[rule]),
                    "logical_requests": len({first for _, first in excluded[rule]}),
                    "evidence_ids": sorted({item.evidence for item, _ in excluded[rule]}),
                    "counterfactual": counterfactual[rule],
                }
                for rule in RULES
            ],
            "budget": {
                "method": method,
                "window": budget_window,
                "population": count,
                "observed_failures": failures,
                "allowed": allowed,
                "consumed": consumed,
                "remaining_fraction": 1 - consumed if consumed is not None else None,
                "remaining": allowed - failures if allowed is not None else None,
                "exhausted": failures >= allowed if allowed is not None else None,
                "missing_slices": missing_slices,
            },
            "latency": latency(eligible, self.latency_ms, self.latency_target),
            "merchants": merchant_rows,
            "merchant_count": len(merchants),
            "unknown_merchant_requests": sum(a.merchant is None for a in eligible),
            "routes": [
                {"id": key, **self._segment(items)} for key, items in sorted(routes.items())
            ],
            "impact": {
                "replicas": replicas,
                "confirmed_routes": sorted({a.route for a in eligible if a.failed}),
                "confirmed_merchants": sorted(
                    {a.merchant for a in eligible if a.failed and a.merchant}
                ),
                "affected_pods": sorted({a.pod for a in raw if a.failed and a.pod}),
                "failed_attempts": failed_attempts,
                "attempts": len(raw),
                "original_attempts": originals,
                "retry_attempts": len(raw) - originals,
                "internal_error_rate": ratio(failed_attempts, len(raw))
                if all(a.failed is not None for a in raw)
                else None,
                "user_error_rate": observed["error_rate"],
                "load_amplification": ratio(len(raw), originals),
                "attempts_per_failed_request": ratio(
                    sum((a.context, a.service, a.route, a.request) in failed_ids for a in raw),
                    len(failed_ids),
                ),
                "canary_error_rate": ratio(sum(a.failed is True for a in canary), len(canary)),
                "canary_share": ratio(len(canary), originals),
                "shedding_rate": ratio(sum(a.shed and a.number == 1 for a in raw), originals),
            },
            "evidence_ids": sorted(
                {a.evidence for a in self.attempts} | {item.evidence for item in self.coverage}
            ),
        }

    def _segment(self, items: list[Attempt]) -> dict:
        failed = sum(a.failed is True for a in items)
        return {
            "eligible": len(items),
            "failed": failed,
            "sli": ratio(len(items) - failed, len(items)),
            "latency": latency(items, self.latency_ms, self.latency_target),
        }
