from dataclasses import dataclass

from prohori.domain.value_objects import Severity


@dataclass(frozen=True, slots=True)
class Detection:
    condition: str
    severity: Severity


def detect(
    result: dict,
    *,
    no_data_is_alert: bool,
    short_window_error_rate_threshold: float | None = None,
) -> Detection | None:
    triggered = [tier["tier"] for tier in result["tiers"] if tier["triggered"]]
    if triggered:
        return Detection(
            "availability_burn", Severity.SEV_1 if min(triggered) <= 2 else Severity.SEV_2
        )
    window = result["window"]
    impact = result["impact"]
    if window["complete"] and window["state"] != "not_applicable":
        if any(
            item["eligible"] >= item["minimum_requests"] and item["sli"] < result["objective"]
            for item in result["merchants"]
        ):
            return Detection("merchant_degradation", Severity.SEV_2)
        latency = result["latency"]
        if window["state"] == "valid" and latency["violated"] and not latency["missing"]:
            return Detection("latency_objective", Severity.SEV_2)
    if len(impact["affected_pods"]) == 1 and impact["failed_attempts"]:
        return Detection("localized_pod_failure", Severity.SEV_2)
    if impact["canary_error_rate"] and impact["canary_error_rate"] > 1 - result["objective"]:
        return Detection("canary_degradation", Severity.SEV_2)
    if (
        short_window_error_rate_threshold is not None
        and window["complete"]
        and window["state"] == "valid"
        and window["error_rate"] is not None
        and float(window["error_rate"]) >= short_window_error_rate_threshold
    ):
        sev = Severity.SEV_2 if float(window["error_rate"]) >= 0.20 else Severity.SEV_3
        return Detection("short_window_error_rate", sev)
    if no_data_is_alert and window["state"] in {"no_data", "backend_unavailable"}:
        return Detection("telemetry_no_data", Severity.SEV_3)
    return None


def upstream_impact(service: str, dependencies: list[tuple[str, str, bool]]) -> list[str]:
    upstream = {}
    for caller, callee, user_visible in dependencies:
        if user_visible:
            upstream.setdefault(callee, set()).add(caller)
    seen, pending = {service}, [service]
    while pending:
        for caller in sorted(upstream.get(pending.pop(), set()) - seen):
            seen.add(caller)
            pending.append(caller)
    return sorted(seen - {service})
