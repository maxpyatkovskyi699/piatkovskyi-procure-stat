from __future__ import annotations

from datetime import UTC, datetime, timedelta
from email.utils import format_datetime

import httpx
import pytest

from procure_stat.adapters.prozorro.api import ApiSource
from procure_stat.adapters.prozorro.http_client import RetryPolicy, get_with_retries, retry_after
from procure_stat.domain.exceptions import SourceError
from tests.conftest import (
    RecordedSleep,
    json_response,
    make_client,
    sequence_handler,
    tenders_batch,
)

FAST_POLICY = RetryPolicy(attempts=3, backoff_base=0.01, backoff_cap=0.05, jitter=0.0)


def test_single_request_on_success() -> None:
    calls: list[httpx.Request] = []
    handler = sequence_handler(
        [json_response({"items": tenders_batch(1), "total": 1}, status_code=200)],
        seen=calls,
    )

    with make_client(handler) as client:
        response = get_with_retries(client, "/tenders", FAST_POLICY, sleep=RecordedSleep())

    assert response.status_code == 200
    assert len(calls) == 1


@pytest.mark.parametrize("status_code", [429, 500, 502, 503, 504])
def test_retryable_statuses_are_retried(status_code: int) -> None:
    calls: list[httpx.Request] = []
    sleep = RecordedSleep()
    handler = sequence_handler(
        [
            json_response({"error": "temporary"}, status_code=status_code),
            json_response({"error": "temporary"}, status_code=status_code),
            json_response({"items": tenders_batch(1), "total": 1}, status_code=200),
        ],
        seen=calls,
    )

    policy = RetryPolicy(attempts=3, backoff_base=0.1, backoff_cap=1.0, jitter=0.0)
    with make_client(handler) as client:
        response = get_with_retries(client, "/tenders", policy, sleep=sleep)

    assert response.status_code == 200
    assert len(calls) == 3
    assert len(sleep.waits) == 2


@pytest.mark.parametrize("status_code", [400, 401, 403, 404, 422])
def test_client_errors_are_not_retried(status_code: int) -> None:
    calls: list[httpx.Request] = []
    sleep = RecordedSleep()
    handler = sequence_handler(
        [json_response({"error": "client error"}, status_code=status_code)],
        seen=calls,
    )

    policy = RetryPolicy(attempts=4, backoff_base=0.1, backoff_cap=1.0, jitter=0.0)
    with make_client(handler) as client, pytest.raises(SourceError):
        get_with_retries(client, "/tenders", policy, sleep=sleep)

    assert len(calls) == 1
    assert sleep.waits == []


