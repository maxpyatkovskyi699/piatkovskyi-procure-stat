import json
import logging
from pathlib import Path

import pytest
from starlette.responses import Response
from starlette.testclient import TestClient
from starlette.types import Receive, Scope, Send

from procure_stat.adapters.files.jsonl import JsonlSource
from procure_stat.config import mask
from procure_stat.domain.exceptions import SourceError
from procure_stat.logging_setup import JsonFormatter, sanitize_sensitive_data
from procure_stat.request_id import RequestIdMiddleware, request_id_var
from procure_stat.services.pipeline import Pipeline
from tests.conftest import ROW, FakeSource


def test_invalid_rows_are_logged_as_warning(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    Pipeline([FakeSource([ROW, {"title": "", "company": "B"}])]).run()
    assert "skipped 1 invalid rows" in caplog.text


def test_missing_file_raises_source_error() -> None:
    with pytest.raises(SourceError, match="cannot open"):
        list(JsonlSource(Path("data/no-such.jsonl")).read())


def test_source_error_keeps_original_cause() -> None:
    try:
        list(JsonlSource(Path("data/no-such.jsonl")).read())
    except SourceError as exc:
        assert isinstance(exc.__cause__, FileNotFoundError)
    else:
        raise AssertionError("SourceError not raised")


def test_secret_is_masked() -> None:
    assert mask("super-secret-token-4417") == "*******************4417"
    assert mask("abc") == "****"


@pytest.mark.parametrize(
    ("message", "secret"),
    [
        ("Authorization: Bearer abc123", "abc123"),
        ("authorization=abc123", "abc123"),
        ("Bearer abc123", "abc123"),
        ("Cookie: session=abc123", "session=abc123"),
        ("Set-Cookie: session=abc123", "session=abc123"),
        ("api_token=abc123", "abc123"),
        ("access_token=abc123", "abc123"),
        ("refresh_token=abc123", "abc123"),
        ("password=abc123", "abc123"),
        ("secret=abc123", "abc123"),
        ("session_secret_key=abc123", "abc123"),
    ],
)
def test_sensitive_data_is_sanitized(message: str, secret: str) -> None:
    sanitized = sanitize_sensitive_data(message)

    assert secret not in sanitized
    assert "[REDACTED]" in sanitized


def test_json_formatter_outputs_structured_record() -> None:
    record = logging.LogRecord(
        name="procure_stat.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Test log message",
        args=(),
        exc_info=None,
    )

    formatted = JsonFormatter().format(record)
    data = json.loads(formatted)

    assert data["level"] == "INFO"
    assert data["logger"] == "procure_stat.test"
    assert data["message"] == "Test log message"
    assert "timestamp" in data
    assert "request_id" not in data


def test_json_formatter_sanitizes_message() -> None:
    record = logging.LogRecord(
        name="procure_stat.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Authorization: Bearer abc123",
        args=(),
        exc_info=None,
    )

    data = json.loads(JsonFormatter().format(record))

    assert "abc123" not in data["message"]
    assert "[REDACTED]" in data["message"]


def test_json_formatter_sanitizes_exception() -> None:
    try:
        raise RuntimeError("Request failed: api_token=abc123")
    except RuntimeError:
        import sys

        exc_info = sys.exc_info()

    record = logging.LogRecord(
        name="procure_stat.test",
        level=logging.ERROR,
        pathname=__file__,
        lineno=1,
        msg="Request failed",
        args=(),
        exc_info=exc_info,
    )

    data = json.loads(JsonFormatter().format(record))

    assert "abc123" not in data["exception"]
    assert "[REDACTED]" in data["exception"]


def test_json_formatter_includes_request_id() -> None:
    token = request_id_var.set("test-request-123")
    try:
        record = logging.LogRecord(
            name="procure_stat.test",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="Request processed",
            args=(),
            exc_info=None,
        )

        data = json.loads(JsonFormatter().format(record))

        assert data["request_id"] == "test-request-123"
    finally:
        request_id_var.reset(token)


def test_http_response_request_id_matches_json_log(
    caplog: pytest.LogCaptureFixture,
) -> None:
    from io import StringIO

    logger = logging.getLogger("procure_stat.integration")

    async def downstream_app(
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        logger.info("Request started")
        logger.info("Request processed")
        await Response(content="OK")(scope, receive, send)

    app = RequestIdMiddleware(downstream_app)

    caplog.set_level(logging.INFO, logger="procure_stat.integration")

    log_output = StringIO()
    handler = logging.StreamHandler(log_output)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)

    try:
        client = TestClient(app)
        response = client.get("/")
        client.close()

        request_id = response.headers["x-request-id"]
        log_entries = [json.loads(line) for line in log_output.getvalue().splitlines()]

        assert response.status_code == 200
        assert len(log_entries) == 2

        assert [entry["message"] for entry in log_entries] == [
            "Request started",
            "Request processed",
        ]

        assert all(entry["request_id"] == request_id for entry in log_entries)
    finally:
        logger.removeHandler(handler)
        handler.close()


def test_sequential_requests_have_separate_request_ids() -> None:
    from io import StringIO

    logger = logging.getLogger("procure_stat.integration")
    previous_level = logger.level
    logger.setLevel(logging.INFO)

    async def downstream_app(
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        logger.info("Request processed")
        await Response(content="OK")(scope, receive, send)

    app = RequestIdMiddleware(downstream_app)

    log_output = StringIO()
    handler = logging.StreamHandler(log_output)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)

    try:
        client = TestClient(app)

        first_response = client.get("/")
        second_response = client.get("/")

        client.close()

        first_request_id = first_response.headers["x-request-id"]
        second_request_id = second_response.headers["x-request-id"]

        log_entries = [json.loads(line) for line in log_output.getvalue().splitlines()]

        assert first_response.status_code == 200
        assert second_response.status_code == 200
        assert first_request_id != second_request_id
        assert len(log_entries) == 2

        assert log_entries[0]["request_id"] == first_request_id
        assert log_entries[1]["request_id"] == second_request_id

    finally:
        logger.removeHandler(handler)
        handler.close()
        logger.setLevel(previous_level)
