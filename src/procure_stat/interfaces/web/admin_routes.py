"""Administrator dashboard, user management, and data synchronization routes."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.responses import RedirectResponse, Response

from procure_stat.adapters.persistence.models import UserRow
from procure_stat.adapters.persistence.repository import SqlProcurementRepository
from procure_stat.adapters.persistence.user_repository import SqlUserRepository
from procure_stat.adapters.prozorro.source import ProzorroSource
from procure_stat.config import settings
from procure_stat.domain.exceptions import SourceError
from procure_stat.domain.read_models import UserRecord
from procure_stat.interfaces.api.deps import get_session
from procure_stat.interfaces.web.auth_routes import (
    get_csrf_token,
    validate_csrf_token,
)
from procure_stat.interfaces.web.deps import require_admin
from procure_stat.services.pipeline import Pipeline, PipelineStats

logger = logging.getLogger(__name__)

WEB_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(WEB_DIR / "templates"))

admin_router = APIRouter(
    prefix="/admin",
    tags=["web-admin"],
)


def get_prozorro_source() -> Iterator[ProzorroSource]:
    """Provides a bounded Prozorro API source for an administration request."""
    with ProzorroSource(
        base_url=str(settings.prozorro_api_base_url),
        token=settings.api_token or None,
        timeout=float(settings.prozorro_timeout),
        max_pages=settings.prozorro_sync_max_pages,
    ) as source:
        yield source


def render_sync_page(
    request: Request,
    admin: UserRecord,
    *,
    stats: PipelineStats | None = None,
    error: str | None = None,
    status_code: int = 200,
) -> Response:
    """Renders the synchronization page with an optional result or error."""
    return templates.TemplateResponse(
        request=request,
        name="admin/sync.html",
        context={
            "title": "Data Synchronization",
            "current_user": admin,
            "csrf_token": get_csrf_token(request),
            "stats": stats,
            "error": error,
        },
        status_code=status_code,
    )


@admin_router.get("", name="admin_dashboard")
def admin_dashboard(
    request: Request,
    admin: Annotated[UserRecord, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
) -> Response:
    """Displays administrative statistics."""
    procurement_repository = SqlProcurementRepository(session)
    user_repository = SqlUserRepository(session)

    active_users = (
        session.scalar(select(func.count()).select_from(UserRow).where(UserRow.is_active.is_(True)))
        or 0
    )

    inactive_users = (
        session.scalar(
            select(func.count()).select_from(UserRow).where(UserRow.is_active.is_(False))
        )
        or 0
    )

    return templates.TemplateResponse(
        request=request,
        name="admin/dashboard.html",
        context={
            "title": "Administration",
            "current_user": admin,
            "total_users": user_repository.count(),
            "active_users": active_users,
            "inactive_users": inactive_users,
            "total_procurements": procurement_repository.count(),
            "total_amount": procurement_repository.total_amount(),
            "categories_count": procurement_repository.count_categories(),
            "csrf_token": get_csrf_token(request),
        },
    )


@admin_router.get("/sync", name="admin_sync")
def admin_sync_page(
    request: Request,
    admin: Annotated[UserRecord, Depends(require_admin)],
) -> Response:
    """Displays the Prozorro synchronization page."""
    return render_sync_page(request, admin)


@admin_router.post("/sync", name="admin_run_sync")
def admin_run_sync(
    request: Request,
    admin: Annotated[UserRecord, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
    source: Annotated[ProzorroSource, Depends(get_prozorro_source)],
    csrf_token: Annotated[str, Form()],
) -> Response:
    """Imports a bounded batch of procurement records from Prozorro."""
    validate_csrf_token(request, csrf_token)

    try:
        repository = SqlProcurementRepository(session)
        stats = Pipeline([source]).run_into(repository)
        session.commit()
    except SourceError:
        session.rollback()
        logger.exception("Prozorro synchronization failed.")
        return render_sync_page(
            request,
            admin,
            error="The Prozorro API returned an error. No changes were saved.",
            status_code=502,
        )
    except SQLAlchemyError:
        session.rollback()
        logger.exception("Database error during Prozorro synchronization.")
        return render_sync_page(
            request,
            admin,
            error="A database error occurred. No changes were saved.",
            status_code=500,
        )

    return render_sync_page(request, admin, stats=stats)


@admin_router.get("/users", name="admin_users")
def admin_users(
    request: Request,
    admin: Annotated[UserRecord, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
) -> Response:
    """Displays registered users."""
    repository = SqlUserRepository(session)
    users = repository.list_users(limit=100)

    return templates.TemplateResponse(
        request=request,
        name="admin/users.html",
        context={
            "title": "User Management",
            "current_user": admin,
            "users": users,
            "csrf_token": get_csrf_token(request),
        },
    )


@admin_router.post("/users/{user_id}/role", name="admin_update_user_role")
def admin_update_user_role(
    user_id: str,
    request: Request,
    admin: Annotated[UserRecord, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
    role: Annotated[str, Form()],
    csrf_token: Annotated[str, Form()],
) -> RedirectResponse:
    """Changes a user's role."""
    validate_csrf_token(request, csrf_token)

    repository = SqlUserRepository(session)
    target = repository.get_by_id(user_id)

    if target is None:
        raise HTTPException(status_code=404, detail="User not found.")

    if role not in {"user", "admin"}:
        raise HTTPException(status_code=400, detail="Invalid role.")

    if target.id == admin.id and role != "admin":
        raise HTTPException(
            status_code=400,
            detail="You cannot change your own administrator role.",
        )

    if (
        target.role == "admin"
        and target.is_active
        and role == "user"
        and repository.count_active_admins() <= 1
    ):
        raise HTTPException(
            status_code=400,
            detail="Cannot demote the last active administrator.",
        )

    repository.update_role(user_id, role)
    session.commit()

    return RedirectResponse("/admin/users?updated=role", status_code=303)


@admin_router.post("/users/{user_id}/status", name="admin_update_user_status")
def admin_update_user_status(
    user_id: str,
    request: Request,
    admin: Annotated[UserRecord, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
    is_active: Annotated[str, Form()],
    csrf_token: Annotated[str, Form()],
) -> RedirectResponse:
    """Activates or deactivates a user account."""
    validate_csrf_token(request, csrf_token)

    if is_active not in {"true", "false"}:
        raise HTTPException(status_code=400, detail="Invalid account status.")

    activate = is_active == "true"
    repository = SqlUserRepository(session)
    target = repository.get_by_id(user_id)

    if target is None:
        raise HTTPException(status_code=404, detail="User not found.")

    if target.id == admin.id and not activate:
        raise HTTPException(
            status_code=400,
            detail="You cannot deactivate your own account.",
        )

    if (
        target.role == "admin"
        and target.is_active
        and not activate
        and repository.count_active_admins() <= 1
    ):
        raise HTTPException(
            status_code=400,
            detail="Cannot deactivate the last active administrator.",
        )

    repository.set_active(user_id, activate)
    session.commit()

    return RedirectResponse("/admin/users?updated=status", status_code=303)
