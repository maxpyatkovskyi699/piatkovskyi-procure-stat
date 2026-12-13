from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from procure_stat.domain.ports import ProcurementRepository
from procure_stat.interfaces.api.deps import get_repository

router = APIRouter()
RepoDep = Depends(get_repository)


class HealthOut(BaseModel):
    """Стан сервісу та кількість записів у сховищі."""

    status: str = "ok"
    procurements: int = Field(ge=0)


@router.get("/health", response_model=HealthOut)
def health(repo: ProcurementRepository = RepoDep) -> HealthOut:
    """Перевіряє доступність API та повертає кількість закупівель."""
    return HealthOut(status="ok", procurements=repo.count())
