from __future__ import annotations

import httpx
import pytest

from procure_stat.adapters.prozorro.http_client import RetryPolicy
from procure_stat.adapters.prozorro.source import ProzorroSource
from procure_stat.domain.exceptions import SourceError
from tests.conftest import json_response, make_client

FAST_POLICY = RetryPolicy(
    attempts=1,
    backoff_base=0,
    backoff_cap=0,
    jitter=0,
)


def tender_details(tender_id: str) -> dict[str, object]:
    return {
        "data": {
            "id": tender_id,
            "title": {"uk": "Ремонт будівлі", "en": "Building renovation"},
            "procuringEntity": {"name": {"uk": "Укрзалізниця", "en": "Ukrzaliznytsia"}},
            "value": {"amount": 496530, "currency": "UAH"},
            "items": [
                {
                    "classification": {
                        "id": "45000000-7",
                        "description": {
                            "uk": "Будівельні роботи",
                            "en": "Construction work",
                        },
                    }
                }
            ],
        }
    }


def test_reads_and_maps_tender() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/2.5/tenders":
            return json_response(
                {
                    "data": [{"id": "UA-2026-000001"}],
                    "next_page": None,
                }
            )

        if request.url.path == "/api/2.5/tenders/UA-2026-000001":
            return json_response(tender_details("UA-2026-000001"))

        return json_response({"error": "Not found"}, status_code=404)

    with make_client(handler) as client:
        source = ProzorroSource(
            "http://127.0.0.1:8099/api/2.5",
            client=client,
            retry_policy=FAST_POLICY,
        )
        records = list(source.read())

    assert records == [
        {
            "id": "UA-2026-000001",
            "title": "Ремонт будівлі",
            "company": "Укрзалізниця",
            "amount": 496530,
            "category": "Будівельні роботи",
        }
    ]


def test_reads_multiple_pages() -> None:
    requested_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested_urls.append(str(request.url))

        if request.url.path == "/api/2.5/tenders":
            if request.url.params.get("offset") == "page-2":
                return json_response(
                    {
                        "data": [{"id": "tender-2"}],
                        "next_page": None,
                    }
                )

            return json_response(
                {
                    "data": [{"id": "tender-1"}],
                    "next_page": {
                        "uri": "/api/2.5/tenders?offset=page-2",
                    },
                }
            )

        if request.url.path.endswith("/tender-1"):
            return json_response(tender_details("tender-1"))

        if request.url.path.endswith("/tender-2"):
            return json_response(tender_details("tender-2"))

        return json_response({}, status_code=404)

    with make_client(handler) as client:
        source = ProzorroSource(
            "http://127.0.0.1:8099/api/2.5",
            client=client,
            retry_policy=FAST_POLICY,
            max_pages=2,
        )
        records = list(source.read())

    assert [record["id"] for record in records] == ["tender-1", "tender-2"]
    assert len(requested_urls) == 4


def test_respects_max_pages() -> None:
    requested_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested_urls.append(str(request.url))

        if request.url.path.endswith("/tenders"):
            return json_response(
                {
                    "data": [{"id": "tender-1"}],
                    "next_page": {
                        "uri": "/api/2.5/tenders?offset=next",
                    },
                }
            )

        return json_response(tender_details("tender-1"))

    with make_client(handler) as client:
        source = ProzorroSource(
            "http://127.0.0.1:8099/api/2.5",
            client=client,
            retry_policy=FAST_POLICY,
            max_pages=1,
        )
        records = list(source.read())

    assert len(records) == 1
    assert len(requested_urls) == 2


def test_skips_tender_without_id() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return (
            json_response(
                {
                    "data": [
                        {"title": "Missing ID"},
                        {"id": "valid-id"},
                    ],
                    "next_page": None,
                }
            )
            if request.url.path.endswith("/tenders")
            else json_response(tender_details("valid-id"))
        )

    with make_client(handler) as client:
        source = ProzorroSource(
            "http://127.0.0.1:8099/api/2.5",
            client=client,
            retry_policy=FAST_POLICY,
        )
        records = list(source.read())

    assert len(records) == 1
    assert records[0]["id"] == "valid-id"


def test_maps_missing_optional_fields() -> None:
    tender = {
        "id": "tender-3",
        "title": "Test procurement",
        "procuringEntity": {"name": "Test company"},
    }

    result = ProzorroSource._map_tender(tender, "fallback-id")

    assert result == {
        "id": "tender-3",
        "title": "Test procurement",
        "company": "Test company",
        "amount": None,
        "category": "General",
    }


def test_uses_fallback_id() -> None:
    tender = {
        "title": "Test procurement",
        "procuringEntity": {"name": "Test company"},
    }

    result = ProzorroSource._map_tender(tender, "fallback-id")

    assert result["id"] == "fallback-id"


def test_rejects_invalid_tenders_payload() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return json_response({"unexpected": []})

    with make_client(handler) as client:
        source = ProzorroSource(
            "http://127.0.0.1:8099/api/2.5",
            client=client,
            retry_policy=FAST_POLICY,
        )

        with pytest.raises(SourceError, match="invalid tenders list"):
            list(source.read())


def test_rejects_invalid_tender_details() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/tenders"):
            return json_response(
                {
                    "data": [{"id": "invalid-tender"}],
                    "next_page": None,
                }
            )

        return json_response({"data": []})

    with make_client(handler) as client:
        source = ProzorroSource(
            "http://127.0.0.1:8099/api/2.5",
            client=client,
            retry_policy=FAST_POLICY,
        )

        with pytest.raises(SourceError, match="invalid details"):
            list(source.read())


