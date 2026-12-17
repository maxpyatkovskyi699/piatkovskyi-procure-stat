from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from procure_stat.domain.ports import ProcurementRepository
from procure_stat.interfaces.api.deps import get_repository
from procure_stat.interfaces.api.responses import API_ERROR_RESPONSES

router = APIRouter()
RepoDep = Depends(get_repository)


class StatsSummaryOut(BaseModel):
    """Aggregated procurement statistics."""

    total: int = Field(ge=0)
    average_amount: float = Field(ge=0.0)
    top_companies: list[tuple[str, int]]


@router.get(
    "/stats",
    response_model=StatsSummaryOut,
    responses=API_ERROR_RESPONSES,
)
def stats_summary(repo: ProcurementRepository = RepoDep) -> StatsSummaryOut:
    """Returns basic procurement analytics."""
    return StatsSummaryOut(
        total=repo.count(),
        average_amount=repo.average_amount(),
        top_companies=repo.top_companies(limit=5),
    )
