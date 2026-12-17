"""Mock API for Assignment 10 (adapted for procurements and tenders).

Start the server in a separate terminal window:
    python scripts/fake_api.py --port 8099

Routes:
    /tenders?page=1&per_page=100  вЂ” standard paginated response (250 records by default)
    /flaky                        вЂ” returns 500, 500, then 200 (repeats cyclically)
    /throttled                    вЂ” returns 429 with the Retry-After: 1 header, then 200 (repeats cyclically)
    /missing                      вЂ” always returns 404
    /slow                         вЂ” responds with a delay (5 seconds by default)
    /broken                       вЂ” returns 200 with a body that is not valid JSON
    /stats                        вЂ” returns the number of requests and connections received by the server
    /reset                        вЂ” reset counters without restarting the server
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, ClassVar
from urllib.parse import parse_qs, urlparse

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8099
DEFAULT_COUNT = 250
DEFAULT_SLOW = 5.0
DEFAULT_PER_PAGE = 100
MAX_PER_PAGE = 1000

SERVICE_PATHS = frozenset({"/stats", "/reset"})


def _titles() -> list[str]:
    subjects = [
        "СЃРµСЂРІРµСЂРЅРµ РѕР±Р»Р°РґРЅР°РЅРЅСЏ",
        "РјРµРґРёС‡РЅС– РІРёС‚СЂР°С‚РЅС– РјР°С‚РµСЂС–Р°Р»Рё",
        "РїРѕСЃР»СѓРіРё Р· РїСЂРёР±РёСЂР°РЅРЅСЏ",
        "РѕС„С–СЃРЅРёР№ РїР°РїС–СЂ С‚Р° РєР°РЅС†С‚РѕРІР°СЂРё",
        "РїСЂРѕРіСЂР°РјРЅРµ Р·Р°Р±РµР·РїРµС‡РµРЅРЅСЏ",
        "Р°РІС‚РѕР·Р°РїС‡Р°СЃС‚РёРЅРё С‚Р° С€РёРЅРё",
        "РµР»РµРєС‚СЂРѕРјРѕРЅС‚Р°Р¶РЅС– СЂРѕР±РѕС‚Рё",
        "Р·Р°СЃРѕР±Рё С–РЅРґРёРІС–РґСѓР°Р»СЊРЅРѕРіРѕ Р·Р°С…РёСЃС‚Сѓ",
        "Р±СѓРґС–РІРµР»СЊРЅС– РјР°С‚РµСЂС–Р°Р»Рё",
        "РїРѕСЃР»СѓРіРё Р·РІКјСЏР·РєСѓ С‚Р° С…РѕСЃС‚РёРЅРіСѓ",
    ]
    procedures = [
        "РІС–РґРєСЂРёС‚С– С‚РѕСЂРіРё",
        "СЃРїСЂРѕС‰РµРЅР° Р·Р°РєСѓРїС–РІР»СЏ",
        "СЂР°РјРєРѕРІР° СѓРіРѕРґР°",
    ]
    return [f"{proc}: {subj}" for subj in subjects for proc in procedures]


PROCURING_ENTITIES = [
    "РљРќРџ В«РњС–СЃСЊРєР° Р»С–РєР°СЂРЅСЏ в„– 4В»",
    "Р”РµРїР°СЂС‚Р°РјРµРЅС‚ С†РёС„СЂРѕРІРѕС— С‚СЂР°РЅСЃС„РѕСЂРјР°С†С–С—",
    "РљРџ В«РњС–СЃСЊРєРІРѕРґРѕРєР°РЅР°Р»В»",
    "РЈРїСЂР°РІР»С–РЅРЅСЏ РѕСЃРІС–С‚Рё С‚Р° РЅР°СѓРєРё",
    "РљРџ В«Р•Р»РµРєС‚СЂРѕР°РІС‚РѕС‚СЂР°РЅСЃВ»",
    "Р РµРіС–РѕРЅР°Р»СЊРЅРёР№ С†РµРЅС‚СЂ Р·Р°РєСѓРїС–РІРµР»СЊ",
    "РљРќРџ В«Р¦РµРЅС‚СЂ РїРµСЂРІРёРЅРЅРѕС— РґРѕРїРѕРјРѕРіРёВ»",
    "РљРѕРјСѓРЅР°Р»СЊРЅРµ РїС–РґРїСЂРёС”РјСЃС‚РІРѕ В«Р‘Р»Р°РіРѕСѓСЃС‚СЂС–Р№В»",
    "Р”РµСЂР¶Р°РІРЅР° СѓСЃС‚Р°РЅРѕРІР° В«Р¦РµРЅС‚СЂ СЂРѕР·РІРёС‚РєСѓВ»",
    "РљРџ В«РўРµРїР»РѕРµРЅРµСЂРіРѕВ»",
    "РњС–СЃСЊРєРёР№ С†РµРЅС‚СЂ СЃРѕС†С–Р°Р»СЊРЅРёС… РїРѕСЃР»СѓРі",
    "РЈРїСЂР°РІР»С–РЅРЅСЏ РєР°РїС–С‚Р°Р»СЊРЅРѕРіРѕ Р±СѓРґС–РІРЅРёС†С‚РІР°",
]

REGION_PLAN: list[tuple[str, int]] = [
    ("Р”РЅС–РїСЂРѕРїРµС‚СЂРѕРІСЃСЊРєР° РѕР±Р».", 57),
    ("Рј. РљРёС—РІ", 53),
    ("Р›СЊРІС–РІСЃСЊРєР° РѕР±Р».", 47),
    ("РҐР°СЂРєС–РІСЃСЊРєР° РѕР±Р».", 38),
    ("РћРґРµСЃСЊРєР° РѕР±Р».", 30),
    ("Р’С–РЅРЅРёС†СЊРєР° РѕР±Р».", 15),
    ("Р†РІР°РЅРѕ-Р¤СЂР°РЅРєС–РІСЃСЊРєР° РѕР±Р».", 10),
]


def _plan_regions(count: int) -> list[str]:
    planned: list[str] = []
    for region, share in REGION_PLAN:
        planned.extend([region] * share)

    if count <= len(planned):
        planned = planned[:count]
    else:
        names = [region for region, _ in REGION_PLAN]
        while len(planned) < count:
            planned.append(names[len(planned) % len(names)])

    step = 7
    spread: list[str] = [""] * len(planned)
    position = 0
    for region in planned:
        while spread[position]:
            position = (position + 1) % len(spread)
        spread[position] = region
        position = (position + step) % len(spread)
    return spread


def _check_unique(items: list[dict[str, Any]]) -> None:
    keys = {(item["title"], item["procuring_entity"]) for item in items}
    if len(keys) != len(items):
        raise RuntimeError(
            f"Dataset contains duplicates: {len(items)} records, "
            f"{len(keys)} unique title-procuring entity pairs"
        )


def build_tenders(count: int = DEFAULT_COUNT) -> list[dict[str, Any]]:
    titles = _titles()
    regions = _plan_regions(count)
    items: list[dict[str, Any]] = []

    for index in range(count):
        title = titles[index % len(titles)]
        entity = PROCURING_ENTITIES[(index * 3 + index // len(titles)) % len(PROCURING_ENTITIES)]
        items.append(
            {
                "id": f"UA-2026-{index + 1:06d}",
                "title": title,
                "procuring_entity": entity,
                "expected_value": None if index % 7 == 6 else 15000.0 + (index * 1375.0) % 450000.0,
                "region": regions[index],
                "url": f"https://prozorro.gov.ua/tender/UA-2026-{index + 1:06d}",
            }
        )

    _check_unique(items)
    return items


class Counters:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.requests = 0
        self.connections = 0
        self.routes: dict[str, int] = {}

    def count_connection(self) -> None:
        with self._lock:
            self.connections += 1

    def count_request(self, path: str) -> int:
        with self._lock:
            self.requests += 1
            number = self.routes.get(path, 0) + 1
            self.routes[path] = number
            return number

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "routes": dict(self.routes),
                "requests": self.requests,
                "connections": self.connections,
            }

    def reset(self) -> None:
        with self._lock:
            self.requests = 0
            self.connections = 0
            self.routes.clear()


class FakeApiHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "FakeProzorroAPI/1.0"
    sys_version = ""
    disable_nagle_algorithm = True

    tenders: ClassVar[list[dict[str, Any]]] = []
    counters: ClassVar[Counters] = Counters()
    slow_seconds: ClassVar[float] = DEFAULT_SLOW
    quiet: ClassVar[bool] = False
    counted: bool = False

    def log_request(self, code: int | str = "-", size: int | str = "-") -> None:
        if self.quiet:
            return

        sys.stderr.write(f"{time.strftime('%H:%M:%S')} {code} {size} bytes {self.requestline}\n")
        sys.stderr.flush()

    def log_error(self, format: str, *args: Any) -> None:
        if not self.quiet:
            sys.stderr.write(f"{time.strftime('%H:%M:%S')} {format % args}\n")
            sys.stderr.flush()

    def setup(self) -> None:
        super().setup()
        self.counted = False

    def handle_one_request(self) -> None:
        try:
            super().handle_one_request()
        except (ConnectionResetError, BrokenPipeError, TimeoutError):
            self.close_connection = True

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"

        if path in SERVICE_PATHS:
            self._service(path)
            return

        if not self.counted:
            self.counted = True
            self.counters.count_connection()

        number = self.counters.count_request(path)
        query = parse_qs(parsed.query)

        if path == "/tenders":
            self._tenders(query)
        elif path == "/flaky":
            self._flaky(number)
        elif path == "/throttled":
            self._throttled(number)
        elif path == "/missing":
            self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})
        elif path == "/slow":
            self._slow()
        elif path == "/broken":
            self._broken()
        elif path == "/":
            self._json(HTTPStatus.OK, {"routes": sorted(self._known())})
        else:
            self._json(HTTPStatus.NOT_FOUND, {"error": f"unknown route: {path}"})

    def _known(self) -> list[str]:
        return [
            "/tenders",
            "/flaky",
            "/throttled",
            "/missing",
            "/slow",
            "/broken",
            "/stats",
            "/reset",
        ]

    def _service(self, path: str) -> None:
        if path == "/stats":
            self._json(HTTPStatus.OK, self.counters.snapshot())
        else:
            self.counters.reset()
            self._json(HTTPStatus.OK, {"reset": True})

    def _tenders(self, query: dict[str, list[str]]) -> None:
        page = _positive(query, "page", default=1)
        per_page = _positive(query, "per_page", default=DEFAULT_PER_PAGE)
        if page is None or per_page is None:
            self._json(
                HTTPStatus.BAD_REQUEST, {"error": "page and per_page must be positive integers"}
            )
            return

        per_page = min(per_page, MAX_PER_PAGE)
        start = (page - 1) * per_page
        items = self.tenders[start : start + per_page]
        self._json(
            HTTPStatus.OK,
            {
                "items": items,
                "page": page,
                "per_page": per_page,
                "total": len(self.tenders),
            },
        )

    def _flaky(self, number: int) -> None:
        if number % 3 in (1, 2):
            self._json(
                HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "temporary failure", "attempt": number}
            )
        else:
            self._json(HTTPStatus.OK, {"items": self.tenders[:3], "attempt": number})

    def _throttled(self, number: int) -> None:
        if number % 2 == 1:
            self._json(
                HTTPStatus.TOO_MANY_REQUESTS,
                {"error": "too many requests", "attempt": number},
                extra={"Retry-After": "1"},
            )
        else:
            self._json(HTTPStatus.OK, {"items": self.tenders[:3], "attempt": number})

    def _slow(self) -> None:
        time.sleep(self.slow_seconds)
        self._json(HTTPStatus.OK, {"items": [], "slept": self.slow_seconds})

    def _broken(self) -> None:
        body = b"{'items': [ this is not JSON at all "
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(
        self,
        status: HTTPStatus,
        payload: dict[str, Any],
        extra: dict[str, str] | None = None,
    ) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        for name, value in (extra or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)


class ParallelReadyThreadingHTTPServer(ThreadingHTTPServer):
    """ThreadingHTTPServer with an increased incoming connection backlog for concurrent requests."""

    request_queue_size = 128
    daemon_threads = True


def _positive(query: dict[str, list[str]], name: str, default: int) -> int | None:
    values = query.get(name)
    if not values:
        return default
    try:
        number = int(values[0])
    except ValueError:
        return None
    return number if number > 0 else None


def make_server(
    host: str, port: int, count: int, slow: float, quiet: bool
) -> ParallelReadyThreadingHTTPServer:
    tenders = build_tenders(count)
    counters = Counters()

    class Handler(FakeApiHandler):
        pass

    Handler.tenders = tenders
    Handler.counters = counters
    Handler.slow_seconds = slow
    Handler.quiet = quiet

    return ParallelReadyThreadingHTTPServer((host, port), Handler)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Mock API for Assignment 10 (procurements)")
    parser.add_argument(
        "--host",
        default=DEFAULT_HOST,
        help=f"server address (default: {DEFAULT_HOST})",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_PORT,
        help=f"server port (default: {DEFAULT_PORT}); 0 lets the system choose",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=DEFAULT_COUNT,
        help=f"number of procurement records (default: {DEFAULT_COUNT})",
    )
    parser.add_argument(
        "--slow",
        type=float,
        default=DEFAULT_SLOW,
        help=f"delay for the /slow route in seconds (default: {DEFAULT_SLOW:g})",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="suppress individual request logs",
    )

    args = parser.parse_args(argv)
    if args.count < 1:
        parser.error("--count must be a positive integer")

    try:
        server = make_server(args.host, args.port, args.count, args.slow, args.quiet)
    except OSError as exc:
        print(
            f"Unable to bind to {args.host}:{args.port} - {exc}",
            file=sys.stderr,
        )
        print(
            "The port may already be in use. Stop the previous server "
            "or specify a different port using --port.",
            file=sys.stderr,
        )
        return 1

    bound = server.socket.getsockname()
    host, port = str(bound[0]), int(bound[1])
    print(f"Mock API listening at http://{host}:{port}")
    print(f"Procurement records: {args.count}")
    sys.stdout.flush()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped")
    finally:
        server.server_close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
