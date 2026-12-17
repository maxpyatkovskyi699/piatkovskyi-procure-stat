from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import Any
from urllib.parse import urljoin

import httpx

from procure_stat.adapters.prozorro.http_client import RetryPolicy, get_with_retries
from procure_stat.adapters.prozorro.rate_limit import RequestRateLimiter
from procure_stat.domain.exceptions import SourceError

DEFAULT_MAX_PAGES = 100


class ApiSource:
    """Tender data source using an HTTP/REST API with support for single requests and pagination."""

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
        requests_per_second: float = 5.0,
    ) -> None:
        """Initializes the API source client, pagination settings, and retry policy."""
        if per_page < 1:
            raise ValueError("per_page has to be >= 1")
        self.name: str = name
        self._base_url: str = base_url.rstrip("/") + "/"
        self._path: str = path.lstrip("/")
        self._timeout: float = timeout
        self._retry_policy: RetryPolicy = retry_policy or RetryPolicy()
        self._per_page: int = per_page
        self._rate_limiter = RequestRateLimiter(requests_per_second)
        self._client: httpx.Client | None = client
        self._owns_client: bool = client is None

    def _build_url(self) -> str:
        """Builds the full request URL from the base URL and resource path."""
        return urljoin(self._base_url, self._path)

    def _get_client(self) -> httpx.Client:
        """Returns the existing `httpx.Client` or creates a new one with the specified timeout."""
        if self._client is None:
            self._client = httpx.Client(timeout=self._timeout)
        return self._client

    def close(self) -> None:
        """Closes the internal httpx.Client if it was created by the source itself."""
        if self._owns_client and self._client is not None:
            self._client.close()
            self._client = None

    def _parse_items(self, payload: Any) -> list[dict[str, Any]]:
        """Validates the JSON response structure and returns a list of item dictionaries."""
        raw_items: Any
        if isinstance(payload, list):
            raw_items = payload
        elif isinstance(payload, dict) and isinstance(payload.get("items"), list):
            raw_items = payload["items"]
        else:
            raise SourceError(f"{self._path}: unexpected response structure")

        items: list[dict[str, Any]] = []
        for item in raw_items:
            if not isinstance(item, dict):
                raise SourceError(f"{self._path}: response elements must be dictionaries")
            items.append({str(k): v for k, v in item.items()})

        return items

    def _read_page(self, params: Mapping[str, str | int] | None = None) -> list[dict[str, Any]]:
        """Performs a single HTTP request and returns a list of raw record dictionaries."""
        url = self._build_url()
        client = self._get_client()
        response = get_with_retries(
            client=client,
            url=url,
            policy=self._retry_policy,
            params=params,
            rate_limit=self._rate_limiter.wait,
        )

        try:
            payload: Any = response.json()
        except ValueError as exc:
            raise SourceError(f"{self._path}: invalid JSON in response") from exc

        return self._parse_items(payload)

    def read(
        self,
        params: Mapping[str, str | int] | None = None,
        *,
        max_pages: int | None = DEFAULT_MAX_PAGES,
    ) -> Iterator[dict[str, Any]]:
        """Lazily yields records from the API page by page according to the Source protocol."""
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
        """Lazily reads consecutive pages, stopping when an empty or incomplete page is encountered."""
        if start_page < 1:
            raise ValueError("start_page has to be >= 1")
        page_size = per_page if per_page is not None else self._per_page
        if page_size < 1:
            raise ValueError("per_page has to be >= 1")
        if max_pages is not None and max_pages < 1:
            raise ValueError("max_pages has to be >= 1")

        page = start_page
        fetched_pages = 0

        while True:
            items = self._read_page(params={"page": page, "per_page": page_size})
            if not items:
                break

            if max_pages is not None and fetched_pages >= max_pages:
                raise SourceError(f"{self._path}: page limit exceeded (max_pages={max_pages})")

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
        """Collects all records from all pages into a single list."""
        collected: list[dict[str, Any]] = []
        for page_items in self.iter_pages(
            start_page=start_page,
            per_page=per_page,
            max_pages=max_pages,
        ):
            collected.extend(page_items)
        return collected
