from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from procure_stat.interfaces.api.errors import register_exception_handlers
from procure_stat.interfaces.api.routes import router as api_router
from procure_stat.interfaces.web import router as web_router

API_DESCRIPTION = """
REST API for the **ProcureStat** service, designed for viewing, searching, and creating procurement records.
"""

WEB_STATIC_DIR = Path(__file__).resolve().parent / "interfaces" / "web" / "static"


def create_app() -> FastAPI:
    """Application factory, useful for tests and different configurations."""
    app = FastAPI(
        title="ProcureStat API",
        version="0.1.0",
        description=API_DESCRIPTION.strip(),
    )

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
