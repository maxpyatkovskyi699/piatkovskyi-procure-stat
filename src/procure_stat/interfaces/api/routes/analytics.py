from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from procure_stat.domain.ports import ProcurementRepository
from procure_stat.interfaces.api.deps import get_repository

router = APIRouter()
RepoDep = Depends(get_repository)


class StatsSummaryOut(BaseModel):
    """Агрегована статистика по закупівлях."""

    total: int = Field(ge=0)
    average_amount: float = Field(ge=0.0)
    top_companies: list[tuple[str, int]]


@router.get("/stats", response_model=StatsSummaryOut)
def stats_summary(repo: ProcurementRepository = RepoDep) -> StatsSummaryOut:
    """Повертає базову аналітику по закупівлях."""
    return StatsSummaryOut(
        total=repo.count(),
        average_amount=repo.average_amount(),
        top_companies=repo.top_companies(limit=5),
    )
