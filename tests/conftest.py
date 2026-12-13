from __future__ import annotations

import json
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
import pytest

ROW: dict[str, Any] = {
    "title": "Капітальний ремонт приміщення",
    "company": "АТ Укрзалізниця",
    "amount": "496530",
    "category": "Будівництво",
}


@dataclass
class RecordedSleep:
    """Записує усі паузи очікування між повторами запитів."""

    waits: list[float] = field(default_factory=list)

    def __call__(self, seconds: float) -> None:
        self.waits.append(seconds)


class FakeSource:
    """Просте джерело даних у пам'яті для тестів пайплайну."""

    def __init__(self, rows: list[dict[str, Any]], name: str = "fake") -> None:
        self.name = name
        self._rows = rows

    def read(self) -> Iterator[dict[str, Any]]:
        yield from self._rows


def json_response(
    payload: Any,
    *,
    status_code: int = 200,
    headers: dict[str, str] | None = None,
) -> httpx.Response:
    """Формує HTTP-відповідь із JSON-тілом без звернення до мережі."""
    merged_headers = {"Content-Type": "application/json"}
    if headers:
        merged_headers.update(headers)
    return httpx.Response(status_code=status_code, json=payload, headers=merged_headers)


def make_client(
    handler: Callable[[httpx.Request], httpx.Response],
    *,
    base_url: str = "http://127.0.0.1:8099",
    headers: dict[str, str] | None = None,
) -> httpx.Client:
    """Створює httpx.Client поверх MockTransport."""
    transport = httpx.MockTransport(handler)
    return httpx.Client(base_url=base_url, transport=transport, headers=headers)


def sequence_handler(
    responses: Sequence[httpx.Response | Callable[[httpx.Request], httpx.Response]],
    seen: list[httpx.Request] | None = None,
) -> Callable[[httpx.Request], httpx.Response]:
    """Повертає відповіді по черзі (або викликає функцію/виняток для конкретного запиту)."""
    iterator = iter(responses)
    last_item = responses[-1] if responses else json_response({})

    def _handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        try:
            item = next(iterator)
        except StopIteration:
            item = last_item
        if callable(item):
            return item(request)
        return item

    return _handler


def tenders_batch(count: int, offset: int = 0) -> list[dict[str, Any]]:
    """Генерує тестовий список закупівель у форматі API."""
    return [
        {
            "id": f"UA-2026-{offset + idx + 1:06d}",
            "title": f"tender {offset + idx}",
            "procuring_entity": f"Entity {offset + idx}",
            "expected_value": 10000.0 + (offset + idx) * 500.0,
        }
        for idx in range(count)
    ]


@pytest.fixture
def row() -> dict[str, Any]:
    """Один коректний сирий запис закупівлі."""
    return {
        "id": "1",
        "title": "Капітальний ремонт приміщення",
        "company": "АТ Укрзалізниця",
        "amount": "496530",
        "category": "Будівництво",
    }


@pytest.fixture
def rows(row: dict[str, Any]) -> list[dict[str, Any]]:
    """Містить: 1 валідний, 1 дублікат, 1 битий (без назви), 1 з некоректною сумою."""
    return [
        dict(row),
        {
            "id": "1",
            "title": "Капітальний ремонт приміщення",
            "company": "АТ Укрзалізниця",
            "amount": "496530",
            "category": "Будівництво",
        },
        {
            "id": "2",
            "title": "",
            "company": "АТ Укрзалізниця",
            "amount": "100000",
            "category": "Будівництво",
        },
        {
            "id": "3",
            "title": "Послуги зв'язку",
            "company": "АТ Укрзалізниця",
            "amount": "некоректна_сума",
            "category": "ІТ",
        },
    ]


@pytest.fixture
def jsonl_file(tmp_path: Path, rows: list[dict[str, Any]]) -> Path:
    """Тимчасовий .jsonl файл із закупівлями — зникає разом із tmp_path."""
    path = tmp_path / "procurements.jsonl"
    body = "\n".join(json.dumps(r, ensure_ascii=False) for r in rows)
    path.write_text(body + "\n", encoding="utf-8")
    return path


from sqlalchemy.orm import Session

from procure_stat.adapters.persistence.db import make_engine, make_session_maker
from procure_stat.adapters.persistence.models import Base


@pytest.fixture
def session(tmp_path: Path) -> Iterator[Session]:
    """Creates an isolated temporary database for each test."""
    db_file = tmp_path / "test.db"
    engine = make_engine(db_file)
    Base.metadata.create_all(engine)
    session_maker = make_session_maker(engine)

    db = session_maker()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()