def test_rejects_invalid_json() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=b"{invalid json",
            request=request,
        )

    with make_client(handler) as client:
        source = ProzorroSource(
            "http://127.0.0.1:8099/api/2.5",
            client=client,
            retry_policy=FAST_POLICY,
        )

        with pytest.raises(SourceError, match="invalid JSON"):
            list(source.read())


def test_rejects_invalid_max_pages() -> None:
    with pytest.raises(ValueError, match="max_pages"):
        ProzorroSource(
            "http://127.0.0.1:8099/api/2.5",
            max_pages=0,
        )


def test_closes_owned_client() -> None:
    source = ProzorroSource(
        "http://127.0.0.1:8099/api/2.5",
        retry_policy=FAST_POLICY,
    )

    client = source._client
    assert not client.is_closed

    source.close()

    assert client.is_closed


def test_does_not_close_external_client() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return json_response({})

    with make_client(handler) as client:
        source = ProzorroSource(
            "http://127.0.0.1:8099/api/2.5",
            client=client,
            retry_policy=FAST_POLICY,
        )

        source.close()

        assert not client.is_closed


def test_rejects_non_dict_json_response() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return json_response([{"id": "unexpected"}])

    with make_client(handler) as client:
        source = ProzorroSource(
            "http://127.0.0.1:8099/api/2.5",
            client=client,
            retry_policy=FAST_POLICY,
        )

        with pytest.raises(SourceError, match="unexpected response"):
            list(source.read())


def test_rejects_non_dict_tender_entry() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return json_response({"data": ["invalid-entry"]})

    with make_client(handler) as client:
        source = ProzorroSource(
            "http://127.0.0.1:8099/api/2.5",
            client=client,
            retry_policy=FAST_POLICY,
        )

        with pytest.raises(SourceError, match="invalid tender entry"):
            list(source.read())


@pytest.mark.parametrize(
    "next_page",
    [
        [],
        {},
        {"uri": ""},
        {"uri": None},
        {"uri": 123},
    ],
)
def test_stops_pagination_when_next_page_uri_is_invalid(
    next_page: object,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/tenders"):
            return json_response(
                {
                    "data": [{"id": "tender-1"}],
                    "next_page": next_page,
                }
            )

        return json_response(tender_details("tender-1"))

    with make_client(handler) as client:
        source = ProzorroSource(
            "http://127.0.0.1:8099/api/2.5",
            client=client,
            retry_policy=FAST_POLICY,
        )

        records = list(source.read())

    assert len(records) == 1
    assert records[0]["id"] == "tender-1"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("  Direct title  ", "Direct title"),
        ({"uk": "  Українська назва  ", "en": "English title"}, "Українська назва"),
        ({"uk": " ", "en": " English title "}, "English title"),
        ({"uk": "", "other": "Fallback title"}, "Fallback title"),
        ({"uk": 123, "en": None}, ""),
        (None, ""),
        (123, ""),
        ([], ""),
    ],
)
def test_localized_text_handles_supported_and_invalid_values(
    value: object,
    expected: str,
) -> None:
    assert ProzorroSource._localized_text(value) == expected


@pytest.mark.parametrize(
    ("raw_amount", "expected"),
    [
        (1250, 1250),
        (1250.5, 1250.5),
        (0, None),
        (-100, None),
        (True, None),
        ("1250", None),
        (None, None),
    ],
)
def test_map_tender_validates_amount(
    raw_amount: object,
    expected: float | None,
) -> None:
    result = ProzorroSource._map_tender(
        {"value": {"amount": raw_amount}},
        "fallback-id",
    )

    assert result["amount"] == expected


def test_map_tender_uses_classification_id_when_description_is_missing() -> None:
    result = ProzorroSource._map_tender(
        {
            "items": [
                {
                    "classification": {
                        "id": "45000000-7",
                        "description": {},
                    }
                }
            ]
        },
        "fallback-id",
    )

    assert result["category"] == "45000000-7"


def test_map_tender_uses_general_category_for_invalid_classification() -> None:
    result = ProzorroSource._map_tender(
        {
            "items": [
                {
                    "classification": {
                        "id": None,
                        "description": None,
                    }
                }
            ]
        },
        "fallback-id",
    )

    assert result["category"] == "General"


@pytest.mark.parametrize(
    "items",
    [
        None,
        "invalid",
        [],
        ["invalid-item"],
        [{"classification": None}],
    ],
)
def test_map_tender_handles_invalid_items(items: object) -> None:
    result = ProzorroSource._map_tender(
        {"items": items},
        "fallback-id",
    )

    assert result["category"] == "General"


def test_map_tender_handles_invalid_company_and_title() -> None:
    result = ProzorroSource._map_tender(
        {
            "title": {"uk": 123, "en": None},
            "procuringEntity": "invalid",
        },
        "fallback-id",
    )

    assert result["title"] == ""
    assert result["company"] == ""


def test_skips_tenders_with_blank_or_non_string_ids() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/tenders"):
            return json_response(
                {
                    "data": [
                        {"id": "   "},
                        {"id": 123},
                        {"id": "valid-id"},
                    ],
                    "next_page": None,
                }
            )

        return json_response(tender_details("valid-id"))

    with make_client(handler) as client:
        source = ProzorroSource(
            "http://127.0.0.1:8099/api/2.5",
            client=client,
            retry_policy=FAST_POLICY,
        )

        records = list(source.read())

    assert len(records) == 1
    assert records[0]["id"] == "valid-id"


def test_context_manager_closes_owned_client() -> None:
    with ProzorroSource(
        "http://127.0.0.1:8099/api/2.5",
        retry_policy=FAST_POLICY,
    ) as source:
        client = source._client
        assert not client.is_closed

    assert client.is_closed
