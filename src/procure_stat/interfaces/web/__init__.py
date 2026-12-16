"""Web interface package."""

from procure_stat.interfaces.web.admin_routes import admin_router
from procure_stat.interfaces.web.auth_routes import auth_router
from procure_stat.interfaces.web.profile_routes import profile_router
from procure_stat.interfaces.web.routes import router
from procure_stat.interfaces.web.watchlist_routes import watchlist_router

router.include_router(auth_router)
router.include_router(profile_router)
router.include_router(watchlist_router)
router.include_router(admin_router)

__all__ = ["router"]
