import asyncio
import logging
import signal
from contextlib import suppress
from datetime import UTC, datetime

from prohori.bootstrap import Container, build_container

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("prohori.worker")


async def schedule(container: Container, stop: asyncio.Event) -> None:
    services = tuple(dict.fromkeys(container.settings.slo_scheduled_services))
    interval = container.settings.slo_schedule_minutes * 60
    while not stop.is_set():
        now = container.reliability.clock.now().timestamp()
        boundary = datetime.fromtimestamp(now // interval * interval, UTC)
        for service in services:
            if stop.is_set():
                return
            try:
                await container.reliability.evaluate_configured(
                    service, end=boundary, dry_run=False
                )
            except Exception as exc:
                logger.warning("Scheduled reliability evaluation failed: %s", type(exc).__name__)
        wait = max(
            0.1, boundary.timestamp() + interval - container.reliability.clock.now().timestamp()
        )
        with suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=wait)


async def run() -> None:
    container = build_container()
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for name in (signal.SIGINT, signal.SIGTERM):
        with suppress(NotImplementedError):
            loop.add_signal_handler(name, stop.set)
    scheduled = (
        asyncio.create_task(schedule(container, stop))
        if container.settings.slo_scheduled_services
        else None
    )
    try:
        logger.info("Worker initialized; telemetry replay dispatcher active")
        while not stop.is_set():
            worked = await container.replay.work_once()
            with suppress(TimeoutError):
                await asyncio.wait_for(
                    stop.wait(), timeout=0.1 if worked else container.settings.replay_poll_seconds
                )
    finally:
        if scheduled is not None:
            scheduled.cancel()
            with suppress(asyncio.CancelledError):
                await scheduled
        await container.database.close()
        logger.info("Worker stopped cleanly")


if __name__ == "__main__":
    asyncio.run(run())
