from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from procure_stat.domain.ports import ProcurementRepository
from procure_stat.interfaces.api.deps import get_repository
from procure_stat.interfaces.api.responses import API_ERROR_RESPONSES

router = APIRouter()
RepoDep = Depends(get_repository)


class HealthOut(BaseModel):
    """Service status and the number of records in storage."""

    status: str = "ok"
    procurements: int = Field(ge=0)


@router.get(
    "/health",
    response_model=HealthOut,
    responses=API_ERROR_RESPONSES,
)
def health(repo: ProcurementRepository = RepoDep) -> HealthOut:
    """Checks API availability and returns the number of procurements."""
    return HealthOut(status="ok", procurements=repo.count())
