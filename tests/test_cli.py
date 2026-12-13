from pathlib import Path

import httpx
import pytest

from procure_stat.cli import build_source, main, make_client, mask_secret
from procure_stat.domain.exceptions import UnsupportedFormatError

from .conftest import json_response
from .conftest import make_client as make_test_client


def test_missing_file_exits_with_code_1(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Checks that the CLI exits with code 1 when the input file is missing."""
    monkeypatch.setattr("sys.argv", ["procure-stat", str(tmp_path / "no.jsonl")])

    with pytest.raises(SystemExit) as exc:
        main()

    assert exc.value.code == 1


def test_flag_beats_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Command-line argument takes precedence over the environment variable."""
    jsonl_file = tmp_path / "data.jsonl"
    jsonl_file.write_text(
        '{"id": "1", "title": "Ремонт", "company": "АТ Укрзалізниця", "amount": 1000, "category": "Будівництво"}\n',
        encoding="utf-8",
    )

    levels: list[str] = []
    monkeypatch.setattr("procure_stat.cli.setup", levels.append)
    monkeypatch.setenv("LOG_LEVEL", "ERROR")
    monkeypatch.setattr("sys.argv", ["procure-stat", str(jsonl_file), "--log-level", "DEBUG"])

    main()

    assert levels == ["DEBUG"]


def test_environment_beats_default(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Environment variable takes precedence over the default value."""
    jsonl_file = tmp_path / "data.jsonl"
    jsonl_file.write_text(
        '{"id": "1", "title": "Ремонт", "company": "АТ Укрзалізниця", "amount": 1000, "category": "Будівництво"}\n',
        encoding="utf-8",
    )

    levels: list[str] = []
    monkeypatch.setattr("procure_stat.cli.setup", levels.append)
    monkeypatch.setenv("LOG_LEVEL", "WARNING")
    monkeypatch.setattr("sys.argv", ["procure-stat", str(jsonl_file)])

    main()

    assert levels == ["WARNING"]


def test_cli_success_output(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    data_file = tmp_path / "data.jsonl"
    data_file.write_text(
        '{"title": "Тестова закупівля", "company": "ТОВ Тест", "amount": 50000}\n',
        encoding="utf-8",
    )

    monkeypatch.setattr("sys.argv", ["procure-stat", str(data_file)])

    try:
        main()
    except SystemExit as e:
        assert e.code == 0

    captured = capsys.readouterr()
    assert "records read" in captured.out.lower() or "successfully" in captured.out.lower()


def test_mask_secret_and_make_client() -> None:
    assert mask_secret(None) == "<none>"
    assert mask_secret("") == "<none>"
    assert mask_secret("short-token") == "***********"
    assert mask_secret("very-long-secret-token-1234") == "***1234"

    with make_client("http://127.0.0.1:8099") as anon:
        assert "Authorization" not in anon.headers

    with make_client("http://127.0.0.1:8099", token="tok_9876543210") as authed:
        assert authed.headers.get("Authorization") == "Bearer tok_9876543210"


def test_build_source_unsupported_extension_raises(tmp_path: Path) -> None:
    with pytest.raises(UnsupportedFormatError):
        build_source(tmp_path / "unsupported.xml")


def test_cli_db_stats_and_no_sources_error(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr("sys.argv", ["procure-stat", "--log-level", "ERROR"])
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 1

    data_file = tmp_path / "data.jsonl"
    data_file.write_text(
        '{"id": "1", "title": "Тест", "company": "ТОВ Тест", "amount": 2500, "category": "IT"}\n',
        encoding="utf-8",
    )
    db_file = tmp_path / "out.sqlite"

    monkeypatch.setattr(
        "sys.argv",
        ["procure-stat", str(data_file), "--db", str(db_file), "--stats", "--log-level", "ERROR"],
    )
    main()

    out = capsys.readouterr().out
    assert "New records written to database:" in out
    assert "Elapsed time:" in out


def test_cli_with_api_url_flag(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return json_response({"items": []}, status_code=200)

    with make_test_client(handler) as transport_client:
        monkeypatch.setattr(
            "procure_stat.cli.make_client",
            lambda base_url, token=None, timeout=10.0: transport_client,
        )
        monkeypatch.setattr(transport_client, "close", lambda: None)
        monkeypatch.setattr(
            "sys.argv",
            ["procure-stat", "--api-url", "http://127.0.0.1:8099", "--log-level", "ERROR"],
        )
        main()

    out = capsys.readouterr().out
    assert "Records read:" in out
