"""User profile routes."""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from procure_stat.domain.read_models import UserRecord
from procure_stat.interfaces.web.deps import get_current_user

profile_router = APIRouter(tags=["web-profile"])

templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


@profile_router.get("/profile", response_class=HTMLResponse)
def profile_page(
    request: Request,
    user: Annotated[UserRecord, Depends(get_current_user)],
) -> HTMLResponse:
    """Displays the authenticated user's profile."""
    return templates.TemplateResponse(
        request=request,
        name="profile.html",
        context={
            "user": user,
            "current_user": user,
        },
    )
