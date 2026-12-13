from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from procure_stat.adapters.files.jsonl import JsonlSource, read_rows, read_rows_jsonl
from procure_stat.domain.exceptions import SourceError


def test_jsonl_source_success(tmp_path: Path) -> None:
    # Перевіряємо успішне читання та ігнорування порожніх рядків
    file_path = tmp_path / "something.jsonl"
    file_path.write_text('{"id": "1"}\n\n{"id": "2"}\n', encoding="utf-8")

    source = JsonlSource(file_path)
    rows = list(source.read())
    assert len(rows) == 2
    assert rows[0]["id"] == "1"
    assert rows[1]["id"] == "2"


def test_malformed_line_is_skipped_and_logged(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Перевіряє, що битий рядок у JSONL пропускається, логується, а валідні дані зчитуються."""
    path = tmp_path / "broken.jsonl"
    path.write_text('{"title": "Ремонт"}\n{not json}\n{"title": "Будівництво"}\n', encoding="utf-8")

    caplog.set_level(logging.DEBUG, logger="procure_stat.adapters.files.jsonl")
    rows = list(JsonlSource(path).read())

    assert len(rows) == 2
    assert "skip malformed line 2" in caplog.text


def test_jsonl_source_skips_blank_and_malformed_lines(tmp_path: Path) -> None:
    path = tmp_path / "tenders.jsonl"
    path.write_text(
        '\n{"id": "1", "title": "Valid"}\n{broken json\n{"id": "2", "title": "Also valid"}\n',
        encoding="utf-8",
    )

    rows = list(JsonlSource(path).read())
    assert rows == [{"id": "1", "title": "Valid"}, {"id": "2", "title": "Also valid"}]


def test_jsonl_source_missing_file_raises_source_error(tmp_path: Path) -> None:
    with pytest.raises(SourceError):
        list(JsonlSource(tmp_path / "missing.jsonl").read())


def test_read_rows_array_filters_non_dicts_and_handles_invalid_input(tmp_path: Path) -> None:
    valid_arr = tmp_path / "items.json"
    valid_arr.write_text(
        json.dumps([{"id": 1}, "skip-me", {"id": 2}], ensure_ascii=False),
        encoding="utf-8",
    )
    assert list(read_rows(valid_arr)) == [{"id": 1}, {"id": 2}]

    not_list = tmp_path / "obj.json"
    not_list.write_text('{"not": "a list"}', encoding="utf-8")
    assert list(read_rows(not_list)) == []

    bad_json = tmp_path / "broken.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    assert list(read_rows(bad_json)) == []


def test_read_rows_jsonl_reads_valid_and_skips_invalid_lines(tmp_path: Path) -> None:
    path = tmp_path / "stream.jsonl"
    path.write_text('\n{"a": 1}\ninvalid-line\n{"b": 2}\n', encoding="utf-8")

    assert list(read_rows_jsonl(path)) == [{"a": 1}, {"b": 2}]
