from __future__ import annotations

from pathlib import Path
from typing import cast

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import HTMLResponse

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
templates = Jinja2Templates(directory=str(WEB_DIR / "templates"))


def is_api_request(request: Request) -> bool:
    """Checks whether the request belongs to the REST API."""
    path = request.url.path

    return path in {"/health", "/stats"} or path.startswith("/procurements")


async def handle_sqlalchemy_error(
    _: Request,
    exc: Exception,
) -> JSONResponse:
    """Returns a 503 response when the data storage is unavailable."""
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"detail": "Storage unavailable"},
    )


async def handle_http_error(
    request: Request,
    exc: Exception,
) -> HTMLResponse | JSONResponse:
    """Renders HTML errors for web pages and JSON errors for the API."""
    http_exc = cast(StarletteHTTPException, exc)

    if is_api_request(request):
        return JSONResponse(
            status_code=http_exc.status_code,
            content={"detail": http_exc.detail},
            headers=http_exc.headers,
        )

    if http_exc.status_code == status.HTTP_404_NOT_FOUND:
        return templates.TemplateResponse(
            request=request,
            name="errors/404.html",
            context={"title": "Page not found"},
            status_code=status.HTTP_404_NOT_FOUND,
        )

    return JSONResponse(
        status_code=http_exc.status_code,
        content={"detail": http_exc.detail},
        headers=http_exc.headers,
    )


async def handle_unexpected_error(
    request: Request,
    exc: Exception,
) -> HTMLResponse | JSONResponse:
    """Renders a 500 error page or returns a JSON API error."""
    if is_api_request(request):
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal server error"},
        )

    return templates.TemplateResponse(
        request=request,
        name="errors/500.html",
        context={"title": "Server error"},
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Registers the application exception handlers."""
    app.add_exception_handler(SQLAlchemyError, handle_sqlalchemy_error)
    app.add_exception_handler(StarletteHTTPException, handle_http_error)
    app.add_exception_handler(Exception, handle_unexpected_error)
