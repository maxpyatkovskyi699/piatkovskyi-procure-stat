from __future__ import annotations

import asyncio
import uuid
from typing import Any

import httpx
import pytest

from procure_stat.adapters.prozorro.async_api import AsyncApiSource
from procure_stat.adapters.prozorro.async_client import aget_with_retries
from procure_stat.adapters.prozorro.http_client import RetryPolicy
from procure_stat.domain.exceptions import SourceError

CATEGORIES = [
    "Electricity",
    "Computer equipment",
    "Office supplies",
    "Construction works",
    "Transportation services",
    "Medical equipment",
]

COMPANIES = [
    "State Enterprise Medical Procurement of Ukraine",
    "Ukrzaliznytsia JSC",
    "Kyivpastrans Municipal Enterprise",
    "Department of Education and Science",
    "City Council Executive Committee",
    "Municipal Clinical Hospital",
]


def _make_records(count: int) -> list[dict[str, Any]]:
    """Generates records in the procurements table format (id, title, company, amount, category)."""
    records: list[dict[str, Any]] = []
    for i in range(count):
        num = i + 1
        records.append(
            {
                "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, f"procure-stat-item-{num}")),
                "title": f"procurement of goods and services #{num}",
                "company": COMPANIES[i % len(COMPANIES)],
                "amount": None if num % 7 == 0 else float(100_000 + num * 12_500),
                "category": CATEGORIES[i % len(CATEGORIES)],
            }
        )
    return records


class Recorder:
    """Mock transport based on httpx.MockTransport for testing pagination, errors, and semaphore behavior."""

    def __init__(
        self,
        *,
        total: int | None = 250,
        page_size: int = 100,
        delay: float = 0.0,
        fail_on_page: int | None = None,
        page_statuses: dict[int, list[int]] | None = None,
    ) -> None:
        self.records = _make_records(total) if total is not None else []
        self.total = total
        self.page_size = page_size
        self.delay = delay
        self.fail_on_page = fail_on_page
        self.page_statuses: dict[int, list[int]] = {
            k: list(v) for k, v in (page_statuses or {}).items()
        }

        self.in_flight = 0
        self.peak = 0
        self.requested_pages: list[int] = []

    async def handler(self, request: httpx.Request) -> httpx.Response:
        self.in_flight += 1
        self.peak = max(self.peak, self.in_flight)
        try:
            if self.delay > 0:
                await asyncio.sleep(self.delay)

            page = int(request.url.params.get("page", "1"))
            per_page = int(request.url.params.get("per_page", str(self.page_size)))
            self.requested_pages.append(page)

            if self.page_statuses.get(page):
                code = self.page_statuses[page].pop(0)
                if code != 200:
                    return httpx.Response(code, json={"error": f"status {code}"})

            if self.fail_on_page is not None and page == self.fail_on_page:
                return httpx.Response(500, json={"error": "page failure"})

            start = (page - 1) * per_page
            items = self.records[start : start + per_page]

            body: dict[str, Any] = {"items": items}
            if self.total is not None:
                body["total"] = self.total
            return httpx.Response(200, json=body)
        finally:
            self.in_flight -= 1


def _install_mock(monkeypatch: pytest.MonkeyPatch, recorder: Recorder) -> None:
    transport = httpx.MockTransport(recorder.handler)
    orig_init = httpx.AsyncClient.__init__

    def patched_init(self: httpx.AsyncClient, *args: Any, **kwargs: Any) -> None:
        kwargs["transport"] = transport
        orig_init(self, *args, **kwargs)

    monkeypatch.setattr(httpx.AsyncClient, "__init__", patched_init)


def test_all_pages_are_collected(monkeypatch: pytest.MonkeyPatch) -> None:
    recorder = Recorder(total=250, page_size=100)
    _install_mock(monkeypatch, recorder)

    async def run() -> list[dict[str, Any]]:
        return await AsyncApiSource("http://fake.local", per_page=100, concurrency=3).fetch_all()

    items = asyncio.run(run())
    assert len(items) == 250


