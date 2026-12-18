from __future__ import annotations

import re

from fastapi.testclient import TestClient
from starlette.responses import Response
from starlette.types import ASGIApp, Receive, Scope, Send

from procure_stat.request_id import RequestIdMiddleware, request_id_var

_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,128}$")


def test_request_id_is_generated_when_missing(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    request_id = response.headers["x-request-id"]
    assert _REQUEST_ID_PATTERN.fullmatch(request_id)


def test_valid_request_id_is_preserved(client: TestClient) -> None:
    expected_id = "test-request-123"

    response = client.get(
        "/health",
        headers={"X-Request-ID": expected_id},
    )

    assert response.status_code == 200
    assert response.headers["x-request-id"] == expected_id


def test_invalid_request_id_is_replaced(client: TestClient) -> None:
    invalid_id = "invalid request id"

    response = client.get(
        "/health",
        headers={"X-Request-ID": invalid_id},
    )

    assert response.status_code == 200
    request_id = response.headers["x-request-id"]

    assert request_id != invalid_id
    assert _REQUEST_ID_PATTERN.fullmatch(request_id)


def test_response_contains_only_one_request_id() -> None:
    async def downstream_app(
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        response = Response(content="OK")
        response.raw_headers = [
            (b"x-request-id", b"old-id-1"),
            (b"x-request-id", b"old-id-2"),
        ]
        await response(scope, receive, send)

    app: ASGIApp = RequestIdMiddleware(downstream_app)

    test_client = TestClient(app)
    response = test_client.get("/")
    test_client.close()

    request_ids = response.headers.get_list("x-request-id")

    assert len(request_ids) == 1
    assert _REQUEST_ID_PATTERN.fullmatch(request_ids[0])
    assert request_ids[0] not in {"old-id-1", "old-id-2"}


def test_request_id_is_available_during_request_and_reset_afterward() -> None:
    observed_ids: list[str | None] = []

    async def downstream_app(
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        observed_ids.append(request_id_var.get())
        await Response(content="OK")(scope, receive, send)

    app = RequestIdMiddleware(downstream_app)

    client = TestClient(app)
    response = client.get("/")
    client.close()

    assert response.status_code == 200
    assert len(observed_ids) == 1
    assert observed_ids[0] is not None
    assert _REQUEST_ID_PATTERN.fullmatch(observed_ids[0])
    assert request_id_var.get() is None
