from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum

from prohori.domain.exceptions import ValidationError


def ensure_aware(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValidationError("Timestamp must include an explicit UTC offset")
    return value.astimezone(UTC)


@dataclass(frozen=True, slots=True)
class ServiceId:
    value: str

    def __post_init__(self) -> None:
        if not self.value or self.value != self.value.strip():
            raise ValidationError("Service identifier must be non-empty and normalized")


@dataclass(frozen=True, slots=True)
class IdempotencyKey:
    value: str

    def __post_init__(self) -> None:
        if not 8 <= len(self.value) <= 128:
            raise ValidationError("Idempotency key length must be 8..128 characters")


@dataclass(frozen=True, slots=True)
class CorrelationContext:
    correlation_id: str
    causation_id: str | None = None


class Severity(StrEnum):
    SEV_1 = "SEV-1"
    SEV_2 = "SEV-2"
    SEV_3 = "SEV-3"
    UNATTRIBUTED = "UNATTRIBUTED"


class AutonomyLevel(StrEnum):
    L0_OBSERVE = "L0"
    L1_SUGGEST = "L1"
    L2_APPROVAL = "L2"
    L3_GUARDED = "L3"
