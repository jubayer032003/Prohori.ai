import asyncio
import logging
import signal
from collections.abc import Awaitable, Callable
from contextlib import suppress

from prohori.bootstrap import build_container

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("prohori.worker")


async def poll(name: str, operation: Callable[[], Awaitable[None]], stop: asyncio.Event) -> None:
    while not stop.is_set():
        try:
            await operation()
        except Exception as exc:
            logger.warning("%s failed: %s", name, type(exc).__name__)
        with suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=2)


async def run() -> None:
    container = build_container()
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for name in (signal.SIGINT, signal.SIGTERM):
        with suppress(NotImplementedError):
            loop.add_signal_handler(name, stop.set)
    monitor = container.monitoring
    tasks = [asyncio.create_task(poll("notification", monitor.notify, stop))]
    tasks.append(
        asyncio.create_task(poll("investigation", container.investigations.work_once, stop))
    )
    tasks.append(asyncio.create_task(poll("reasoning-agent", container.agent.work_once, stop)))
    tasks.append(asyncio.create_task(poll("safety-expiry", container.safety.expire_due, stop)))
    if container.remediation:
        tasks.append(
            asyncio.create_task(poll("remediation", container.remediation.work_once, stop))
        )
    if monitor.ingest:
        tasks.append(asyncio.create_task(poll("ingestion", monitor.acquire, stop)))
    if monitor.services:
        tasks.append(asyncio.create_task(poll("evaluation", monitor.evaluate, stop)))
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
