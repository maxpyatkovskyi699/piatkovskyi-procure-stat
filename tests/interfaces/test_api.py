from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from procure_stat.app import app
from procure_stat.interfaces.api.deps import get_repository


def _find_error_loc(payload: dict[str, Any], field_name: str) -> list[Any] | None:
    """Returns the loc value for a 422 error associated with the specified field or parameter."""
    for err in payload.get("errors", []):
        loc = err.get("loc", [])
        if field_name in loc:
            return list(loc)
    return None


def test_health_empty(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "procurements": 0}


def test_health_with_items(seeded_client: TestClient) -> None:
    response = seeded_client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "procurements": 5}


def test_list_procurements_empty(client: TestClient) -> None:
    response = client.get("/procurements")
    assert response.status_code == 200
    assert response.json() == {
        "items": [],
        "total": 0,
        "limit": 20,
        "offset": 0,
    }


def test_list_procurements_with_data_and_item_shape(seeded_client: TestClient) -> None:
    response = seeded_client.get("/procurements")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 5
    assert len(data["items"]) == 5

    item = data["items"][0]
    assert set(item.keys()) == {"id", "title", "company", "amount", "category"}
    assert isinstance(item["id"], str)
    assert isinstance(item["title"], str)


def test_filter_by_company(seeded_client: TestClient) -> None:
    response = seeded_client.get("/procurements", params={"company": "TechSupply"})
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2
    assert all(item["company"] == "TechSupply" for item in data["items"])


def test_filter_by_category(seeded_client: TestClient) -> None:
    response = seeded_client.get("/procurements", params={"category": "Furniture"})
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2
    assert all(item["category"] == "Furniture" for item in data["items"])


def test_filter_by_min_amount(seeded_client: TestClient) -> None:
    response = seeded_client.get("/procurements", params={"min_amount": 25000})
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 3
    assert all((item["amount"] or 0) >= 25000 for item in data["items"])