def test_network_errors_retry_and_preserve_cause() -> None:
    calls: list[httpx.Request] = []
    sleep = RecordedSleep()
    root_cause = OSError("simulated socket drop")

    def fail_connect(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection reset", request=request) from root_cause

    handler = sequence_handler([fail_connect], seen=calls)
    policy = RetryPolicy(attempts=3, backoff_base=0.05, backoff_cap=1.0, jitter=0.0)

    with make_client(handler) as client, pytest.raises(SourceError) as exc_info:
        get_with_retries(client, "/tenders", policy, sleep=sleep)

    assert len(calls) == 3
    assert len(sleep.waits) == 2
    assert isinstance(exc_info.value.__cause__, httpx.TransportError)
    assert exc_info.value.__cause__.__cause__ is root_cause


def test_backoff_grows_exponentially_and_caps_at_max() -> None:
    sleep = RecordedSleep()
    handler = sequence_handler(
        [
            json_response({"error": "err1"}, status_code=500),
            json_response({"error": "err2"}, status_code=500),
            json_response({"error": "err3"}, status_code=500),
            json_response({"items": [], "total": 0}, status_code=200),
        ]
    )

    policy = RetryPolicy(attempts=5, backoff_base=0.5, backoff_cap=1.2, jitter=0.0)
    with make_client(handler) as client:
        get_with_retries(client, "/tenders", policy, sleep=sleep)

    assert sleep.waits == [0.5, 1.0, 1.2]


def test_retry_after_seconds_and_http_date_override_backoff() -> None:
    sleep = RecordedSleep()
    future_dt = datetime.now(UTC) + timedelta(seconds=5)
    http_date = format_datetime(future_dt, usegmt=True)

    handler = sequence_handler(
        [
            json_response({}, status_code=429, headers={"Retry-After": "2.5"}),
            json_response({}, status_code=503, headers={"Retry-After": http_date}),
            json_response({"items": [], "total": 0}, status_code=200),
        ]
    )

    policy = RetryPolicy(attempts=4, backoff_base=0.1, backoff_cap=10.0, jitter=0.0)
    with make_client(handler) as client:
        get_with_retries(client, "/tenders", policy, sleep=sleep)

    assert len(sleep.waits) == 2
    assert sleep.waits[0] == pytest.approx(2.5)
    assert 0.0 < sleep.waits[1] <= 6.0


def test_retry_after_helper_supports_seconds_and_date() -> None:
    now = datetime(2026, 12, 3, 17, 0, 0, tzinfo=UTC)
    target = now + timedelta(seconds=8)

    resp_sec = httpx.Response(429, headers={"Retry-After": "3.2"})
    resp_date = httpx.Response(503, headers={"Retry-After": format_datetime(target, usegmt=True)})

    assert retry_after(resp_sec, now=now) == pytest.approx(3.2)
    assert retry_after(resp_date, now=now) == pytest.approx(8.0)


def test_reading_is_paginated_and_lazy() -> None:
    seen_urls: list[str] = []
    pages = [
        {"items": tenders_batch(2, offset=0)},
        {"items": tenders_batch(2, offset=2)},
        {"items": []},
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        page_num = int(request.url.params.get("page", "1"))
        payload = pages[page_num - 1] if page_num <= len(pages) else {"items": []}
        return json_response(payload)

    with make_client(handler) as client:
        source = ApiSource(
            base_url="http://127.0.0.1:8099",
            client=client,
            retry_policy=FAST_POLICY,
            per_page=2,
        )
        first_page = next(source.iter_pages())

    assert first_page[0]["title"] == "tender 0"
    assert len(seen_urls) == 1


def test_authorization_header_sent_only_when_token_provided() -> None:
    seen_headers: list[httpx.Headers] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_headers.append(request.headers)
        return json_response({"items": [], "total": 0})

    with make_client(
        handler, headers={"Authorization": "Bearer test-secret-token"}
    ) as authed_client:
        get_with_retries(authed_client, "/tenders", FAST_POLICY, sleep=RecordedSleep())

    with make_client(handler) as anon_client:
        get_with_retries(anon_client, "/tenders", FAST_POLICY, sleep=RecordedSleep())

    assert seen_headers[0].get("Authorization") == "Bearer test-secret-token"
    assert "Authorization" not in seen_headers[1]


def test_api_source_read_and_read_all_across_pages() -> None:
    pages = [
        {"items": tenders_batch(2, offset=0)},
        {"items": tenders_batch(2, offset=2)},
        {"items": tenders_batch(1, offset=4)},
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        page_num = int(request.url.params.get("page", "1"))
        payload = pages[page_num - 1] if page_num <= len(pages) else {"items": []}
        return json_response(payload)

    with make_client(handler) as client:
        source = ApiSource(
            "http://127.0.0.1:8099",
            client=client,
            retry_policy=FAST_POLICY,
            per_page=2,
        )
        all_items = list(source.read())
        collected = source.read_all(per_page=2)

    assert len(all_items) == 5
    assert [row["title"] for row in all_items] == [f"tender {i}" for i in range(5)]
    assert collected == all_items


def test_api_source_read_with_explicit_params() -> None:
    seen_params: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_params.append(
            (
                str(request.url.params.get("page", "")),
                str(request.url.params.get("per_page", "")),
            )
        )
        return json_response({"items": tenders_batch(2, offset=0)})

    with make_client(handler) as client:
        source = ApiSource(
            "http://127.0.0.1:8099",
            client=client,
            retry_policy=FAST_POLICY,
            per_page=2,
        )
        explicit_rows = list(source.read(params={"page": 7, "per_page": 2}))

    assert len(explicit_rows) == 2
    assert seen_params == [("7", "2")]


def test_api_source_iter_pages_raises_when_max_pages_exceeded() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return json_response({"items": tenders_batch(2, offset=0)})

    with make_client(handler) as client:
        source = ApiSource(
            "http://127.0.0.1:8099",
            client=client,
            retry_policy=FAST_POLICY,
            per_page=2,
        )
        with pytest.raises(SourceError):
            list(source.iter_pages(max_pages=2))


def test_api_source_rejects_invalid_json_and_bad_payload_shape() -> None:
    def broken_json_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"{not valid json", request=request)

    def bad_shape_handler(request: httpx.Request) -> httpx.Response:
        return json_response({"unexpected": 123}, status_code=200)

    def non_dict_item_handler(request: httpx.Request) -> httpx.Response:
        return json_response({"items": ["not-a-dict"]}, status_code=200)

    with make_client(broken_json_handler) as client:
        src = ApiSource("http://127.0.0.1:8099", client=client, retry_policy=FAST_POLICY)
        with pytest.raises(SourceError):
            list(src.read())

    with make_client(bad_shape_handler) as client:
        src = ApiSource("http://127.0.0.1:8099", client=client, retry_policy=FAST_POLICY)
        with pytest.raises(SourceError):
            list(src.read())

    with make_client(non_dict_item_handler) as client:
        src = ApiSource("http://127.0.0.1:8099", client=client, retry_policy=FAST_POLICY)
        with pytest.raises(SourceError):
            list(src.read())


def test_api_source_validates_bounds_and_closes_owned_client() -> None:
    with pytest.raises(ValueError):
        ApiSource("http://127.0.0.1:8099", per_page=0)

    owned = ApiSource("http://127.0.0.1:8099", retry_policy=FAST_POLICY)
    client = owned._get_client()
    assert not client.is_closed
    owned.close()
    assert client.is_closed

    with pytest.raises(ValueError):
        list(owned.iter_pages(start_page=0))
    with pytest.raises(ValueError):
        list(owned.iter_pages(per_page=0))
    with pytest.raises(ValueError):
        list(owned.iter_pages(max_pages=0))


def test_rate_limiter_is_called_before_every_retry() -> None:
    calls: list[httpx.Request] = []
    rate_limit_calls: list[int] = []

    handler = sequence_handler(
        [
            json_response({"error": "temporary"}, status_code=503),
            json_response({"error": "temporary"}, status_code=503),
            json_response({"items": [], "total": 0}, status_code=200),
        ],
        seen=calls,
    )

    def rate_limit() -> None:
        rate_limit_calls.append(1)

    with make_client(handler) as client:
        response = get_with_retries(
            client,
            "/tenders",
            FAST_POLICY,
            sleep=RecordedSleep(),
            rate_limit=rate_limit,
        )

    assert response.status_code == 200
    assert len(calls) == 3
    assert len(rate_limit_calls) == 3
