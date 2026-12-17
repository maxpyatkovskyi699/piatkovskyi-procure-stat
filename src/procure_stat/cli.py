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

FACTORIES: dict[str, Callable[[Path], Source]] = {
    ".jsonl": JsonlSource,
    ".csv": CsvSource,
}
logger = logging.getLogger(__name__)


def mask_secret(token: str | None) -> str:
    """Masks a secret, leaving only the last four characters visible."""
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
    """Creates the database schema if it does not exist and streams procurement records into the database."""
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
    settings: Settings,
) -> Source:
    """Selects the API source type based on the --async-api flag."""
    if args.concurrency < 1:
        raise SourceError("--concurrency must be greater than or equal to 1")

    headers = {"Authorization": f"Bearer {token}"} if token else None

    if args.async_api:
        return AsyncApiSource(
            base_url,
            concurrency=args.concurrency,
            headers=headers,
            timeout=settings.prozorro_timeout,
            requests_per_second=settings.prozorro_requests_per_second,
        )

    client = make_client(
        base_url,
        token,
        timeout=settings.prozorro_timeout,
    )
    clients_to_close.append(client)

    return ApiSource(
        base_url,
        name="api",
        client=client,
        timeout=settings.prozorro_timeout,
        requests_per_second=settings.prozorro_requests_per_second,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="procure-stat",
        description="Analytical system for monitoring Ukrainian public procurement",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        type=Path,
        help="Paths to input data files (optional when --api-url is provided)",
    )
    parser.add_argument(
        "--api-url",
        default=None,
        help="Base URL of the HTTP/REST API (overrides the configuration value)",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=None,
        help="Path to the SQLite database file (enables database persistence)",
    )
    parser.add_argument(
        "--stats",
        "-s",
        action="store_true",
        help="Display detailed pipeline processing statistics",
    )
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Override the log level from .env and environment variables",
    )
    parser.add_argument(
        "--async-api",
        action="store_true",
        help="Use asynchronous API data collection",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=10,
        help="Maximum number of concurrent requests for --async-api (default: 10)",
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
        sources = [build_source(path) for path in args.paths]

        base_url = args.api_url
        api_token = settings.api_token

        if base_url:
            logger.info(
                "API source: %s (token: %s)",
                base_url,
                mask_secret(api_token),
            )
            sources.append(_build_api_source(args, base_url, api_token, clients_to_close, settings))

        if not sources:
            raise SourceError("No data source specified: provide an input file or --api-url")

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
        print(f"Database: {args.db}")
        print(f"New records written to database: {stats.written}")

    print(f"Records read: {stats.read}")
    print(f"Invalid records: {stats.invalid}")
    print(f"Duplicates: {stats.duplicates}")
    print(f"Records retained: {stats.kept}")

    if hasattr(stats, "by_source") and stats.by_source:
        for name, count in stats.by_source.items():
            print(f"From {name}: {count}")

    if args.stats:
        if hasattr(stats, "amount_min") and stats.amount_min is not None:
            print(
                f"Procurement amounts (UAH): min={stats.amount_min} "
                f"max={stats.amount_max} avg={stats.amount_avg:.0f}"
            )

        print(f"\nElapsed time: {elapsed_seconds:.2f} s, peak memory: {peak_mb:.1f} MB")


if __name__ == "__main__":
    main()
