import asyncio
import logging
import signal
from collections.abc import Awaitable, Callable
from contextlib import suppress

from prohori.adapters.persistence.customer import SqlCustomerStore
from prohori.adapters.persistence.platform import PlatformStore
from prohori.adapters.telemetry.operational import OperationalTelemetry
from prohori.application.customer_monitoring import CustomerMonitor
from prohori.application.tracing import trace_span
from prohori.bootstrap import build_container

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("prohori.worker")


async def poll(
    name: str,
    operation: Callable[[], Awaitable[None]],
    stop: asyncio.Event,
    interval: int = 2,
) -> None:
    while not stop.is_set():
        try:
            with trace_span(f"worker.poll.{name}"):
                await operation()
        except Exception as exc:
            logger.warning("%s failed: %s", name, type(exc).__name__)
        with suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=interval)


async def run() -> None:
    container = build_container()
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for name in (signal.SIGINT, signal.SIGTERM):
        with suppress(NotImplementedError):
            loop.add_signal_handler(name, stop.set)
    if container.settings.strict_readiness:
        while await container.database.schema_status() != "ready":
            if stop.is_set():
                await container.database.close()
                return
            logger.warning("Waiting for database schema readiness")
            with suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), timeout=5)
    telemetry = OperationalTelemetry(
        container.settings.otlp_http_endpoint,
        "prohori-worker",
        "scheduler",
        acceptance=container.settings.environment == "development"
        and container.settings.trace_acceptance,
    )
    monitor = container.monitoring
    customer_store = SqlCustomerStore(
        container.database,
        max_projects_per_workspace=container.settings.customer_max_projects_per_workspace,
        max_keys_per_project=container.settings.customer_max_keys_per_project,
        max_services_per_project=container.settings.customer_max_services_per_project,
        ingest_rpm_limit=container.settings.customer_ingest_rpm,
        ingest_daily_request_limit=container.settings.customer_ingest_daily_requests,
        ingest_daily_bytes_limit=container.settings.customer_ingest_daily_bytes,
    )
    customer_monitor = CustomerMonitor(customer_store, container.clock)
    operations = [
        ("notification", monitor.notify),
        ("investigation", container.investigations.work_once),
        ("reasoning-agent", container.agent.work_once),
        ("safety-expiry", container.safety.expire_due),
        ("scenario-lab", container.scenario_lab.work_once),
        ("customer-evaluation", customer_monitor.evaluate),
    ]
    if container.remediation:
        operations.append(("remediation", container.remediation.work_once))
    if monitor.ingest:
        operations.append(("ingestion", monitor.acquire))
    if monitor.services:
        operations.append(("evaluation", monitor.evaluate))
    async with telemetry.running():
        await dispatch(container, stop, operations)


async def dispatch(container, stop, operations) -> None:
    tasks = [asyncio.create_task(poll(name, operation, stop)) for name, operation in operations]
    if container.settings.strict_readiness:
        store = PlatformStore(container.database)
        tasks.append(asyncio.create_task(poll("heartbeat", store.heartbeat, stop, 5)))
    try:
        logger.info("Worker initialized; telemetry replay dispatcher active")
        while not stop.is_set():
            try:
                worked = await container.replay.work_once()
            except Exception as exc:
                logger.warning("replay failed: %s", type(exc).__name__)
                worked = False
            with suppress(TimeoutError):
                await asyncio.wait_for(
                    stop.wait(), timeout=0.1 if worked else container.settings.replay_poll_seconds
                )
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await container.database.close()
        logger.info("Worker stopped cleanly")


if __name__ == "__main__":
    asyncio.run(run())
