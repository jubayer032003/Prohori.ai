from dataclasses import dataclass

from prohori.domain.value_objects import AutonomyLevel


@dataclass(frozen=True, slots=True)
class SafetyPolicy:
    default_autonomy: AutonomyLevel = AutonomyLevel.L0_OBSERVE
    human_change_recency_minutes: int = 30
    emergency_patterns: tuple[str, ...] = ("EMERGENCY-",)
    approval_required_levels: tuple[str, ...] = ("roll_back", "quarantine")
    recovery_ladder: tuple[str, ...] = (
        "retry_with_backoff",
        "refresh",
        "circuit_break",
        "fall_back",
        "roll_back",
        "quarantine",
        "escalate",
    )
    verification_hold_seconds: int = 300
    fail_closed: bool = True
