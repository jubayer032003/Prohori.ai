from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any


@dataclass(frozen=True, slots=True)
class ProviderRateLimits:
    rpm: int = 30
    rpd: int = 1_000
    tpm: int = 8_000
    tpd: int = 200_000


def empty_rate_state(now: datetime) -> dict[str, Any]:
    return {
        "minute_start": now.isoformat(),
        "day_start": now.isoformat(),
        "rpm_used": 0,
        "tpm_used": 0,
        "rpd_used": 0,
        "tpd_used": 0,
        "blocked_until": None,
        "block_reason": None,
        "provider_headers": None,
        "updated_at": now.isoformat(),
    }


def roll_windows(state: dict[str, Any], now: datetime) -> dict[str, Any]:
    updated = dict(state)
    minute_start = datetime.fromisoformat(updated["minute_start"])
    if now - minute_start >= timedelta(seconds=60):
        updated["minute_start"] = now.isoformat()
        updated["rpm_used"] = 0
        updated["tpm_used"] = 0
    day_start = datetime.fromisoformat(updated["day_start"])
    if now - day_start >= timedelta(hours=24):
        updated["day_start"] = now.isoformat()
        updated["rpd_used"] = 0
        updated["tpd_used"] = 0
    blocked_until = updated.get("blocked_until")
    if blocked_until and datetime.fromisoformat(blocked_until) <= now:
        updated["blocked_until"] = None
        updated["block_reason"] = None
    return updated


def check_and_reserve(
    state: dict[str, Any],
    limits: ProviderRateLimits,
    estimated_tokens: int,
    now: datetime,
) -> tuple[dict[str, Any], float | None, str | None]:
    current = roll_windows(state, now)
    if current.get("blocked_until"):
        until = datetime.fromisoformat(current["blocked_until"])
        if until > now:
            wait = round(max(0.5, (until - now).total_seconds()), 2)
            return current, wait, current.get("block_reason") or "provider_rate_limited"
    minute_reset = max(
        1.0,
        60.0 - (now - datetime.fromisoformat(current["minute_start"])).total_seconds(),
    )
    day_reset = max(
        1.0,
        86_400.0 - (now - datetime.fromisoformat(current["day_start"])).total_seconds(),
    )
    if current["rpd_used"] + 1 > limits.rpd:
        return current, round(day_reset, 2), "rpd_limit"
    if current["tpd_used"] + estimated_tokens > limits.tpd:
        return current, round(day_reset, 2), "tpd_limit"
    if current["rpm_used"] + 1 > limits.rpm:
        return current, round(minute_reset, 2), "rpm_limit"
    if current["tpm_used"] + estimated_tokens > limits.tpm:
        return current, round(minute_reset, 2), "tpm_limit"
    current["rpm_used"] += 1
    current["rpd_used"] += 1
    current["tpm_used"] += estimated_tokens
    current["tpd_used"] += estimated_tokens
    current["updated_at"] = now.isoformat()
    return current, None, None


def reconcile_usage(
    state: dict[str, Any],
    estimated_tokens: int,
    actual_tokens: int | None,
    rate_limit_headers: dict[str, Any] | None,
    retry_after_seconds: float | None,
    was_rate_limited: bool,
    now: datetime,
) -> dict[str, Any]:
    current = roll_windows(state, now)
    if actual_tokens is not None:
        delta = actual_tokens - estimated_tokens
        current["tpm_used"] = max(0, current["tpm_used"] + delta)
        current["tpd_used"] = max(0, current["tpd_used"] + delta)
    if rate_limit_headers:
        current["provider_headers"] = rate_limit_headers
        remaining_tokens = rate_limit_headers.get("remaining_tokens")
        reset_tokens = rate_limit_headers.get("reset_tokens_seconds")
        if (
            isinstance(remaining_tokens, int)
            and remaining_tokens < 400
            and isinstance(reset_tokens, (int, float))
            and reset_tokens > 0
        ):
            until = now + timedelta(seconds=min(60.0, float(reset_tokens)))
            current["blocked_until"] = until.isoformat()
            current["block_reason"] = "provider_tpm_low"
    if was_rate_limited:
        backoff = retry_after_seconds if retry_after_seconds and retry_after_seconds > 0 else 5.0
        until = now + timedelta(seconds=min(300.0, float(backoff)))
        current["blocked_until"] = until.isoformat()
        current["block_reason"] = "http_429"
    current["updated_at"] = now.isoformat()
    return current


def summarize_rate_state(
    state: dict[str, Any] | None, limits: ProviderRateLimits, now: datetime
) -> dict[str, Any]:
    current = roll_windows(state, now) if state else empty_rate_state(now)
    return {
        "rpm": {"used": current["rpm_used"], "limit": limits.rpm},
        "rpd": {"used": current["rpd_used"], "limit": limits.rpd},
        "tpm": {"used": current["tpm_used"], "limit": limits.tpm},
        "tpd": {"used": current["tpd_used"], "limit": limits.tpd},
        "throttled": bool(current.get("blocked_until")),
        "blocked_until": current.get("blocked_until"),
        "block_reason": current.get("block_reason"),
        "provider_headers": current.get("provider_headers"),
    }
