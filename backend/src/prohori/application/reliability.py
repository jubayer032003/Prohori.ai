import hashlib
import json
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from typing import Literal, Protocol

from prohori.application.tracing import trace_id, trace_parent, trace_span
from prohori.domain.ports.contracts import Clock
from prohori.domain.slo.counters import RequestCounterSample, evaluate_counters
from prohori.domain.slo.detection import Detection, detect, upstream_impact
from prohori.domain.slo.evaluator import Attempt, Coverage, Evaluator
from prohori.domain.slo.policy import BurnRateTier, SLOConfiguration
from prohori.domain.value_objects import ensure_aware


@dataclass(frozen=True, slots=True)
class EvaluationInput:
    edge: bool
    attempts: list[Attempt]
    coverage: list[Coverage]
    dependencies: list[tuple[str, str, bool]]
    collection_trace_parent: str | None = None


class ReliabilityStore(Protocol):
    async def policy_options(self, service: str) -> dict: ...
    async def save_policy_options(self, service: str, options: dict) -> None: ...
    async def counters(
        self, service: str, route: str, start: datetime, end: datetime, replay: str | None
    ) -> list[RequestCounterSample]: ...
    async def replay_end(self, service: str, replay: str) -> datetime: ...
    async def read(
        self, service: str, start: datetime, end: datetime, replay: str | None, route: str | None
    ) -> EvaluationInput: ...
    async def save(self, result: dict, detection: Detection | None) -> dict: ...
    async def history(self, limit: int, offset: int) -> list[dict]: ...
    async def latest_live(self) -> list[dict]: ...
    async def evaluation(self, identity: str) -> dict | None: ...
    async def incidents(self, limit: int, offset: int) -> list[dict]: ...
    async def incident(self, identity: str) -> dict | None: ...
    async def evidence(self, identity: str) -> dict | None: ...


