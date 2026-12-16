"""Watchlist routes."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from starlette.responses import RedirectResponse, Response

from procure_stat.adapters.persistence.watchlist_repository import (
    SqlWatchlistRepository,
)
from procure_stat.domain.read_models import UserRecord
from procure_stat.interfaces.api.deps import RepositoryDep, get_session
from procure_stat.interfaces.web.auth_routes import (
    get_csrf_token,
    validate_csrf_token,
)
from procure_stat.interfaces.web.deps import get_current_user

WEB_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(WEB_DIR / "templates"))

watchlist_router = APIRouter(tags=["web-watchlist"])


def get_return_url(return_to: str) -> str:
    """Accepts only safe relative return URLs."""
    if not return_to.startswith("/") or return_to.startswith("//") or "\\" in return_to:
        return "/watchlist"

    return return_to


@watchlist_router.get("/watchlist", name="watchlist")
def watchlist_page(
    request: Request,
    user: Annotated[UserRecord, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> Response:
    """Displays the current user's saved procurements."""
    repository = SqlWatchlistRepository(session)

    return templates.TemplateResponse(
        request=request,
        name="watchlist.html",
        context={
            "title": "My Watchlist",
            "current_user": user,
            "items": repository.list_for_user(user.id),
            "csrf_token": get_csrf_token(request),
        },
    )


@watchlist_router.post(
    "/watchlist/{procurement_id}/add",
    name="watchlist_add",
)
def add_to_watchlist(
    procurement_id: str,
    request: Request,
    user: Annotated[UserRecord, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
    procurement_repo: RepositoryDep,
    csrf_token: Annotated[str, Form()],
    return_to: Annotated[str, Form()] = "/watchlist",
) -> Response:
    """Adds a procurement to the current user's watchlist."""
    validate_csrf_token(request, csrf_token)

    if procurement_repo.get(procurement_id) is None:
        raise HTTPException(status_code=404, detail="Procurement not found")

    repository = SqlWatchlistRepository(session)
    repository.add(user.id, procurement_id)
    session.commit()

    return RedirectResponse(
        url=get_return_url(return_to),
        status_code=303,
    )


@watchlist_router.post(
    "/watchlist/{procurement_id}/remove",
    name="watchlist_remove",
)
def remove_from_watchlist(
    procurement_id: str,
    request: Request,
    user: Annotated[UserRecord, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
    csrf_token: Annotated[str, Form()],
    return_to: Annotated[str, Form()] = "/watchlist",
) -> Response:
    """Removes a procurement from the current user's watchlist."""
    validate_csrf_token(request, csrf_token)

    repository = SqlWatchlistRepository(session)
    repository.remove(user.id, procurement_id)
    session.commit()

    return RedirectResponse(
        url=get_return_url(return_to),
        status_code=303,
    )
