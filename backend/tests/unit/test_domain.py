from datetime import UTC, datetime, timedelta, timezone

import pytest

from prohori.domain.entities.models import Service
from prohori.domain.exceptions import ValidationError
from prohori.domain.safety import SafetyPolicy
from prohori.domain.slo import BurnRateTier, LowTrafficPolicy, SLOConfiguration
from prohori.domain.value_objects import AutonomyLevel, ServiceId, ensure_aware


def test_service_identity_is_stable_and_explicit() -> None:
    first = Service(ServiceId("fx-rates-service"), "FX rates", "TEAM-PLATFORM", True, True)
    similar = Service(ServiceId("fx-rates-cache"), "FX rates cache", "TEAM-PLATFORM", False, False)
    assert first.id != similar.id
    assert first.id.value == "fx-rates-service"


def test_unknown_identifiers_are_not_normalized_by_value_object() -> None:
    supplied = ServiceId("fx-rate-service")
    assert supplied.value == "fx-rate-service"
    assert supplied != ServiceId("fx-rates-service")


def test_naive_timestamp_is_rejected() -> None:
    with pytest.raises(ValidationError, match="explicit UTC offset"):
        ensure_aware(datetime(2026, 12, 4, 2, 5))


def test_offset_timestamp_is_normalized_to_utc() -> None:
    value = datetime(2026, 12, 4, 8, 5, tzinfo=timezone(timedelta(hours=6)))
    assert ensure_aware(value) == datetime(2026, 12, 4, 2, 5, tzinfo=UTC)


def test_slo_configuration_validation() -> None:
    with pytest.raises(ValidationError):
        SLOConfiguration(
            target=1.0,
            error_budget_window_days=30,
            tiers=(BurnRateTier(1, 60, 5, 14.4),),
            exclusions=(),
            low_traffic=LowTrafficPolicy(100),
        )


def test_autonomy_default_is_conservative_and_fail_closed() -> None:
    policy = SafetyPolicy()
    assert policy.default_autonomy is AutonomyLevel.L0_OBSERVE
    assert policy.fail_closed is True