def test_semaphore_limits_simultaneous_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    """The number of concurrent requests must not exceed the specified limit."""
    recorder = Recorder(total=900, page_size=100, delay=0.02)
    _install_mock(monkeypatch, recorder)

    async def run() -> list[dict[str, Any]]:
        return await AsyncApiSource("http://fake.local", per_page=100, concurrency=3).fetch_all()

    items = asyncio.run(run())
    assert len(items) == 900
    assert recorder.peak <= 3


def test_order_matches_sequential_and_each_page_requested_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    recorder = Recorder(total=350, page_size=100, delay=0.01)
    _install_mock(monkeypatch, recorder)

    async def run() -> list[dict[str, Any]]:
        return await AsyncApiSource("http://fake.local", per_page=100, concurrency=4).fetch_all()

    items = asyncio.run(run())
    assert items == _make_records(350)
    assert sorted(recorder.requested_pages) == [1, 2, 3, 4]
    assert len(recorder.requested_pages) == len(set(recorder.requested_pages))


def test_missing_total_raises_source_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """A missing total field in the API response must raise SourceError."""
    no_total = Recorder(total=None, page_size=100)
    _install_mock(monkeypatch, no_total)

    with pytest.raises(SourceError, match="total"):
        asyncio.run(AsyncApiSource("http://fake.local", per_page=100).fetch_all())


def test_short_first_page_does_not_raise(monkeypatch: pytest.MonkeyPatch) -> None:
    """A short first page (fewer records than per_page, with total present) must not cause an error."""
    short_first = Recorder(total=35, page_size=100)
    _install_mock(monkeypatch, short_first)

    items = asyncio.run(AsyncApiSource("http://fake.local", per_page=100).fetch_all())
    assert len(items) == 35
    assert short_first.requested_pages == [1]


def test_error_on_any_page_stops_collection(monkeypatch: pytest.MonkeyPatch) -> None:
    recorder = Recorder(total=400, page_size=100, fail_on_page=3)
    _install_mock(monkeypatch, recorder)

    source = AsyncApiSource(
        "http://fake.local",
        per_page=100,
        concurrency=2,
        policy=RetryPolicy(attempts=1),
    )

    with pytest.raises(SourceError):
        asyncio.run(source.fetch_all())


def test_waiting_does_not_block_the_event_loop(monkeypatch: pytest.MonkeyPatch) -> None:
    """A delay between retries must allow other tasks to run in the event loop."""
    recorder = Recorder(
        total=200,
        page_size=100,
        page_statuses={2: [503, 200]},
    )
    _install_mock(monkeypatch, recorder)

    events: list[str] = []

    async def fake_sleep(_delay: float) -> None:
        await asyncio.sleep(0.02)

    source = AsyncApiSource(
        "http://fake.local",
        per_page=100,
        policy=RetryPolicy(attempts=2),
        sleep=fake_sleep,
    )

    async def fetch_task() -> None:
        await source.fetch_all()
        events.append("request")

    async def neighbor_task() -> None:
        await asyncio.sleep(0.005)
        events.append("concurrent task")

    async def go() -> list[str]:
        await asyncio.gather(fetch_task(), neighbor_task())
        return events

    assert asyncio.run(go()) == ["concurrent task", "request"]


def test_async_rate_limiter_is_called_before_every_retry() -> None:
    async def run() -> None:
        statuses = [503, 503, 200]
        requests: list[httpx.Request] = []
        rate_limit_calls: list[int] = []

        async def handler(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            status = statuses.pop(0)
            return httpx.Response(
                status,
                json={"items": [], "total": 0},
            )

        async def rate_limit() -> None:
            rate_limit_calls.append(1)

        async def fake_sleep(_delay: float) -> None:
            await asyncio.sleep(0)

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
            base_url="http://fake.local",
        ) as client:
            response = await aget_with_retries(
                client,
                "/tenders",
                RetryPolicy(attempts=3, backoff_base=0.01, jitter=0.0),
                sleep=fake_sleep,
                rate_limit=rate_limit,
            )

        assert response.status_code == 200
        assert len(requests) == 3
        assert len(rate_limit_calls) == 3

    asyncio.run(run())


