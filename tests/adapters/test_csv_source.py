from __future__ import annotations

from pathlib import Path

from procure_stat.adapters.files.csv_file import CsvSource


def test_csv_source_reads_rows_with_default_and_custom_delimiter(tmp_path: Path) -> None:
    semicolon_csv = tmp_path / "tenders.csv"
    semicolon_csv.write_text("id;title;amount\n1;Server;15000\n2;Paper;500\n", encoding="utf-8")

    rows = list(CsvSource(semicolon_csv).read())
    assert rows == [
        {"id": "1", "title": "Server", "amount": "15000"},
        {"id": "2", "title": "Paper", "amount": "500"},
    ]

    comma_csv = tmp_path / "comma.csv"
    comma_csv.write_text("id,title\n10,Cloud\n", encoding="utf-8")

    comma_rows = list(CsvSource(comma_csv, delimiter=",").read())
    assert comma_rows == [{"id": "10", "title": "Cloud"}]
