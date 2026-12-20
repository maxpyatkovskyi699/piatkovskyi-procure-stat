"""Web authentication routes."""

from __future__ import annotations

import secrets
from hmac import compare_digest
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from starlette.responses import RedirectResponse, Response

from procure_stat.adapters.persistence.login_attempt_repository import (
    SqlLoginAttemptRepository,
)
from procure_stat.adapters.persistence.user_repository import SqlUserRepository
from procure_stat.interfaces.api.deps import get_session, get_settings
from procure_stat.services.auth_service import AuthService
from procure_stat.services.login_rate_limiter import LoginRateLimiter

WEB_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(WEB_DIR / "templates"))

auth_router = APIRouter()


def get_csrf_token(request: Request) -> str:
    """Returns the current session CSRF token, creating one if necessary."""
    token = request.session.get("csrf_token")

    if not isinstance(token, str):
        token = secrets.token_urlsafe(32)
        request.session["csrf_token"] = token

    return token


def validate_csrf_token(request: Request, token: str) -> None:
    """Validates a submitted CSRF token."""
    expected = request.session.get("csrf_token")

    if not isinstance(expected, str) or not compare_digest(expected, token):
        raise HTTPException(status_code=403, detail="Invalid CSRF token.")


def start_authenticated_session(request: Request, user_id: str) -> None:
    """Creates a fresh authenticated session."""
    request.session.clear()
    request.session["user_id"] = user_id
    request.session["csrf_token"] = secrets.token_urlsafe(32)


@auth_router.get("/register", name="register")
def register_page(request: Request) -> Response:
    """Renders the registration page."""
    return templates.TemplateResponse(
        request=request,
        name="auth/register.html",
        context={
            "title": "Create account",
            "csrf_token": get_csrf_token(request),
            "error": None,
            "email": "",
        },
    )


@auth_router.post("/register", name="register_submit")
def register(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    email: Annotated[str, Form()],
    password: Annotated[str, Form()],
    confirm_password: Annotated[str, Form()],
    csrf_token: Annotated[str, Form()],
) -> Response:
    """Registers a new user account."""
    validate_csrf_token(request, csrf_token)

    if password != confirm_password:
        return templates.TemplateResponse(
            request=request,
            name="auth/register.html",
            context={
                "title": "Create account",
                "csrf_token": get_csrf_token(request),
                "error": "Passwords do not match.",
                "email": email,
            },
            status_code=400,
        )

    service = AuthService(SqlUserRepository(session))

    try:
        user = service.register(email, password)
        session.commit()
    except ValueError as exc:
        session.rollback()
        return templates.TemplateResponse(
            request=request,
            name="auth/register.html",
            context={
                "title": "Create account",
                "csrf_token": get_csrf_token(request),
                "error": str(exc),
                "email": email,
            },
            status_code=400,
        )

    start_authenticated_session(request, user.id)
    return RedirectResponse(url="/", status_code=303)


@auth_router.get("/login", name="login")
def login_page(request: Request) -> Response:
    """Renders the login page."""
    return templates.TemplateResponse(
        request=request,
        name="auth/login.html",
        context={
            "title": "Sign in",
            "csrf_token": get_csrf_token(request),
            "error": None,
            "email": "",
        },
    )


@auth_router.post("/login", name="login_submit")
def login(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    email: Annotated[str, Form()],
    password: Annotated[str, Form()],
    csrf_token: Annotated[str, Form()],
) -> Response:
    """Authenticates an existing user with failed-attempt protection."""
    validate_csrf_token(request, csrf_token)

    settings = get_settings()
    limiter = LoginRateLimiter(
        repository=SqlLoginAttemptRepository(session),
        max_attempts=settings.max_failed_login_attempts,
        lock_duration_minutes=settings.login_lock_duration_minutes,
    )

    if limiter.is_locked(email):
        return templates.TemplateResponse(
            request=request,
            name="auth/login.html",
            context={
                "title": "Sign in",
                "csrf_token": get_csrf_token(request),
                "error": (
                    "Too many failed login attempts. "
                    f"Please try again in {settings.login_lock_duration_minutes} minutes."
                ),
                "email": email,
            },
            status_code=429,
        )

    service = AuthService(SqlUserRepository(session))
    user = service.authenticate(email, password)

    if user is None:
        locked_until = limiter.record_failure(email)
        session.commit()

        if locked_until is not None:
            return templates.TemplateResponse(
                request=request,
                name="auth/login.html",
                context={
                    "title": "Sign in",
                    "csrf_token": get_csrf_token(request),
                    "error": (
                        "Too many failed login attempts. "
                        f"Please try again in {settings.login_lock_duration_minutes} minutes."
                    ),
                    "email": email,
                },
                status_code=429,
            )

        return templates.TemplateResponse(
            request=request,
            name="auth/login.html",
            context={
                "title": "Sign in",
                "csrf_token": get_csrf_token(request),
                "error": "Invalid email or password.",
                "email": email,
            },
            status_code=401,
        )

    limiter.reset(email)
    session.commit()

    start_authenticated_session(request, user.id)
    return RedirectResponse(url="/", status_code=303)


@auth_router.post("/logout", name="logout")
def logout(
    request: Request,
    csrf_token: Annotated[str, Form()],
) -> Response:
    """Logs out the current user."""
    validate_csrf_token(request, csrf_token)
    request.session.clear()

    return RedirectResponse(url="/", status_code=303)