def test_async_transport_error_is_retried() -> None:
    async def run() -> None:
        requests = 0
        delays: list[float] = []

        async def handler(request: httpx.Request) -> httpx.Response:
            nonlocal requests
            requests += 1

            if requests == 1:
                raise httpx.ConnectError("Connection failed", request=request)

            return httpx.Response(200, json={"items": []})

        async def fake_sleep(delay: float) -> None:
            delays.append(delay)

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
            base_url="http://fake.local",
        ) as client:
            response = await aget_with_retries(
                client,
                "/tenders",
                RetryPolicy(attempts=2, backoff_base=0.1, jitter=0.0),
                sleep=fake_sleep,
            )

        assert response.status_code == 200
        assert requests == 2
        assert delays == [0.1]

    asyncio.run(run())


def test_async_transport_error_exhausts_retries() -> None:
    async def run() -> None:
        requests = 0

        async def handler(request: httpx.Request) -> httpx.Response:
            nonlocal requests
            requests += 1
            raise httpx.ConnectError("Connection failed", request=request)

        async def fake_sleep(_delay: float) -> None:
            pass

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
            base_url="http://fake.local",
        ) as client:
            with pytest.raises(SourceError, match="exhausted 3 attempts"):
                await aget_with_retries(
                    client,
                    "/tenders",
                    RetryPolicy(attempts=3),
                    sleep=fake_sleep,
                )

        assert requests == 3

    asyncio.run(run())


def test_async_retryable_status_exhausts_retries() -> None:
    async def run() -> None:
        requests = 0

        async def handler(request: httpx.Request) -> httpx.Response:
            nonlocal requests
            requests += 1
            return httpx.Response(503)

        async def fake_sleep(_delay: float) -> None:
            pass

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
            base_url="http://fake.local",
        ) as client:
            with pytest.raises(SourceError, match="exhausted 2 attempts"):
                await aget_with_retries(
                    client,
                    "/tenders",
                    RetryPolicy(attempts=2),
                    sleep=fake_sleep,
                )

        assert requests == 2

    asyncio.run(run())


def test_async_non_retryable_status_fails_immediately() -> None:
    async def run() -> None:
        requests = 0

        async def handler(request: httpx.Request) -> httpx.Response:
            nonlocal requests
            requests += 1
            return httpx.Response(400)

        async def fake_sleep(_delay: float) -> None:
            pytest.fail("Sleep must not be called for HTTP 400")

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
            base_url="http://fake.local",
        ) as client:
            with pytest.raises(SourceError, match="HTTP 400"):
                await aget_with_retries(
                    client,
                    "/tenders",
                    RetryPolicy(attempts=4),
                    sleep=fake_sleep,
                )

        assert requests == 1

    asyncio.run(run())


def test_async_retry_after_header_is_respected() -> None:
    async def run() -> None:
        requests = 0
        delays: list[float] = []

        async def handler(request: httpx.Request) -> httpx.Response:
            nonlocal requests
            requests += 1

            if requests == 1:
                return httpx.Response(429, headers={"Retry-After": "3"})

            return httpx.Response(200)

        async def fake_sleep(delay: float) -> None:
            delays.append(delay)

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
            base_url="http://fake.local",
        ) as client:
            response = await aget_with_retries(
                client,
                "/tenders",
                RetryPolicy(attempts=2, backoff_base=0.1, jitter=0.0),
                sleep=fake_sleep,
            )

        assert response.status_code == 200
        assert delays == [3.0]
        assert requests == 2

    asyncio.run(run())


