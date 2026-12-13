from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import Any
from urllib.parse import urljoin

import httpx

from procure_stat.adapters.prozorro.http_client import RetryPolicy, get_with_retries
from procure_stat.domain.exceptions import SourceError

DEFAULT_MAX_PAGES = 100


class ApiSource:
    """Джерело тендерних даних із HTTP/REST API з підтримкою одного запиту та пагінації."""

    def __init__(
        self,
        base_url: str,
        path: str = "/tenders",
        *,
        name: str = "api",
        client: httpx.Client | None = None,
        timeout: float = 10.0,
        retry_policy: RetryPolicy | None = None,
        per_page: int = 100,
    ) -> None:
        """Ініціалізує клієнт джерела API, параметри пагінації та політику повторів."""
        if per_page < 1:
            raise ValueError("per_page має бути >= 1")
        self.name: str = name
        self._base_url: str = base_url.rstrip("/") + "/"
        self._path: str = path.lstrip("/")
        self._timeout: float = timeout
        self._retry_policy: RetryPolicy = retry_policy or RetryPolicy()
        self._per_page: int = per_page
        self._client: httpx.Client | None = client
        self._owns_client: bool = client is None

    def _build_url(self) -> str:
        """Формує повний URL запиту з базової адреси та шляху ресурсу."""
        return urljoin(self._base_url, self._path)

    def _get_client(self) -> httpx.Client:
        """Повертає наявний `httpx.Client` або створює новий із заданим таймаутом."""
        if self._client is None:
            self._client = httpx.Client(timeout=self._timeout)
        return self._client

    def close(self) -> None:
        """Закриває внутрішній httpx.Client, якщо він створювався самим джерелом."""
        if self._owns_client and self._client is not None:
            self._client.close()
            self._client = None

    def _parse_items(self, payload: Any) -> list[dict[str, Any]]:
        """Перевіряє структуру JSON-відповіді та повертає список словників елементів."""
        raw_items: Any
        if isinstance(payload, list):
            raw_items = payload
        elif isinstance(payload, dict) and isinstance(payload.get("items"), list):
            raw_items = payload["items"]
        else:
            raise SourceError(f"{self._path}: неочікувана структура відповіді")

        items: list[dict[str, Any]] = []
        for item in raw_items:
            if not isinstance(item, dict):
                raise SourceError(f"{self._path}: елементи відповіді мають бути словниками")
            items.append({str(k): v for k, v in item.items()})

        return items

    def _read_page(self, params: Mapping[str, str | int] | None = None) -> list[dict[str, Any]]:
        """Виконує один HTTP-запит і повертає список сирих словників записів."""
        url = self._build_url()
        client = self._get_client()
        response = get_with_retries(
            client=client,
            url=url,
            policy=self._retry_policy,
            params=params,
        )

        try:
            payload: Any = response.json()
        except ValueError as exc:
            raise SourceError(f"{self._path}: невалідний JSON у відповіді") from exc

        return self._parse_items(payload)

    def read(
        self,
        params: Mapping[str, str | int] | None = None,
        *,
        max_pages: int | None = DEFAULT_MAX_PAGES,
    ) -> Iterator[dict[str, Any]]:
        """Ліниво віддає записи з API посторінково відповідно до протоколу Source."""
        if params is not None:
            yield from self._read_page(params=params)
            return

        for page_items in self.iter_pages(max_pages=max_pages):
            yield from page_items

    def iter_pages(
        self,
        *,
        start_page: int = 1,
        per_page: int | None = None,
        max_pages: int | None = DEFAULT_MAX_PAGES,
    ) -> Iterator[list[dict[str, Any]]]:
        """Ліниво читає сторінки поспіль, зупиняючись на порожній або неповній сторінці."""
        if start_page < 1:
            raise ValueError("start_page має бути >= 1")
        page_size = per_page if per_page is not None else self._per_page
        if page_size < 1:
            raise ValueError("per_page має бути >= 1")
        if max_pages is not None and max_pages < 1:
            raise ValueError("max_pages має бути >= 1")

        page = start_page
        fetched_pages = 0

        while True:
            items = self._read_page(params={"page": page, "per_page": page_size})
            if not items:
                break

            if max_pages is not None and fetched_pages >= max_pages:
                raise SourceError(
                    f"{self._path}: перевищено ліміт сторінок (max_pages={max_pages})"
                )

            yield items
            fetched_pages += 1

            if len(items) < page_size:
                break

            page += 1

    def read_all(
        self,
        *,
        start_page: int = 1,
        per_page: int | None = None,
        max_pages: int | None = DEFAULT_MAX_PAGES,
    ) -> list[dict[str, Any]]:
        """Збирає всі записи з усіх сторінок у єдиний список."""
        collected: list[dict[str, Any]] = []
        for page_items in self.iter_pages(
            start_page=start_page,
            per_page=per_page,
            max_pages=max_pages,
        ):
            collected.extend(page_items)
        return collected
