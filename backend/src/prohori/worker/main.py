import asyncio
import logging
import signal
from contextlib import suppress

from prohori.bootstrap import build_container

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("prohori.worker")


async def run() -> None:
    container = build_container()
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for name in (signal.SIGINT, signal.SIGTERM):
        with suppress(NotImplementedError):
            loop.add_signal_handler(name, stop.set)
    try:
        logger.info("Worker initialized; telemetry replay dispatcher active")
        while not stop.is_set():
            worked = await container.replay.work_once()
            with suppress(TimeoutError):
                await asyncio.wait_for(
                    stop.wait(), timeout=0.1 if worked else container.settings.replay_poll_seconds
                )
    finally:
        await container.database.close()
        logger.info("Worker stopped cleanly")


if __name__ == "__main__":
    asyncio.run(run())
