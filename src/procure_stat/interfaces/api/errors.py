from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import cast

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import HTMLResponse

from procure_stat.interfaces.api.schemas import ProblemDetails

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
templates = Jinja2Templates(directory=str(WEB_DIR / "templates"))

ERROR_TYPES = {
    400: ("urn:procure-stat:error:bad-request", "Bad request"),
    401: ("urn:procure-stat:error:unauthorized", "Unauthorized"),
    403: ("urn:procure-stat:error:forbidden", "Forbidden"),
    404: ("urn:procure-stat:error:not-found", "Resource not found"),
    405: ("urn:procure-stat:error:method-not-allowed", "Method not allowed"),
    409: ("urn:procure-stat:error:conflict", "Resource conflict"),
    422: ("urn:procure-stat:error:validation-error", "Validation error"),
    429: ("urn:procure-stat:error:too-many-requests", "Too many requests"),
    500: ("urn:procure-stat:error:internal-error", "Internal server error"),
    503: ("urn:procure-stat:error:service-unavailable", "Service unavailable"),
}


def is_api_request(request: Request) -> bool:
    """Checks whether the request belongs to the REST API."""
    path = request.url.path

    return path in {"/health", "/stats"} or path.startswith("/procurements")


def create_problem_response(
    *,
    status_code: int,
    detail: str,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    """Creates a standardized RFC 9457 API error response."""
    error_type, title = ERROR_TYPES.get(
        status_code,
        (
            f"urn:procure-stat:error:http-{status_code}",
            "HTTP error",
        ),
    )

    problem = ProblemDetails(
        type=error_type,
        title=title,
        status=status_code,
        detail=detail,
    )

    return JSONResponse(
        status_code=status_code,
        content=problem.model_dump(exclude_none=True),
        headers=headers,
        media_type="application/problem+json",
    )


async def handle_sqlalchemy_error(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Returns a 503 response when the data storage is unavailable."""
    if is_api_request(request):
        return create_problem_response(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Storage unavailable",
        )

    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"detail": "Storage unavailable"},
    )


async def handle_validation_error(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Returns a standardized response for invalid API input."""
    validation_exc = cast(RequestValidationError, exc)

    if is_api_request(request):
        problem = ProblemDetails(
            type=ERROR_TYPES[422][0],
            title=ERROR_TYPES[422][1],
            status=422,
            detail="Request validation failed",
        )
        content = problem.model_dump(exclude_none=True)
        content["errors"] = jsonable_encoder(
            validation_exc.errors(),
            custom_encoder={ValueError: str},
        )

        return JSONResponse(
            status_code=422,
            content=content,
            media_type="application/problem+json",
        )

    return JSONResponse(
        status_code=422,
        content={"detail": validation_exc.errors()},
    )


async def handle_http_error(
    request: Request,
    exc: Exception,
) -> HTMLResponse | JSONResponse:
    """Renders HTML errors for web pages and JSON errors for the API."""
    http_exc = cast(StarletteHTTPException, exc)

    if is_api_request(request):
        return create_problem_response(
            status_code=http_exc.status_code,
            detail=str(http_exc.detail),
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
        return create_problem_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error",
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
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(StarletteHTTPException, handle_http_error)
    app.add_exception_handler(Exception, handle_unexpected_error)
