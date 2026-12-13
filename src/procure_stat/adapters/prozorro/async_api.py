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

logger = logging.getLogger(__name__)

MAX_PAGES = 200
DEFAULT_PER_PAGE = 100
DEFAULT_CONCURRENCY = 10


class AsyncApiSource:
    """Асинхронне джерело тендерів із пагінацією та обмеженням паралельності через семафор."""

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
    ) -> None:
        """Ініціалізує асинхронне джерело, ліміти пагінації/конкурентності, таймаут і політику повторів."""
        if per_page < 1:
            raise ValueError("per_page має бути >= 1")
        if concurrency < 1:
            raise ValueError("concurrency має бути >= 1")

        self.name = name
        self._base_url = base_url.rstrip("/")
        self._per_page = per_page
        self._concurrency = concurrency
        self._policy = policy if policy is not None else RetryPolicy()
        self._timeout = timeout
        self._headers = headers or {}
        self._sleep = sleep

    async def _fetch_page(
        self, client: httpx.AsyncClient, page: int
    ) -> tuple[list[dict[str, Any]], int]:
        """Завантажує одну сторінку та повертає кортеж (items, total)."""
        url = f"{self._base_url}/tenders"
        params = {"page": page, "per_page": self._per_page}
        if self._sleep is not None:
            response = await aget_with_retries(
                client, url, self._policy, params=params, sleep=self._sleep
            )
        else:
            response = await aget_with_retries(client, url, self._policy, params=params)

        payload = response.json()

        # Fallback для API без пагінації, які повертають повний список елементів напряму (без обгортки з 'total').
        # Якщо елементів >= per_page, без 'total' неможливо відрізнити повний список від обрізаної 1-ї сторінки.
        if isinstance(payload, list):
            if len(payload) >= self._per_page:
                raise SourceError(
                    f"{url}: відповідь у форматі списку містить {len(payload)} елементів (>= per_page={self._per_page}) "
                    "без поля 'total' — неможливо визначити кількість сторінок"
                )
            return payload, len(payload)

        items = payload.get("items", [])
        if "total" not in payload or payload["total"] is None:
            raise SourceError(f"{url}: у відповіді відсутнє обов'язкове поле 'total'")
        total = int(payload["total"])
        return items, total

    async def fetch_all(self) -> list[dict[str, Any]]:
        """Збирає всі записи з API, зберігаючи порядок сторінок."""
        async with httpx.AsyncClient(timeout=self._timeout, headers=self._headers) as client:
            first_items, total = await self._fetch_page(client, 1)
            if total <= 0 or not first_items:
                return list(first_items)

            pages = min(math.ceil(total / self._per_page), MAX_PAGES)
            logger.info("сторінок: %d, одночасних запитів: %d", pages, self._concurrency)

            if pages <= 1:
                return list(first_items)

            semaphore = asyncio.Semaphore(self._concurrency)

            async def one(number: int) -> list[dict[str, Any]]:
                async with semaphore:
                    page_items, _ = await self._fetch_page(client, number)
                    return page_items

            rest = await asyncio.gather(*(one(n) for n in range(2, pages + 1)))

        items = list(first_items)
        for page_items in rest:
            items.extend(page_items)
        return items

    def read(self) -> Iterator[dict[str, Any]]:
        """Синхронний вхід для протоколу Source."""
        return iter(asyncio.run(self.fetch_all()))
