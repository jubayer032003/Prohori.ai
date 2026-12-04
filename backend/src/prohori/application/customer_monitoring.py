"""Scheduled customer reliability evaluation using the shared SLO engine results."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Protocol

from prohori.domain.ports.contracts import Clock


class CustomerMonitoringStore(Protocol):
    async def active_project_services_for_monitoring(self) -> list[dict[str, Any]]: ...

    async def project_reliability(
        self,
        *,
        user_id: str,
        project_id: str,
        minutes: int,
        service_id: str | None,
        now: datetime,
    ) -> dict[str, Any]: ...

    async def open_or_update_customer_incident(self, **values: Any) -> str | None: ...


class CustomerMonitor:
    """Create deduplicated short-window alerts without claiming a complete SLO window."""

    def __init__(
        self,
        store: CustomerMonitoringStore,
        clock: Clock,
        *,
        interval: timedelta = timedelta(minutes=1),
        minimum_requests: int = 5,
    ) -> None:
        self.store = store
        self.clock = clock
        self.interval = interval
        self.minimum_requests = minimum_requests
        self._last_evaluated_at: datetime | None = None

    async def evaluate(self) -> None:
        now = self.clock.now()
        if self._last_evaluated_at and now - self._last_evaluated_at < self.interval:
            return
        self._last_evaluated_at = now
        for service in await self.store.active_project_services_for_monitoring():
            result = await self.store.project_reliability(
                user_id=service["owner_user_id"],
                project_id=service["project_id"],
                minutes=60,
                service_id=service["service_id"],
                now=now,
            )
            total = int(result.get("total_requests") or 0)
            if total < self.minimum_requests:
                continue
            evidence_ids = list(result.get("evidence_ids") or [])[:50]
            error_rate = float(result.get("error_rate") or 0.0)
            p95_raw = (result.get("latency") or {}).get("p95_ms")
            p95_ms = float(p95_raw) if p95_raw is not None else None
            if error_rate >= float(service["error_rate_alert_threshold"]):
                await self._open(
                    service,
                    now,
                    condition="immediate_operational_error_rate",
                    severity="SEV-2" if error_rate >= 0.20 else "SEV-3",
                    summary=(
                        f"{service['service_name']} observed {error_rate:.2%} errors "
                        f"across {total} requests in the live window"
                    ),
                    error_rate=error_rate,
                    p95_ms=p95_ms,
                    evidence_ids=evidence_ids,
                )
            if p95_ms is not None and p95_ms >= float(service["latency_threshold_ms"]):
                await self._open(
                    service,
                    now,
                    condition="immediate_operational_latency",
                    severity="SEV-3",
                    summary=(
                        f"{service['service_name']} p95 latency reached {p95_ms:.0f} ms "
                        f"across {total} requests in the live window"
                    ),
                    error_rate=error_rate,
                    p95_ms=p95_ms,
                    evidence_ids=evidence_ids,
                )

    async def _open(
        self,
        service: dict[str, Any],
        now: datetime,
        **values: Any,
    ) -> None:
        await self.store.open_or_update_customer_incident(
            project_id=service["project_id"],
            environment=service["environment"],
            service_id=service["service_id"],
            service_name=service["service_name"],
            now=now,
            **values,
        )