def test_filter_combined(seeded_client: TestClient) -> None:
    response = seeded_client.get(
        "/procurements",
        params={"company": "TechSupply", "category": "IT", "min_amount": 20000},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["items"][0]["id"] == "proc-002"


def test_filter_unknown_company_returns_empty_page(seeded_client: TestClient) -> None:
    response = seeded_client.get("/procurements", params={"company": "UnknownCompany"})
    assert response.status_code == 200
    data = response.json()
    assert data["items"] == []
    assert data["total"] == 0


def test_limit_truncates_page_but_keeps_total(seeded_client: TestClient) -> None:
    response = seeded_client.get("/procurements", params={"limit": 2})
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 2
    assert data["total"] == 5
    assert data["limit"] == 2


def test_offset_shifts_window(seeded_client: TestClient) -> None:
    first_page = seeded_client.get("/procurements", params={"limit": 2, "offset": 0}).json()
    second_page = seeded_client.get("/procurements", params={"limit": 2, "offset": 2}).json()

    first_ids = [item["id"] for item in first_page["items"]]
    second_ids = [item["id"] for item in second_page["items"]]
    assert set(first_ids).isdisjoint(second_ids)
    assert second_page["offset"] == 2
    assert second_page["total"] == 5


@pytest.mark.parametrize(
    ("params", "expected_field"),
    [
        ({"limit": 0}, "limit"),
        ({"limit": -5}, "limit"),
        ({"limit": 500}, "limit"),
        ({"limit": "abc"}, "limit"),
        ({"offset": -1}, "offset"),
        ({"offset": "xyz"}, "offset"),
        ({"min_amount": -10.5}, "min_amount"),
        ({"min_amount": "not-a-number"}, "min_amount"),
    ],
)
def test_invalid_query_params_return_422_with_loc(
    client: TestClient,
    params: dict[str, Any],
    expected_field: str,
) -> None:
    response = client.get("/procurements", params=params)
    assert response.status_code == 422
    loc = _find_error_loc(response.json(), expected_field)
    assert loc is not None


def test_get_procurement_by_id_200(seeded_client: TestClient) -> None:
    response = seeded_client.get("/procurements/proc-001")
    assert response.status_code == 200
    assert response.json()["id"] == "proc-001"


def test_get_procurement_by_id_404(client: TestClient) -> None:
    response = client.get("/procurements/non-existent-id")
    assert response.status_code == 404


def test_create_procurement_201_and_normalizes_title(client: TestClient) -> None:
    payload = {
        "title": "   Server   Rack   Equipment   ",
        "company": "  TechSupply  ",
        "amount": 12500.0,
        "category": "  IT  ",
    }
    response = client.post("/procurements", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "Server Rack Equipment"
    assert data["company"] == "TechSupply"
    assert data["amount"] == 12500.0
    assert data["category"] == "IT"
    assert bool(data["id"])


def test_duplicate_create_does_not_multiply_records(client: TestClient) -> None:
    payload = {
        "title": "UPS Battery",
        "company": "PowerCo",
        "amount": 5000.0,
        "category": "Energy",
    }
    res1 = client.post("/procurements", json=payload)
    res2 = client.post("/procurements", json=payload)

    assert res1.status_code == 201
    assert res2.status_code in (200, 201, 409)

    health = client.get("/health").json()
    if res2.status_code == 409:
        assert health["procurements"] == 1
    else:
        assert res1.json()["id"] == res2.json()["id"]
        assert health["procurements"] == 1


@pytest.mark.parametrize(
    ("bad_payload", "expected_field"),
    [
        ({}, "title"),
        ({"title": ""}, "title"),
        ({"title": "   "}, "title"),
        ({"title": "Valid title", "amount": -10}, "amount"),
        ({"title": "Valid title", "amount": "bad-amount"}, "amount"),
    ],
)
def test_create_procurement_invalid_payload_422(
    client: TestClient,
    bad_payload: dict[str, Any],
    expected_field: str,
) -> None:
    response = client.post("/procurements", json=bad_payload)
    assert response.status_code == 422
    assert _find_error_loc(response.json(), expected_field) is not None


def test_stats_empty(client: TestClient) -> None:
    response = client.get("/stats")
    assert response.status_code == 200
    assert response.json() == {
        "total": 0,
        "average_amount": 0.0,
        "top_companies": [],
    }


def test_stats_with_data_and_top_limit(seeded_client: TestClient) -> None:
    response = seeded_client.get("/stats")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 5
    assert data["average_amount"] == pytest.approx(44000.0)
    assert len(data["top_companies"]) <= 5
    assert data["top_companies"][0][1] >= 2


def test_openapi_schema_available(client: TestClient) -> None:
    response = client.get("/openapi.json")
    assert response.status_code == 200
    schema = response.json()
    assert "/health" in schema["paths"]
    assert "/procurements" in schema["paths"]


def test_docs_available(client: TestClient) -> None:
    response = client.get("/docs")
    assert response.status_code == 200
    assert "text/html" in response.headers.get("content-type", "")


def test_storage_failure_returns_503() -> None:
    class BrokenRepo:
        def count(self) -> int:
            raise SQLAlchemyError("database unavailable")

    app.dependency_overrides[get_repository] = lambda: BrokenRepo()
    try:
        with TestClient(app, raise_server_exceptions=False) as broken_client:
            response = broken_client.get("/health")
            assert response.status_code == 503
    finally:
        app.dependency_overrides.clear()


def test_unexpected_error_returns_500_without_traceback() -> None:
    class BrokenRepo:
        def count(self) -> int:
            raise RuntimeError("Sensitive internal details")

    app.dependency_overrides[get_repository] = lambda: BrokenRepo()
    try:
        with TestClient(app, raise_server_exceptions=False) as broken_client:
            response = broken_client.get("/health")

            assert response.status_code == 500
            assert response.headers["content-type"].startswith("application/problem+json")

            payload = response.json()
            assert payload["type"] == "urn:procure-stat:error:internal-error"
            assert payload["title"] == "Internal server error"
            assert payload["status"] == 500
            assert payload["detail"] == "Internal server error"

            assert "traceback" not in response.text.lower()
            assert "Sensitive internal details" not in response.text
    finally:
        app.dependency_overrides.pop(get_repository, None)


def test_data_survives_between_requests(real_client: TestClient) -> None:
    """Different requests mean different sessions, but the same database."""
    created = real_client.post(
        "/procurements",
        json={
            "title": "Dev Workstation",
            "company": "Acme",
            "amount": 32000.0,
            "category": "IT",
        },
    ).json()

    assert real_client.get(f"/procurements/{created['id']}").status_code == 200
    assert real_client.get("/health").json()["procurements"] == 1


def test_duplicate_create_returns_409_and_keeps_storage_idempotent(
    client: TestClient,
) -> None:
    first_payload = {
        "title": "UPS Battery",
        "company": "PowerCo",
        "amount": 5000.0,
        "category": "Energy",
    }
    duplicate_with_different_amount = {
        "title": "UPS Battery",
        "company": "PowerCo",
        "amount": 9000.0,
        "category": "Hardware",
    }

    res1 = client.post("/procurements", json=first_payload)
    assert res1.status_code == 201

    res2 = client.post("/procurements", json=duplicate_with_different_amount)
    assert res2.status_code == 409

    # The repository state remains unchanged (idempotency in terms of record count)
    health = client.get("/health").json()
    assert health["procurements"] == 1
