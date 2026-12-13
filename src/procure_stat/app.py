from __future__ import annotations

from fastapi import FastAPI

from procure_stat.interfaces.api.errors import register_exception_handlers
from procure_stat.interfaces.api.routes import router

API_DESCRIPTION = """
REST API сервісу **ProcureStat** для перегляду, пошуку та створення записів про закупівлі.
"""


def create_app() -> FastAPI:
    """Фабрика застосунку: зручно для тестів і різних конфігурацій."""
    app = FastAPI(
        title="ProcureStat API",
        version="0.1.0",
        description=API_DESCRIPTION.strip(),
    )

    register_exception_handlers(app)
    app.include_router(router)

    return app


app = create_app()