def test_async_request_params_are_preserved_on_retry() -> None:
    async def run() -> None:
        received_params: list[dict[str, str]] = []

        async def handler(request: httpx.Request) -> httpx.Response:
            received_params.append(dict(request.url.params))

            if len(received_params) == 1:
                return httpx.Response(503)

            return httpx.Response(200)

        async def fake_sleep(_delay: float) -> None:
            pass

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
            base_url="http://fake.local",
        ) as client:
            await aget_with_retries(
                client,
                "/tenders",
                RetryPolicy(attempts=2),
                params={"page": 2, "per_page": 100},
                sleep=fake_sleep,
            )

        assert received_params == [
            {"page": "2", "per_page": "100"},
            {"page": "2", "per_page": "100"},
        ]

    asyncio.run(run())


def test_list_response_without_pagination_is_supported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    records = _make_records(2)

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=records)

    transport = httpx.MockTransport(handler)
    original_init = httpx.AsyncClient.__init__

    def patched_init(self: httpx.AsyncClient, *args: Any, **kwargs: Any) -> None:
        kwargs["transport"] = transport
        original_init(self, *args, **kwargs)

    monkeypatch.setattr(httpx.AsyncClient, "__init__", patched_init)

    items = asyncio.run(AsyncApiSource("http://fake.local", per_page=10).fetch_all())

    assert items == records


def test_full_list_response_without_total_raises_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    records = _make_records(10)

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=records)

    transport = httpx.MockTransport(handler)
    original_init = httpx.AsyncClient.__init__

    def patched_init(self: httpx.AsyncClient, *args: Any, **kwargs: Any) -> None:
        kwargs["transport"] = transport
        original_init(self, *args, **kwargs)

    monkeypatch.setattr(httpx.AsyncClient, "__init__", patched_init)

    with pytest.raises(SourceError, match="impossible to determine"):
        asyncio.run(AsyncApiSource("http://fake.local", per_page=10).fetch_all())


@pytest.mark.parametrize("total", [0, -1])
def test_non_positive_total_returns_empty_result(
    monkeypatch: pytest.MonkeyPatch,
    total: int,
) -> None:
    recorder = Recorder(total=total)
    _install_mock(monkeypatch, recorder)

    items = asyncio.run(AsyncApiSource("http://fake.local").fetch_all())

    assert items == []
    assert recorder.requested_pages == [1]


def test_missing_items_field_returns_empty_list(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"total": 0})

    transport = httpx.MockTransport(handler)
    original_init = httpx.AsyncClient.__init__

    def patched_init(self: httpx.AsyncClient, *args: Any, **kwargs: Any) -> None:
        kwargs["transport"] = transport
        original_init(self, *args, **kwargs)

    monkeypatch.setattr(httpx.AsyncClient, "__init__", patched_init)

    items = asyncio.run(AsyncApiSource("http://fake.local").fetch_all())

    assert items == []


def test_max_pages_limit_is_respected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import procure_stat.adapters.prozorro.async_api as async_api_module

    monkeypatch.setattr(async_api_module, "MAX_PAGES", 2)

    recorder = Recorder(total=500, page_size=100)
    _install_mock(monkeypatch, recorder)

    items = asyncio.run(
        AsyncApiSource(
            "http://fake.local",
            per_page=100,
            concurrency=2,
        ).fetch_all()
    )

    assert len(items) == 200
    assert sorted(recorder.requested_pages) == [1, 2]


def test_read_returns_synchronous_iterator(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    recorder = Recorder(total=5, page_size=100)
    _install_mock(monkeypatch, recorder)

    source = AsyncApiSource("http://fake.local")

    items = list(source.read())

    assert items == _make_records(5)


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"per_page": 0}, "per_page has to be >= 1"),
        ({"concurrency": 0}, "concurrency has to be >= 1"),
        (
            {"requests_per_second": 0},
            "requests_per_second has to be > 0",
        ),
    ],
)
def test_invalid_constructor_arguments(
    kwargs: dict[str, Any],
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        AsyncApiSource("http://fake.local", **kwargs)
