import csv
from collections.abc import Iterator
from pathlib import Path
from typing import Any


class CsvSource:
    """CSV file data source with streaming row reading as dictionaries."""

    name = "csv"

    def __init__(self, path: Path, delimiter: str = ";") -> None:
        """Initializes the CSV file path and column delimiter."""
        self._path = path
        self._delimiter = delimiter

    def read(self) -> Iterator[dict[str, Any]]:
        """Lazily reads a CSV file in UTF-8 and yields each row as a dictionary."""
        with self._path.open(encoding="utf-8", newline="") as f:
            yield from csv.DictReader(f, delimiter=self._delimiter)
