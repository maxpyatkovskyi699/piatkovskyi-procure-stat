"""Dependencies for web authentication and authorization."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from procure_stat.adapters.persistence.user_repository import SqlUserRepository
from procure_stat.domain.read_models import UserRecord
from procure_stat.interfaces.api.deps import get_session


def get_optional_current_user(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
) -> UserRecord | None:
    """Returns the authenticated active user or None for guests."""
    user_id = request.session.get("user_id")

    if not isinstance(user_id, str):
        return None

    user = SqlUserRepository(session).get_by_id(user_id)

    if user is None or not user.is_active:
        request.session.clear()
        return None

    return user


def get_current_user(
    user: Annotated[UserRecord | None, Depends(get_optional_current_user)],
) -> UserRecord:
    """Returns the authenticated active user."""
    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required.",
        )

    return user


def require_admin(
    user: Annotated[UserRecord, Depends(get_current_user)],
) -> UserRecord:
    """Requires the authenticated user to have the admin role."""
    if user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Administrator access required.",
        )

    return user
