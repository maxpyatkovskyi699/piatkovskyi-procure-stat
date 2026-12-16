"""Web interface package."""

from procure_stat.interfaces.web.auth_routes import auth_router
from procure_stat.interfaces.web.routes import router

router.include_router(auth_router)

__all__ = ["router"]
