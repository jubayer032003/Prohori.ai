from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from enum import StrEnum
from typing import TypeVar

T = TypeVar("T")


class CircuitOpen(RuntimeError):
    pass


class CircuitState(StrEnum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half-open"


class ResilientCall:
    def __init__(
        self, concurrency: int = 4, failure_threshold: int = 3, recovery_seconds: float = 10
    ) -> None:
        self._bulkhead = asyncio.Semaphore(concurrency)
        self.failure_threshold = failure_threshold
        self.recovery_seconds = recovery_seconds
        self.failures = 0
        self.opened_at = 0.0
        self.state = CircuitState.CLOSED

    async def run(self, operation: Callable[[], Awaitable[T]], retries: int = 1) -> T:
        if self.state == CircuitState.OPEN:
            if time.monotonic() - self.opened_at < self.recovery_seconds:
                raise CircuitOpen("telemetry circuit is open")
            self.state = CircuitState.HALF_OPEN
        async with self._bulkhead:
            for attempt in range(retries + 1):
                try:
                    result = await operation()
                    self.failures = 0
                    self.state = CircuitState.CLOSED
                    return result
                except Exception:
                    if attempt < retries:
                        await asyncio.sleep(0.1 * (attempt + 1))
                        continue
                    self.failures += 1
                    if self.failures >= self.failure_threshold:
                        self.state = CircuitState.OPEN
                        self.opened_at = time.monotonic()
                    raise
        raise RuntimeError("unreachable")
