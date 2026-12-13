from __future__ import annotations

from fastapi import FastAPI

from procure_stat.interfaces.api.errors import register_exception_handlers
from procure_stat.interfaces.api.routes import router

API_DESCRIPTION = """
REST API for the **ProcureStat** service, designed for viewing, searching, and creating procurement records.
"""


def create_app() -> FastAPI:
    """Application factory, useful for tests and different configurations."""
    app = FastAPI(
        title="ProcureStat API",
        version="0.1.0",
        description=API_DESCRIPTION.strip(),
    )

    register_exception_handlers(app)
    app.include_router(router)

    return app


app = create_app()
