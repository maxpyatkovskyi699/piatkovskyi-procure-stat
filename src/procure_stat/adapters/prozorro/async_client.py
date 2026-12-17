from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping

import httpx

from procure_stat.domain.exceptions import SourceError

from .http_client import RETRYABLE_STATUS, RetryPolicy, retry_after

Sleeper = Callable[[float], Awaitable[None]]
RateLimiter = Callable[[], Awaitable[None]]


async def aget_with_retries(
    client: httpx.AsyncClient,
    url: str,
    policy: RetryPolicy,
    params: Mapping[str, str | int] | None = None,
    sleep: Sleeper = asyncio.sleep,
    rate_limit: RateLimiter | None = None,
) -> httpx.Response:
    """Performs an asynchronous GET request with retries for network failures and retryable HTTP status codes."""
    last_error: Exception | None = None

    for attempt in range(1, policy.attempts + 1):
        try:
            if rate_limit is not None:
                await rate_limit()
            response = await client.get(url, params=params)
        except httpx.TransportError as exc:
            last_error = exc
            if attempt == policy.attempts:
                break
            await sleep(policy.delay(attempt))
            continue

        if response.status_code not in RETRYABLE_STATUS:
            if response.is_error:
                raise SourceError(f"{url} -> HTTP {response.status_code}")
            return response

        if attempt == policy.attempts:
            break

        header_delay = retry_after(response)
        await sleep(header_delay if header_delay is not None else policy.delay(attempt))

    raise SourceError(f"{url}: exhausted {policy.attempts} attempts") from last_error
