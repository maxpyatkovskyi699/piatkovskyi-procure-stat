from fastapi import APIRouter

from procure_stat.interfaces.api.routes.analytics import router as analytics_router
from procure_stat.interfaces.api.routes.health import router as health_router
from procure_stat.interfaces.api.routes.tenders import router as tenders_router

router = APIRouter()
router.include_router(health_router)
router.include_router(tenders_router)
router.include_router(analytics_router)

__all__ = ["router"]
