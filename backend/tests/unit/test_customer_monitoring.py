from datetime import UTC, datetime, timedelta

from prohori.application.customer_monitoring import CustomerMonitor


class Clock:
    def __init__(self) -> None:
        self.value = datetime(2026, 12, 5, 12, tzinfo=UTC)

    def now(self) -> datetime:
        return self.value


class Store:
    def __init__(self, result: dict) -> None:
        self.result = result
        self.opened: list[dict] = []

    async def active_project_services_for_monitoring(self) -> list[dict]:
        return [
            {
                "owner_user_id": "usr_a",
                "project_id": "proj_a",
                "environment": "production",
                "service_id": "svc_a",
                "service_name": "payment-api",
                "error_rate_alert_threshold": 0.05,
                "latency_threshold_ms": 500,
            }
        ]

    async def project_reliability(self, **values: object) -> dict:
        assert values["user_id"] == "usr_a"
        return self.result

    async def open_or_update_customer_incident(self, **values: object) -> str:
        self.opened.append(values)
        return "incident-a"


async def test_customer_monitor_opens_deduplicated_operational_conditions() -> None:
    store = Store(
        {
            "total_requests": 20,
            "error_rate": 0.25,
            "latency": {"p95_ms": 750},
            "evidence_ids": ["ev-a"],
        }
    )
    clock = Clock()
    monitor = CustomerMonitor(store, clock)

    await monitor.evaluate()

    assert [item["condition"] for item in store.opened] == [
        "immediate_operational_error_rate",
        "immediate_operational_latency",
    ]
    assert all(item["evidence_ids"] == ["ev-a"] for item in store.opened)


async def test_customer_monitor_requires_minimum_traffic_and_bounds_polling() -> None:
    store = Store(
        {
            "total_requests": 4,
            "error_rate": 1.0,
            "latency": {"p95_ms": 5_000},
            "evidence_ids": ["ev-a"],
        }
    )
    clock = Clock()
    monitor = CustomerMonitor(store, clock, interval=timedelta(minutes=1))

    await monitor.evaluate()
    store.result["total_requests"] = 100
    await monitor.evaluate()

    assert store.opened == []
