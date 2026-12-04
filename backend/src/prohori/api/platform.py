import asyncio
import time
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import httpx
from sqlalchemy.exc import SQLAlchemyError

METRIC_NAMES = {
    "heartbeat": "worker_heartbeat_timestamp_seconds",
    "ingested": "observation_ingested_timestamp_seconds",
    "evaluated": "evaluation_completed_timestamp_seconds",
}
ALERTS = (
    "ProhoriPageBurn",
    "ProhoriWorkerStalledOrActionQueueOld",
    "ProhoriControllerRevertedAction",
)


def exposition(snapshot: dict) -> bytes:
    return "".join(
        f"prohori_{METRIC_NAMES.get(key, key)} {float(value)}\n"
        for key, value in snapshot.items()
        if value is not None
    ).encode()


async def platform_status(store, container, prometheus_url: str, ha: bool, target: float) -> dict:
    async def state() -> dict | None:
        try:
            async with asyncio.timeout(1.2):
                return await store.snapshot()
        except (SQLAlchemyError, TimeoutError, OSError):
            return None

    async def reasoning() -> dict:
        try:
            async with asyncio.timeout(1.2):
                details = await container.agent.providers()
        except (SQLAlchemyError, TimeoutError, OSError):
            return {"provider": container.settings.reasoning_provider, "status": "unknown"}
        primary = details["primary"]
        observed = details.get("last_observed") or {}
        return {
            "provider": primary["provider"],
            "status": primary["status"],
            "last_observed_at": observed.get("at"),
        }

    async def monitoring() -> tuple[list | None, list | None]:
        if not ha:
            return None, None
        async with httpx.AsyncClient(base_url=prometheus_url, timeout=2) as client:

            async def request(path, params=None):
                try:
                    data = (await client.get(path, params=params)).raise_for_status().json()
                    return data["data"]
                except (httpx.HTTPError, ValueError, KeyError):
                    return None

            result, rules = await asyncio.gather(
                request(
                    "/api/v1/query",
                    {
                        "query": " or on(__name__,job,instance,server) ".join(
                            (
                                "probe_success{job='platform-probe'}",
                                "prohori_platform_probe_availability_1h",
                                "prohori_platform_probe_coverage_1h",
                                "prohori_platform_probe_eligible_1h",
                                "haproxy_server_status{proxy='replicas',state='UP'}",
                            )
                        )
                    },
                ),
                request("/api/v1/rules", {"type": "alert"}),
            )
        return result.get("result", []) if result else None, rules.get(
            "groups", []
        ) if rules else None

    persisted, (series, groups), telemetry, dependency, provider = await asyncio.gather(
        state(),
        monitoring(),
        container.telemetry.status(),
        container.database.schema_status(),
        reasoning(),
    )
    now = time.time()
    heartbeat = persisted and persisted["heartbeat"]
    age = now - float(heartbeat) if heartbeat is not None else None
    samples: dict[str, Any] = {}
    replicas = {}
    for item in series or []:
        labels = item["metric"]
        if labels["__name__"] == "haproxy_server_status":
            replicas[labels["server"]] = (
                "healthy" if float(item["value"][1]) == 1 else "unavailable"
            )
        else:
            samples[labels["__name__"]] = float(item["value"][1])
    measured = samples.get("prohori_platform_probe_availability_1h")
    coverage = samples.get("prohori_platform_probe_coverage_1h")
    alerts = [
        {
            "name": rule["name"],
            "state": rule["state"],
            "active_since": min(
                (item["activeAt"] for item in rule.get("alerts", []) if item.get("activeAt")),
                default=None,
            ),
            "runbook": rule.get("annotations", {}).get("runbook"),
            "query": rule["query"],
        }
        for group in groups or []
        for rule in group["rules"]
        if rule["name"] in ALERTS
    ]
    return {
        "observed_at": datetime.now(UTC),
        "database": dependency,
        "replicas": replicas,
        "load_balancer": (
            "disabled"
            if not ha
            else "unknown"
            if "probe_success" not in samples
            else "healthy"
            if samples["probe_success"] == 1
            else "unavailable"
        ),
        "worker": {
            "status": "unknown" if age is None else "degraded" if age > 45 else "healthy",
            "heartbeat_age_seconds": age,
        },
        "telemetry": telemetry,
        "queue": {
            key: float(value) if isinstance(value, Decimal) else value
            for key, value in persisted.items()
        }
        if persisted is not None
        else None,
        "reasoning": provider,
        "simulator": "enabled" if container.remediation else "disabled",
        "slo": {
            "target": target,
            "measured": measured,
            "coverage": coverage,
            "eligible": samples.get("prohori_platform_probe_eligible_1h"),
            "history": "complete" if coverage == 1 else "incomplete",
            "burn": (1 - measured) / (1 - target) if measured is not None else None,
            "error_budget_remaining": max(0, 1 - (1 - measured) / (1 - target))
            if measured is not None and coverage == 1
            else None,
        },
        "alerts": alerts if groups is not None else None,
    }
