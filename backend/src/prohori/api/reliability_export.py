from datetime import datetime

from prometheus_client import CollectorRegistry, Gauge, generate_latest


def rules(service: str, version: str, tiers: list[dict]) -> dict:
    selectors = f'service="{service}",policy="{version}"'
    sample_time = f"prohori_slo_evaluated_at_seconds{{{selectors}}}"
    items = []
    for tier in tiers:
        scope = f'{selectors},tier="{tier["tier"]}"'
        items.append(
            {
                "alert": "ProhoriAvailabilityBurn",
                "expr": (
                    f"(prohori_slo_tier_triggered{{{scope}}} == 1) and on(service,policy) "
                    f"(time() - {sample_time} < 300) "
                    f"and on(service,policy) ({sample_time} <= time())"
                ),
                "labels": {
                    "severity": "page" if tier["tier"] <= 2 else "ticket",
                    "tier": str(tier["tier"]),
                },
                "annotations": {
                    "summary": f"{service} availability burn tier {tier['tier']}",
                    "description": (
                        f"Both {tier['long_window_minutes']}m and {tier['short_window_minutes']}m "
                        f"windows met {tier['threshold']}x under policy {version}."
                    ),
                },
            }
        )
    return {"groups": [{"name": f"prohori-{service}-{version[:12]}", "rules": items}]}


def metrics(rows: list[dict]) -> bytes:
    registry = CollectorRegistry()
    triggered = Gauge(
        "prohori_slo_tier_triggered",
        "Decision for a complete eligible pair of windows",
        ["service", "policy", "tier"],
        registry=registry,
    )
    evaluated = Gauge(
        "prohori_slo_evaluated_at_seconds",
        "Time represented by the latest live evaluation",
        ["service", "policy"],
        registry=registry,
    )
    for row in rows:
        scope = (row["service"], row["policy_version"])
        evaluated.labels(*scope).set(datetime.fromisoformat(row["evaluated_at"]).timestamp())
        for tier in row["tiers"]:
            if tier["triggered"] is not None:
                triggered.labels(*scope, str(tier["tier"])).set(int(tier["triggered"]))
    return generate_latest(registry)
