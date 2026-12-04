from dataclasses import dataclass
from math import isfinite

from prohori.domain.exceptions import ValidationError


@dataclass(frozen=True, slots=True)
class BurnRateTier:
    tier: int
    long_window_minutes: int
    short_window_minutes: int
    threshold: float


@dataclass(frozen=True, slots=True)
class LowTrafficPolicy:
    minimum_requests: int
    no_data_is_alert: bool = True


@dataclass(frozen=True, slots=True)
class SLOConfiguration:
    target: float
    error_budget_window_days: int
    tiers: tuple[BurnRateTier, ...]
    exclusions: tuple[str, ...]
    low_traffic: LowTrafficPolicy

    def __post_init__(self) -> None:
        if not 0 < self.target < 1:
            raise ValidationError("SLO target must be between zero and one")
        if self.error_budget_window_days <= 0:
            raise ValidationError("Error-budget window must be positive")
        if not self.tiers:
            raise ValidationError("At least one burn-rate tier is required")
        if len({tier.tier for tier in self.tiers}) != len(self.tiers):
            raise ValidationError("Burn tier identifiers must be unique")
        if any(
            tier.tier < 1
            or not 0 < tier.short_window_minutes < tier.long_window_minutes <= 43200
            or not isfinite(tier.threshold)
            or tier.threshold <= 0
            for tier in self.tiers
        ):
            raise ValidationError("Invalid burn window or threshold")
        if self.low_traffic.minimum_requests < 1:
            raise ValidationError("Minimum traffic must be positive")
