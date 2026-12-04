from dataclasses import dataclass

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
