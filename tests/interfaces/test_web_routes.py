from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


def test_dashboard_renders_statistics(seeded_client: TestClient) -> None:
    response = seeded_client.get("/")

    assert response.status_code == 200
    assert "Dashboard" in response.text
    assert "5" in response.text
    assert "TechSupply" in response.text


def test_dashboard_renders_with_empty_database(client: TestClient) -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert "Dashboard" in response.text


def test_tenders_page_renders_records(seeded_client: TestClient) -> None:
    response = seeded_client.get("/tenders")

    assert response.status_code == 200
    assert "server rack x1" in response.text
    assert "network switch pro" in response.text


def test_tenders_filters_by_company(seeded_client: TestClient) -> None:
    response = seeded_client.get("/tenders", params={"company": "TechSupply"})

    assert response.status_code == 200
    assert "server rack x1" in response.text
    assert "network switch pro" in response.text
    assert "office chairs set" not in response.text


def test_tenders_filters_by_category(seeded_client: TestClient) -> None:
    response = seeded_client.get("/tenders", params={"category": "Energy"})

    assert response.status_code == 200
    assert "diesel generator" in response.text
    assert "server rack x1" not in response.text


def test_tenders_filters_by_amount_range(seeded_client: TestClient) -> None:
    response = seeded_client.get(
        "/tenders",
        params={"min_amount": "20000", "max_amount": "60000"},
    )

    assert response.status_code == 200
    assert "network switch pro" in response.text
    assert "conference desk" in response.text
    assert "server rack x1" not in response.text


@pytest.mark.parametrize("value", ["abc", "1.2.3", "NaN", "inf", "-inf", "-1"])
def test_tenders_rejects_invalid_min_amount(
    seeded_client: TestClient,
    value: str,
) -> None:
    response = seeded_client.get("/tenders", params={"min_amount": value})

    assert response.status_code == 422


@pytest.mark.parametrize("value", ["abc", "NaN", "inf", "-inf", "-1"])
def test_tenders_rejects_invalid_max_amount(
    seeded_client: TestClient,
    value: str,
) -> None:
    response = seeded_client.get("/tenders", params={"max_amount": value})

    assert response.status_code == 422


def test_tenders_rejects_min_amount_greater_than_max_amount(
    seeded_client: TestClient,
) -> None:
    response = seeded_client.get(
        "/tenders",
        params={"min_amount": "50000", "max_amount": "10000"},
    )

    assert response.status_code == 422
    assert "min_amount cannot be greater than max_amount" in response.text


def test_tenders_accepts_empty_optional_amounts(
    seeded_client: TestClient,
) -> None:
    response = seeded_client.get(
        "/tenders",
        params={"min_amount": "", "max_amount": " "},
    )

    assert response.status_code == 200


def test_tenders_rejects_invalid_pagination(seeded_client: TestClient) -> None:
    for params in (
        {"page": "0"},
        {"page_size": "0"},
        {"page_size": "101"},
    ):
        response = seeded_client.get("/tenders", params=params)
        assert response.status_code == 422


def test_tenders_pagination_links(seeded_client: TestClient) -> None:
    response = seeded_client.get(
        "/tenders",
        params={"page": "1", "page_size": "2"},
    )

    assert response.status_code == 200
    assert "page=2" in response.text


def test_tenders_page_beyond_last_page(seeded_client: TestClient) -> None:
    response = seeded_client.get("/tenders", params={"page": "10"})

    assert response.status_code == 200
    assert "No procurements found" in response.text or "0" in response.text


def test_tender_detail_renders_record(seeded_client: TestClient) -> None:
    response = seeded_client.get("/tenders/proc-001")

    assert response.status_code == 200
    assert "server rack x1" in response.text
    assert "TechSupply" in response.text


def test_tender_detail_returns_404_for_missing_record(
    seeded_client: TestClient,
) -> None:
    response = seeded_client.get("/tenders/missing-record")

    assert response.status_code == 404


def test_analytics_renders_statistics(seeded_client: TestClient) -> None:
    response = seeded_client.get("/analytics")

    assert response.status_code == 200
    assert "Analytics" in response.text
    assert "TechSupply" in response.text


def test_analytics_handles_empty_database(client: TestClient) -> None:
    response = client.get("/analytics")

    assert response.status_code == 200
    assert "Analytics" in response.text


@pytest.mark.parametrize(
    ("min_value", "max_value"),
    [
        ("20000.0", "60000.0"),
        ("20000,0", "60000,0"),
    ],
)
def test_tenders_filters_by_amount_range_with_decimal_separators(
    seeded_client: TestClient,
    min_value: str,
    max_value: str,
) -> None:
    response = seeded_client.get(
        "/tenders",
        params={"min_amount": min_value, "max_amount": max_value},
    )

    assert response.status_code == 200
    assert "network switch pro" in response.text
    assert "conference desk" in response.text
    assert "server rack x1" not in response.text


def test_tenders_ignores_empty_text_filters(
    seeded_client: TestClient,
) -> None:
    response = seeded_client.get(
        "/tenders",
        params={
            "company": "",
            "category": "",
            "min_amount": "20000",
            "max_amount": "60000",
        },
    )

    assert response.status_code == 200
    assert "network switch pro" in response.text
    assert "conference desk" in response.text
    assert "server rack x1" not in response.text
