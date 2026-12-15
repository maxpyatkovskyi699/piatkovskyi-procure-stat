from fastapi import FastAPI
from fastapi.testclient import TestClient

from procure_stat.app import create_app


def create_test_app() -> FastAPI:
    app = create_app()

    @app.get("/test-error")
    def trigger_error() -> None:
        raise RuntimeError("Test server error")

    return app


def test_unknown_page_returns_html_404() -> None:
    client = TestClient(create_test_app())

    response = client.get("/unknown-page")

    assert response.status_code == 404
    assert "404" in response.text
    assert "text/html" in response.headers["content-type"]


def test_unexpected_error_returns_html_500() -> None:
    client = TestClient(
        create_test_app(),
        raise_server_exceptions=False,
    )

    response = client.get("/test-error")

    assert response.status_code == 500
    assert "500" in response.text
    assert "text/html" in response.headers["content-type"]
