from __future__ import annotations

import secrets
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from procure_stat.config import Settings
from procure_stat.interfaces.api.errors import register_exception_handlers
from procure_stat.interfaces.api.routes import router as api_router
from procure_stat.interfaces.web import router as web_router
from procure_stat.request_id import RequestIdMiddleware

API_DESCRIPTION = """
REST API for the **ProcureStat** service, designed for viewing, searching, and creating procurement records.
"""

WEB_STATIC_DIR = Path(__file__).resolve().parent / "interfaces" / "web" / "static"


def create_app(settings: Settings | None = None) -> FastAPI:
    """Application factory, useful for tests and different configurations."""
    app_settings = settings or Settings()

    session_secret = app_settings.session_secret_key
    if not session_secret and app_settings.environment == "development":
        session_secret = secrets.token_urlsafe(32)

    app = FastAPI(
        title="ProcureStat API",
        version="0.1.0",
        description=API_DESCRIPTION.strip(),
    )

    app.add_middleware(
        SessionMiddleware,
        secret_key=session_secret,
        session_cookie="procure_stat_session",
        max_age=app_settings.session_max_age,
        same_site="lax",
        https_only=app_settings.session_https_only,
    )

    app.add_middleware(RequestIdMiddleware)

    register_exception_handlers(app)

    app.mount(
        "/static",
        StaticFiles(directory=WEB_STATIC_DIR),
        name="static",
    )

    app.include_router(api_router)
    app.include_router(web_router)

    return app


app = create_app()
