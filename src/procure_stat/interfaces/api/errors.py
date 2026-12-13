from __future__ import annotations

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError


async def handle_sqlalchemy_error(
    _: Request,
    exc: Exception,
) -> JSONResponse:
    """Returns a 503 response when the data storage is unavailable."""
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"detail": "Storage unavailable"},
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Registers the application exception handlers."""
    app.add_exception_handler(SQLAlchemyError, handle_sqlalchemy_error)
