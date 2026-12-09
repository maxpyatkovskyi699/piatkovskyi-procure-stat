from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from procure_stat.api.deps import get_repository
from procure_stat.api.schemas import (
    ProcurementCreateIn,
    ProcurementListOut,
    ProcurementOut,
)
from procure_stat.domain.models import Procurement
from procure_stat.services.ports import ProcurementRepository

router = APIRouter()
RepoDep = Depends(get_repository)


class HealthOut(BaseModel):
    """Стан сервісу та кількість записів у сховищі."""

    status: str = "ok"
    procurements: int = Field(ge=0)


class StatsSummaryOut(BaseModel):
    """Агрегована статистика по закупівлях."""

    total: int = Field(ge=0)
    average_amount: float = Field(ge=0.0)
    top_companies: list[tuple[str, int]]


def _commit_if_session_present(repo: ProcurementRepository) -> None:
    """Фіксує транзакцію, якщо репозиторій тримає активну SQLAlchemy-сесію."""
    session: Any = getattr(repo, "_session", None)
    if session is not None and hasattr(session, "commit"):
        session.commit()


def _make_record_id(title: str, company: str | None) -> str:
    """Формує стабільний ідентифікатор сутності за ключовою парою title + company."""
    key = f"{title}::{(company or '').strip()}"
    return str(uuid.uuid5(uuid.NAMESPACE_URL, key))


def _has_duplicate_pair(
    repo: ProcurementRepository,
    title: str,
    company: str | None,
) -> bool:
    """Перевіряє, чи вже існує закупівля з такою самою парою назва + компанія."""
    if not company:
        return False
    offset = 0
    page_size = 200
    while True:
        batch = repo.search(company=company, limit=page_size, offset=offset)
        if not batch:
            return False
        if any(item.title == title and item.company == company for item in batch):
            return True
        if len(batch) < page_size:
            return False
        offset += page_size


@router.get("/health", response_model=HealthOut)
def health(repo: ProcurementRepository = RepoDep) -> HealthOut:
    """Перевіряє доступність API та повертає кількість закупівель."""
    return HealthOut(status="ok", procurements=repo.count())


@router.get("/procurements", response_model=ProcurementListOut)
def list_procurements(
    company: str | None = Query(default=None),
    category: str | None = Query(default=None),
    min_amount: float | None = Query(default=None, ge=0.0),
    limit: int = Query(default=20, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    repo: ProcurementRepository = RepoDep,
) -> ProcurementListOut:
    """Повертає відфільтрований список закупівель із пагінацією."""
    items = repo.search(
        company=company,
        category=category,
        min_amount=min_amount,
        limit=limit,
        offset=offset,
    )
    total = repo.count_matching(
        company=company,
        category=category,
        min_amount=min_amount,
    )
    return ProcurementListOut(
        items=[ProcurementOut.of(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/procurements/{record_id}", response_model=ProcurementOut)
def get_procurement(
    record_id: str,
    repo: ProcurementRepository = RepoDep,
) -> ProcurementOut:
    """Повертає одну закупівлю за ID або 404, якщо її немає."""
    record = repo.get(record_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Procurement '{record_id}' not found",
        )
    return ProcurementOut.of(record)


@router.post(
    "/procurements",
    response_model=ProcurementOut,
    status_code=status.HTTP_201_CREATED,
)
def create_procurement(
    payload: ProcurementCreateIn,
    repo: ProcurementRepository = RepoDep,
) -> ProcurementOut:
    """Створює запис закупівлі; повертає 409 при дублікаті пари (title, company)."""
    if _has_duplicate_pair(repo, title=payload.title, company=payload.company):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Procurement with title '{payload.title}' "
                f"and company '{payload.company}' already exists"
            ),
        )

    domain_item = Procurement(
        id=_make_record_id(title=payload.title, company=payload.company),
        title=payload.title,
        company=payload.company,
        amount=payload.amount,
        category=payload.category,
    )
    saved = repo.add_one(domain_item)
    _commit_if_session_present(repo)
    return ProcurementOut.of(saved)


@router.get("/stats", response_model=StatsSummaryOut)
def stats_summary(repo: ProcurementRepository = RepoDep) -> StatsSummaryOut:
    """Повертає базову аналітику по закупівлях."""
    return StatsSummaryOut(
        total=repo.count(),
        average_amount=repo.average_amount(),
        top_companies=repo.top_companies(limit=5),
    )
