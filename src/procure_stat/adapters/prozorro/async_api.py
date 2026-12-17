from __future__ import annotations

import asyncio
import logging
import math
from collections.abc import Iterator
from typing import Any

import httpx

from ...domain.exceptions import SourceError
from .async_client import Sleeper, aget_with_retries
from .http_client import RetryPolicy
from .rate_limit import AsyncRequestRateLimiter

logger = logging.getLogger(__name__)

MAX_PAGES = 200
DEFAULT_PER_PAGE = 100
DEFAULT_CONCURRENCY = 10


class AsyncApiSource:
    """Asynchronous tender data source with pagination and concurrency control using a semaphore."""

    def __init__(
        self,
        base_url: str,
        *,
        name: str = "async_api",
        per_page: int = DEFAULT_PER_PAGE,
        concurrency: int = DEFAULT_CONCURRENCY,
        policy: RetryPolicy | None = None,
        timeout: float = 10.0,
        headers: dict[str, str] | None = None,
        sleep: Sleeper | None = None,
        requests_per_second: float = 5.0,
    ) -> None:
        """Initializes the asynchronous source, pagination and concurrency limits, timeout, and retry policy."""
        if per_page < 1:
            raise ValueError("per_page has to be >= 1")
        if concurrency < 1:
            raise ValueError("concurrency has to be >= 1")

        self.name = name
        self._base_url = base_url.rstrip("/")
        self._per_page = per_page
        self._concurrency = concurrency
        self._policy = policy if policy is not None else RetryPolicy()
        self._timeout = timeout
        self._headers = headers or {}
        self._sleep = sleep
        self._requests_per_second = requests_per_second

        if requests_per_second <= 0:
            raise ValueError("requests_per_second has to be > 0")

    async def _fetch_page(
        self,
        client: httpx.AsyncClient,
        page: int,
        rate_limiter: AsyncRequestRateLimiter,
    ) -> tuple[list[dict[str, Any]], int]:
        """Fetches a single page and returns a tuple of (items, total)."""
        url = f"{self._base_url}/tenders"
        params = {"page": page, "per_page": self._per_page}

        if self._sleep is not None:
            response = await aget_with_retries(
                client,
                url,
                self._policy,
                params=params,
                sleep=self._sleep,
                rate_limit=rate_limiter.wait,
            )
        else:
            response = await aget_with_retries(
                client,
                url,
                self._policy,
                params=params,
                rate_limit=rate_limiter.wait,
            )

        payload = response.json()

        # Fallback for APIs without pagination that return the full list of items directly (without a 'total' wrapper).
        # If the number of items is >= per_page, it is impossible to distinguish a full list from a truncated first page without a 'total' field.
        if isinstance(payload, list):
            if len(payload) >= self._per_page:
                raise SourceError(
                    f"{url}: the list-format response contains {len(payload)} items (>= per_page={self._per_page}) "
                    "but lacks a 'total' field - impossible to determine the number of pages"
                )
            return payload, len(payload)

        items = payload.get("items", [])
        if "total" not in payload or payload["total"] is None:
            raise SourceError(f"{url}: the response is missing the mandatory field 'total'")
        total = int(payload["total"])
        return items, total

    async def fetch_all(self) -> list[dict[str, Any]]:
        """Collects all records from the API while preserving page order."""
        rate_limiter = AsyncRequestRateLimiter(self._requests_per_second)

        async with httpx.AsyncClient(timeout=self._timeout, headers=self._headers) as client:
            first_items, total = await self._fetch_page(client, 1, rate_limiter)
            if total <= 0 or not first_items:
                return list(first_items)

            pages = min(math.ceil(total / self._per_page), MAX_PAGES)
            logger.info("pages: %d, simultaneous requests: %d", pages, self._concurrency)

            if pages <= 1:
                return list(first_items)

            semaphore = asyncio.Semaphore(self._concurrency)

            async def one(number: int) -> list[dict[str, Any]]:
                async with semaphore:
                    page_items, _ = await self._fetch_page(client, number, rate_limiter)
                    return page_items

            rest = await asyncio.gather(*(one(n) for n in range(2, pages + 1)))

        items = list(first_items)
        for page_items in rest:
            items.extend(page_items)
        return items

    def read(self) -> Iterator[dict[str, Any]]:
        """Synchronous entry point for the Source protocol."""
        return iter(asyncio.run(self.fetch_all()))
