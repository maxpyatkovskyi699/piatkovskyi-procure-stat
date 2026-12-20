from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest


@pytest.fixture(scope="session")
def e2e_database_path(
    tmp_path_factory: pytest.TempPathFactory,
) -> Path:
    """Provides an isolated SQLite database path for E2E tests."""
    return tmp_path_factory.mktemp("e2e") / "e2e_test.db"


@pytest.fixture(scope="session")
def live_server(
    e2e_database_path: Path,
) -> Iterator[str]:
    """Runs the application in a separate process with an isolated SQLite database."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server_socket:
        server_socket.bind(("127.0.0.1", 0))
        port = server_socket.getsockname()[1]

    base_url = f"http://127.0.0.1:{port}"

    env = os.environ.copy()
    env.update(
        {
            "DB_PATH": str(e2e_database_path),
            "DATABASE_URL": "",
            "DATABASE_URL_UNPOOLED": "",
            "ENVIRONMENT": "development",
            "SESSION_SECRET_KEY": "e2e-test-session-secret",
            "SESSION_HTTPS_ONLY": "false",
            "PYTHONPATH": (str(Path("src").resolve()) + os.pathsep + env.get("PYTHONPATH", "")),
        }
    )

    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "procure_stat.app:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--log-level",
            "error",
        ],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        deadline = time.monotonic() + 20

        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(
                    f"E2E server exited unexpectedly with code {process.returncode}."
                )

            try:
                response = httpx.get(f"{base_url}/health", timeout=1.0)
                if response.status_code == 200:
                    break
            except httpx.HTTPError:
                pass

            time.sleep(0.25)
        else:
            raise RuntimeError("E2E server did not become ready within 20 seconds.")

        yield base_url

    finally:
        process.terminate()

        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
