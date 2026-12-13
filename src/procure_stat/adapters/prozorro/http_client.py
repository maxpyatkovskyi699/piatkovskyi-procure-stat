from __future__ import annotations

import random
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

import httpx

from procure_stat.domain.exceptions import SourceError

RETRYABLE_STATUS: frozenset[int] = frozenset({408, 429, 500, 502, 503, 504})


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    """Політика повторних запитів з експоненційною затримкою та jitter."""

    attempts: int = 4
    backoff_base: float = 0.5
    backoff_cap: float = 10.0
    jitter: float = 0.25

    def __post_init__(self) -> None:
        """Перевіряє коректність параметрів політики повторів та затримок."""
        if self.attempts < 1:
            raise ValueError("attempts має бути >= 1")
        if self.backoff_base < 0:
            raise ValueError("backoff_base має бути >= 0")
        if self.backoff_cap < 0:
            raise ValueError("backoff_cap має бути >= 0")
        if self.jitter < 0:
            raise ValueError("jitter має бути >= 0")

    def delay(self, attempt: int) -> float:
        """Обчислює затримку перед наступною спробою (1-based номер поточної спроби)."""
        step = max(0, attempt - 1)
        raw = min(self.backoff_cap, self.backoff_base * (2**step))
        jitter_offset = (
            float(random.uniform(0.0, self.jitter * raw)) if self.jitter > 0 and raw > 0 else 0.0
        )
        return float(raw + jitter_offset)


def retry_after(response: httpx.Response, now: datetime | None = None) -> float | None:
    """Зчитує заголовок Retry-After (у секундах або HTTP-даті) та повертає затримку в секундах."""
    raw_value = response.headers.get("Retry-After")
    if not raw_value:
        return None

    value = raw_value.strip()
    try:
        seconds = float(value)
        return max(0.0, seconds)
    except ValueError:
        pass

    try:
        target_dt = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None

    if target_dt.tzinfo is None:
        target_dt = target_dt.replace(tzinfo=UTC)

    current_dt = now if now is not None else datetime.now(UTC)
    if current_dt.tzinfo is None:
        current_dt = current_dt.replace(tzinfo=UTC)

    delta = (target_dt - current_dt).total_seconds()
    return max(0.0, float(delta))


def get_with_retries(
    client: httpx.Client,
    url: str,
    policy: RetryPolicy,
    params: Mapping[str, str | int] | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> httpx.Response:
    """Виконує GET-запит із повторами на мережевих збоях та ретраєбельних HTTP-статусах."""
    last_error: Exception | None = None

    for attempt in range(1, policy.attempts + 1):
        try:
            response = client.get(url, params=params)
        except httpx.TransportError as exc:
            last_error = exc
            if attempt == policy.attempts:
                break
            sleep(policy.delay(attempt))
            continue

        if response.status_code not in RETRYABLE_STATUS:
            if response.is_error:
                raise SourceError(f"{url} -> HTTP {response.status_code}")
            return response

        if attempt == policy.attempts:
            break

        header_delay = retry_after(response)
        sleep(header_delay if header_delay is not None else policy.delay(attempt))

    raise SourceError(f"{url}: вичерпано {policy.attempts} спроб") from last_error