def serial(value):
    if isinstance(value, dict):
        return {key: serial(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [serial(item) for item in value]
    if isinstance(value, Fraction):
        return str(Decimal(value.numerator) / Decimal(value.denominator))
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    return value


def digest(value: dict) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


class ReliabilityService:
    def __init__(self, store: ReliabilityStore, clock: Clock, policy: SLOConfiguration) -> None:
        self.store = store
        self.clock = clock
        self.policy = policy

    @staticmethod
    def decode_options(options: dict) -> dict:
        values = dict(options)
        if values.get("tiers") is not None:
            values["tiers"] = tuple(BurnRateTier(**tier) for tier in values["tiers"])
        for key in ("latency_ms", "latency_target", "slice_target"):
            if key in values:
                values[key] = Decimal(values[key])
        if values.get("exclusions") is not None:
            values["exclusions"] = tuple(values["exclusions"])
        return values

    def configured_policy(
        self,
        *,
        target=None,
        tiers=None,
        exclusions=None,
        budget_days=None,
        minimum=None,
    ) -> SLOConfiguration:
        return replace(
            self.policy,
            target=self.policy.target if target is None else target,
            tiers=self.policy.tiers if tiers is None else tiers,
            exclusions=self.policy.exclusions if exclusions is None else exclusions,
            error_budget_window_days=self.policy.error_budget_window_days
            if budget_days is None
            else budget_days,
            low_traffic=replace(self.policy.low_traffic, minimum_requests=minimum)
            if minimum is not None
            else self.policy.low_traffic,
        )

    async def policy_view(self, service: str) -> dict:
        options = await self.store.policy_options(service)
        return {
            "service": service,
            "defaults": asdict(self.policy),
            "overrides": options,
            "revision": digest({"defaults": asdict(self.policy), "overrides": options}),
        }

    async def set_policy(self, service: str, options: dict, dry_run: bool) -> dict:
        await self.store.policy_options(service)
        values = self.decode_options(options)
        config = self.configured_policy(
            **{
                name: values[name]
                for name in ("target", "tiers", "exclusions", "budget_days", "minimum")
                if name in values
            }
        )
        if values.get("method") == "timeslices" and (
            config.error_budget_window_days * 1440 % values.get("slice_minutes", 5)
        ):
            raise ValueError("The slice duration must evenly divide the budget window")
        if not dry_run:
            await self.store.save_policy_options(service, options)
        return {
            "service": service,
            "overrides": options,
            "dry_run": dry_run,
            "revision": digest({"defaults": asdict(self.policy), "overrides": options}),
        }

    async def evaluate_configured(self, service: str, **arguments) -> dict:
        options = self.decode_options(await self.store.policy_options(service))
        return await self.evaluate(service, **(options | arguments))

    async def counter_evaluation(
        self,
        service: str,
        route: str,
        end: datetime | None,
        replay: str | None,
    ) -> dict:
        if replay and end is None:
            end = await self.store.replay_end(service, replay)
        end = ensure_aware(end or self.clock.now().replace(second=0, microsecond=0))
        configured = self.decode_options(await self.store.policy_options(service))
        policy = self.configured_policy(
            **{
                name: configured[name]
                for name in ("target", "tiers", "minimum")
                if name in configured
            }
        )
        minutes = max(tier.long_window_minutes for tier in policy.tiers)
        samples = await self.store.counters(
            service, route, end - timedelta(minutes=minutes), end, replay
        )
        return serial(
            {
                **evaluate_counters(samples, end, policy),
                "service": service,
                "route": route,
                "replay": replay,
                "evaluated_at": end,
                "policy_version": digest(asdict(policy)),
                "population": "explicit upstream eligible logical-request counters",
            }
        )

    async def evaluate(
        self,
        service: str,
        *,
        end: datetime | None = None,
        minutes: int = 5,
        replay: str | None = None,
        route: str | None = None,
        target: float | None = None,
        method: Literal["occurrences", "timeslices"] = "occurrences",
        latency_ms: Decimal = Decimal(250),
        latency_target: Decimal = Decimal("0.99"),
        slice_minutes: int = 5,
        slice_target: Decimal = Decimal("0.999"),
        merchant_minimum: int = 10,
        dry_run: bool = True,
        scheduled: bool = False,
        tiers: tuple | None = None,
        budget_days: int | None = None,
        minimum: int | None = None,
        exclusions: tuple[str, ...] | None = None,
        short_window_error_rate_threshold: float | None = None,
    ) -> dict:
        with trace_span(
            "pipeline.observe",
            attributes={
                "prohori.stage": "observe",
                "prohori.service": service,
                "prohori.replay_id": replay,
                "prohori.provenance": "replay" if replay else "observed",
            },
        ) as span:
            if replay and end is None:
                end = await self.store.replay_end(service, replay)
            end = ensure_aware(
                end if end is not None else self.clock.now().replace(second=0, microsecond=0)
            )
            if (
                not 1 <= minutes <= 43200
                or not 1 <= slice_minutes <= 60
                or not 0 < latency_target < 1
                or not 0 < slice_target < 1
                or not latency_ms.is_finite()
                or latency_ms <= 0
                or merchant_minimum < 1
            ):
                raise ValueError("Invalid reliability policy")
            policy = self.configured_policy(
                target=target,
                tiers=tiers,
                exclusions=exclusions,
                budget_days=budget_days,
                minimum=minimum,
            )
            if (
                not 1 <= policy.error_budget_window_days <= 30
                or (
                    method == "timeslices"
                    and policy.error_budget_window_days * 1440 % slice_minutes
                )
                or set(policy.exclusions)
                - {"active_canary_route", "local_rate_limit", "retry_deduplication"}
            ):
                raise ValueError("Invalid budget window, slice size or exclusions")
            history = max(
                minutes,
                policy.error_budget_window_days * 1440,
                *(tier.long_window_minutes for tier in policy.tiers),
            )
            data = await self.store.read(
                service, end - timedelta(minutes=history), end, replay, route
            )
            span.link(data.collection_trace_parent)
            snapshot = serial(
                {
                    **asdict(policy),
                    "method": method,
                    "latency_ms": latency_ms,
                    "latency_target": latency_target,
                    "merchant_minimum": merchant_minimum,
                    "slice_minutes": slice_minutes,
                    "slice_target": slice_target,
                    **(
                        {"short_window_error_rate_threshold": short_window_error_rate_threshold}
                        if short_window_error_rate_threshold is not None
                        else {}
                    ),
                }
            )
            version = digest(snapshot)
            result = Evaluator(
                data.attempts,
                data.coverage,
                policy,
                edge=data.edge,
                latency_ms=latency_ms,
                latency_target=Fraction(latency_target),
                merchant_minimum=merchant_minimum,
            ).evaluate(
                end,
                minutes,
                method=method,
                slice_minutes=slice_minutes,
                slice_target=Fraction(slice_target),
            )
            decision = detect(
                result,
                no_data_is_alert=policy.low_traffic.no_data_is_alert,
                short_window_error_rate_threshold=short_window_error_rate_threshold,
            )
            impact = result["impact"]
            incident_impact = bool(
                result["window"]["failed"]
                or impact["affected_pods"]
                or result["latency"]["violated"]
            )
            impact["confirmed_services"] = [service] if incident_impact else []
            impact["potential_services"] = (
                upstream_impact(service, data.dependencies) if incident_impact else []
            )
            result = serial(
                {
                    **result,
                    "service": service,
                    "route": route,
                    "replay": replay,
                    "evaluated_at": end,
                    "policy": snapshot,
                    "policy_version": version,
                    "calculation_version": 1,
                    "detection": asdict(decision) if decision else None,
                }
            )
            if scheduled:
                result["trigger_source"] = "scheduled"
                identity = {"scheduled_service": service, "scheduled_at": end.isoformat()}
            else:
                identity = result
            result["id"] = f"slo-{digest(identity)[:32]}"
            if not dry_run:
                if trace_parent():
                    result |= {"trace_parent": trace_parent(), "trace_id": trace_id()}
                result = await self.store.save(result, decision)
            span.set(
                **{
                    "prohori.evaluation_id": result["id"],
                    "prohori.incident_id": result.get("incident_id"),
                    "prohori.evidence_count": len(result["evidence_ids"]),
                    "prohori.policy_version": result["policy_version"],
                }
            )
            window = result["window"]["state"]
            span.finish(
                "evaluated" if window == "valid" else "insufficient_evidence", reason=window
            )
            return result
