from __future__ import annotations

import asyncio

import pytest

from procure_stat.adapters.prozorro.rate_limit import (
    AsyncRequestRateLimiter,
    RequestRateLimiter,
)


class FakeClock:
    """A controllable clock for rate limiter tests."""

    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, delay: float) -> None:
        self.sleeps.append(delay)
        self.now += delay

    async def async_sleep(self, delay: float) -> None:
        self.sleeps.append(delay)
        self.now += delay
        await asyncio.sleep(0)


def test_sync_rate_limiter_enforces_request_interval() -> None:
    fake = FakeClock()
    limiter = RequestRateLimiter(
        requests_per_second=5.0,
        clock=fake.clock,
        sleep=fake.sleep,
    )

    limiter.wait()
    limiter.wait()
    limiter.wait()

    assert fake.sleeps == pytest.approx([0.2, 0.2])
    assert fake.now == pytest.approx(0.4)


def test_async_rate_limiter_enforces_request_interval() -> None:
    async def run() -> None:
        fake = FakeClock()
        limiter = AsyncRequestRateLimiter(
            requests_per_second=5.0,
            clock=fake.clock,
            sleep=fake.async_sleep,
        )

        await asyncio.gather(
            limiter.wait(),
            limiter.wait(),
            limiter.wait(),
        )

        assert fake.sleeps == pytest.approx([0.2, 0.2])
        assert fake.now == pytest.approx(0.4)

    asyncio.run(run())


@pytest.mark.parametrize("rate", [0.0, -1.0])
def test_sync_rate_limiter_rejects_invalid_rate(rate: float) -> None:
    with pytest.raises(ValueError):
        RequestRateLimiter(requests_per_second=rate)


@pytest.mark.parametrize("rate", [0.0, -1.0])
def test_async_rate_limiter_rejects_invalid_rate(rate: float) -> None:
    with pytest.raises(ValueError):
        AsyncRequestRateLimiter(requests_per_second=rate)
