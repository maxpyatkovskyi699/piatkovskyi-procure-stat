import csv
from collections.abc import Iterator
from pathlib import Path
from typing import Any


class CsvSource:
    """Джерело даних із CSV-файлу з потоковим читанням рядків у вигляді словників."""

    name = "csv"

    def __init__(self, path: Path, delimiter: str = ";") -> None:
        """Ініціалізує шлях до CSV-файлу та роздільник колонок."""
        self._path = path
        self._delimiter = delimiter

    def read(self) -> Iterator[dict[str, Any]]:
        """Ліниво читає CSV у UTF-8 та віддає кожен рядок як словник."""
        with self._path.open(encoding="utf-8", newline="") as f:
            yield from csv.DictReader(f, delimiter=self._delimiter)
