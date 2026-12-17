"""Source adapter for retrieving procurement records from the Prozorro API."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any, Self
from urllib.parse import urljoin

import httpx

from procure_stat.adapters.prozorro.http_client import RetryPolicy, get_with_retries
from procure_stat.adapters.prozorro.rate_limit import RequestRateLimiter
from procure_stat.domain.exceptions import SourceError


class ProzorroSource:
    """Reads procurement records from the official Prozorro API."""

    name = "prozorro"

    def __init__(
        self,
        base_url: str,
        *,
        client: httpx.Client | None = None,
        token: str | None = None,
        timeout: float = 30.0,
        retry_policy: RetryPolicy | None = None,
        max_pages: int = 1,
        requests_per_second: float = 5.0,
    ) -> None:
        if max_pages < 1:
            raise ValueError("max_pages has to be >= 1")

        self._base_url = base_url.rstrip("/") + "/"
        self._retry_policy = retry_policy or RetryPolicy()
        self._max_pages = max_pages
        self._rate_limiter = RequestRateLimiter(requests_per_second)
        self._owns_client = client is None

        headers = {}
        if token:
            headers["Authorization"] = f"Bearer {token}"

        self._client = client or httpx.Client(
            timeout=timeout,
            headers=headers,
        )

    def _get_json(self, url: str) -> dict[str, Any]:
        """Performs a GET request and validates the JSON response."""
        response = get_with_retries(
            self._client,
            url,
            self._retry_policy,
            rate_limit=self._rate_limiter.wait,
        )

        try:
            payload = response.json()
        except ValueError as exc:
            raise SourceError("Prozorro API returned invalid JSON.") from exc

        if not isinstance(payload, dict):
            raise SourceError("Prozorro API returned an unexpected response.")

        return payload

    @staticmethod
    def _localized_text(value: Any) -> str:
        """Extracts readable text from a string or multilingual Prozorro field."""
        if isinstance(value, str):
            return value.strip()

        if isinstance(value, dict):
            for language in ("uk", "en"):
                text = value.get(language)
                if isinstance(text, str) and text.strip():
                    return text.strip()

            for text in value.values():
                if isinstance(text, str) and text.strip():
                    return text.strip()

        return ""

    @staticmethod
    def _map_tender(tender: dict[str, Any], fallback_id: str) -> dict[str, Any]:
        """Maps a full Prozorro tender into the project's procurement schema."""
        value = tender.get("value")
        amount: int | float | None = None

        if isinstance(value, dict):
            raw_amount = value.get("amount")
            if (
                isinstance(raw_amount, (int, float))
                and not isinstance(raw_amount, bool)
                and raw_amount > 0
            ):
                amount = raw_amount

        entity = tender.get("procuringEntity")
        company = ""
        if isinstance(entity, dict):
            company = ProzorroSource._localized_text(entity.get("name"))

        title = ProzorroSource._localized_text(tender.get("title"))

        category = "General"
        items = tender.get("items")
        if isinstance(items, list) and items and isinstance(items[0], dict):
            classification = items[0].get("classification")
            if isinstance(classification, dict):
                category = ProzorroSource._localized_text(classification.get("description")) or str(
                    classification.get("id") or "General"
                )

        return {
            "id": str(tender.get("id") or fallback_id),
            "title": title,
            "company": company,
            "amount": amount,
            "category": category,
        }

    def _read_tender(self, tender_id: str) -> dict[str, Any]:
        """Fetches and maps a single tender's full details."""
        url = urljoin(self._base_url, f"tenders/{tender_id}")
        payload = self._get_json(url)
        tender = payload.get("data")

        if not isinstance(tender, dict):
            raise SourceError(f"Prozorro API returned invalid details for tender {tender_id}.")

        return self._map_tender(tender, tender_id)

    def read(self) -> Iterator[dict[str, Any]]:
        """Lazily retrieves tender details from a bounded number of API pages."""
        next_url = urljoin(self._base_url, "tenders")

        for _ in range(self._max_pages):
            payload = self._get_json(next_url)
            tenders = payload.get("data")

            if not isinstance(tenders, list):
                raise SourceError("Prozorro API returned an invalid tenders list.")

            for item in tenders:
                if not isinstance(item, dict):
                    raise SourceError("Prozorro API returned an invalid tender entry.")

                tender_id = item.get("id")
                if not isinstance(tender_id, str) or not tender_id.strip():
                    continue

                yield self._read_tender(tender_id)

            next_page = payload.get("next_page")
            if not isinstance(next_page, dict):
                break

            next_uri = next_page.get("uri")
            if not isinstance(next_uri, str) or not next_uri.strip():
                break

            next_url = urljoin(self._base_url, next_uri)

    def close(self) -> None:
        """Closes the HTTP client if this source created it."""
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
