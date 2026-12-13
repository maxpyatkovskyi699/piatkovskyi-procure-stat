from __future__ import annotations

import argparse
import logging
import time
import tracemalloc
from collections.abc import Callable
from pathlib import Path

import httpx

from .adapters.files.csv_file import CsvSource
from .adapters.files.jsonl import JsonlSource
from .adapters.persistence.db import make_engine, make_session_maker, session_scope
from .adapters.persistence.models import Base
from .adapters.persistence.repository import SqlProcurementRepository
from .adapters.prozorro.api import ApiSource
from .adapters.prozorro.async_api import AsyncApiSource
from .config import Settings
from .domain.exceptions import ProcureStatError, SourceError, UnsupportedFormatError
from .domain.ports import Source
from .logging_setup import setup
from .services.pipeline import Pipeline, PipelineStats

FACTORIES: dict[str, Callable[[Path], Source]] = {".jsonl": JsonlSource, ".csv": CsvSource}
logger = logging.getLogger(__name__)


def mask_secret(token: str | None) -> str:
    """Маскує секрет, залишаючи видимими лише останні 4 символи."""
    if not token:
        return "<none>"
    if len(token) <= 12:
        return "*" * len(token)
    return f"***{token[-4:]}"


def make_client(
    base_url: str,
    token: str | None = None,
    timeout: float = 10.0,
    *,
    connect_timeout: float | None = None,
    read_timeout: float | None = None,
) -> httpx.Client:
    resolved_connect = connect_timeout if connect_timeout is not None else min(timeout, 5.0)
    resolved_read = read_timeout if read_timeout is not None else timeout
    httpx_timeout = httpx.Timeout(
        timeout=timeout,
        connect=resolved_connect,
        read=resolved_read,
        write=timeout,
        pool=resolved_connect,
    )
    headers: dict[str, str] = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return httpx.Client(base_url=base_url, headers=headers, timeout=httpx_timeout)


def run_with_storage(sources: list[Source], db_path: Path) -> PipelineStats:
    """Створює схему, якщо її немає, і пише потік закупівель у базу."""
    engine = make_engine(db_path)
    Base.metadata.create_all(engine)

    session_maker = make_session_maker(engine)

    with session_scope(session_maker) as session:
        repository = SqlProcurementRepository(session)
        return Pipeline(sources).run_into(repository)


def build_source(path: Path) -> Source:
    try:
        factory = FACTORIES[path.suffix.lower()]
    except KeyError:
        raise UnsupportedFormatError(path.suffix) from None
    return factory(path)


def _build_api_source(
    args: argparse.Namespace,
    base_url: str,
    token: str | None,
    clients_to_close: list[httpx.Client],
) -> Source:
    """Визначає тип API-джерела на основі прапорця --async-api."""
    if args.concurrency < 1:
        raise SourceError("--concurrency має бути >= 1")

    if args.async_api:
        headers = {"Authorization": f"Bearer {token}"} if token else None
        return AsyncApiSource(
            base_url,
            concurrency=args.concurrency,
            headers=headers,
        )

    client = make_client(base_url, token)
    clients_to_close.append(client)
    return ApiSource(base_url, name="api", client=client)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="procure-stat",
        description="Аналітична система моніторингу публічних закупівель Prozorro",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        type=Path,
        help="Шляхи до файлів з даними (необов'язково, якщо вказано --api-url)",
    )
    parser.add_argument(
        "--api-url",
        default=None,
        help="Базовий URL HTTP/REST API (перекриває значення з конфігурації)",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=None,
        help="Шлях до файлу SQLite бази даних (якщо вказано, дані зберігаються у БД)",
    )
    parser.add_argument(
        "--stats",
        "-s",
        action="store_true",
        help="вивести детальну статистику обробки конвеєра",
    )
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="перекриває значення з .env і змінних середовища",
    )
    parser.add_argument(
        "--async-api",
        action="store_true",
        help="використовувати асинхронний збір даних з API",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=10,
        help="максимальна кількість одночасних запитів для --async-api (за замовчуванням: 10)",
    )
    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    settings = Settings()
    setup(args.log_level or settings.log_level)

    start_time = time.perf_counter()
    tracemalloc.start()

    clients_to_close: list[httpx.Client] = []
    sources: list[Source] = []

    try:
        sources = [build_source(p) for p in args.paths]

        base_url = args.api_url or getattr(settings, "api_base_url", None)
        api_token = getattr(settings, "api_token", None)
        if base_url:
            logger.info("джерело API: %s (токен %s)", base_url, mask_secret(api_token))
            sources.append(_build_api_source(args, base_url, api_token, clients_to_close))

        if not sources:
            raise SourceError("не вказано жодного джерела: файл або --api-url")

        if args.db:
            stats = run_with_storage(sources, args.db)
        else:
            pipeline = Pipeline(sources)
            stats = pipeline.run()
    except ProcureStatError as exc:
        logger.error("%s", exc)
        raise SystemExit(1) from exc
    finally:
        for source in sources:
            close_fn = getattr(source, "close", None)
            if callable(close_fn):
                close_fn()
        for client in clients_to_close:
            client.close()

    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    elapsed_seconds = time.perf_counter() - start_time
    peak_mb = peak_bytes / (1024 * 1024)

    if args.db:
        print(f"Збережено у базу даних: {args.db}")
        print(f"Записано в БД нових рядків: {stats.written}")

    print(f"Прочитано записів: {stats.read}")
    print(f"Відхилено: {stats.invalid}")
    print(f"Дублікатів: {stats.duplicates}")
    print(f"Залишилось: {stats.kept}")

    if hasattr(stats, "by_source") and stats.by_source:
        for name, count in stats.by_source.items():
            print(f"з {name}: {count}")

    if args.stats:
        if hasattr(stats, "amount_min") and stats.amount_min is not None:
            print(
                f"Сума закупівель (грн): min={stats.amount_min} "
                f"max={stats.amount_max} avg={stats.amount_avg:.0f}"
            )
        print(f"\nЧас: {elapsed_seconds:.2f} с, пік пам'яті: {peak_mb:.1f} МБ")


if __name__ == "__main__":
    main()
