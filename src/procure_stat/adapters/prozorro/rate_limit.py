from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from threading import Lock


class RequestRateLimiter:
    """Limits the frequency of synchronous HTTP requests."""

    def __init__(
        self,
        requests_per_second: float = 5.0,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if requests_per_second <= 0:
            raise ValueError("requests_per_second has to be > 0")

        self._interval = 1.0 / requests_per_second
        self._clock = clock
        self._sleep = sleep
        self._next_request_at = 0.0
        self._lock = Lock()

    def wait(self) -> None:
        """Waits until another request is allowed to start."""
        with self._lock:
            now = self._clock()
            delay = max(0.0, self._next_request_at - now)
            self._next_request_at = max(now, self._next_request_at) + self._interval

            if delay > 0:
                self._sleep(delay)


class AsyncRequestRateLimiter:
    """Limits the frequency of asynchronous HTTP requests."""

    def __init__(
        self,
        requests_per_second: float = 5.0,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        if requests_per_second <= 0:
            raise ValueError("requests_per_second has to be > 0")

        self._interval = 1.0 / requests_per_second
        self._clock = clock
        self._sleep = sleep
        self._next_request_at = 0.0
        self._lock = asyncio.Lock()

    async def wait(self) -> None:
        """Waits asynchronously until another request is allowed to start."""
        async with self._lock:
            now = self._clock()
            delay = max(0.0, self._next_request_at - now)
            self._next_request_at = max(now, self._next_request_at) + self._interval

            if delay > 0:
                await self._sleep(delay)
