from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, status

from procure_stat.domain.models import Procurement
from procure_stat.domain.ports import ProcurementRepository
from procure_stat.interfaces.api.deps import RepositoryDep, SessionDep
from procure_stat.interfaces.api.responses import (
    API_ERROR_RESPONSES,
    PROCUREMENT_CONFLICT_RESPONSE,
    PROCUREMENT_NOT_FOUND_RESPONSE,
)
from procure_stat.interfaces.api.schemas import (
    ProcurementCreateIn,
    ProcurementListOut,
    ProcurementOut,
)

router = APIRouter()


def _make_record_id(title: str, company: str | None) -> str:
    """Generates a stable identifier based on the title + company pair."""
    key = f"{title}::{(company or '').strip()}"
    return str(uuid.uuid5(uuid.NAMESPACE_URL, key))


def _has_duplicate_pair(
    repo: ProcurementRepository,
    title: str,
    company: str | None,
) -> bool:
    """Checks whether a procurement with the same title + company pair already exists."""
    if not company:
        return False

    offset = 0
    page_size = 200

    while True:
        batch = repo.search(
            company=company,
            limit=page_size,
            offset=offset,
        )

        if not batch:
            return False

        if any(item.title == title and item.company == company for item in batch):
            return True

        if len(batch) < page_size:
            return False

        offset += page_size


@router.get(
    "/procurements",
    response_model=ProcurementListOut,
    responses=API_ERROR_RESPONSES,
)
def list_procurements(
    company: str | None = Query(default=None),
    category: str | None = Query(default=None),
    min_amount: float | None = Query(default=None, ge=0.0),
    max_amount: float | None = Query(default=None, ge=0.0),
    sort_by: Literal["id", "amount"] = Query(default="id"),
    sort_order: Literal["asc", "desc"] = Query(default="asc"),
    limit: int = Query(default=20, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    *,
    repo: RepositoryDep,
) -> ProcurementListOut:
    """Returns filtered, sorted, and paginated procurement records."""
    if min_amount is not None and max_amount is not None and min_amount > max_amount:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="min_amount cannot exceed max_amount",
        )

    items = repo.search(
        company=company,
        category=category,
        min_amount=min_amount,
        max_amount=max_amount,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )

    total = repo.count_matching(
        company=company,
        category=category,
        min_amount=min_amount,
        max_amount=max_amount,
    )

    return ProcurementListOut(
        items=[ProcurementOut.of(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/procurements/{record_id}",
    response_model=ProcurementOut,
    responses={
        **API_ERROR_RESPONSES,
        404: PROCUREMENT_NOT_FOUND_RESPONSE,
    },
)
def get_procurement(
    record_id: str,
    repo: RepositoryDep,
) -> ProcurementOut:
    """Returns a procurement by ID, or a 404 response if it does not exist."""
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
    responses={
        **API_ERROR_RESPONSES,
        409: PROCUREMENT_CONFLICT_RESPONSE,
    },
)
def create_procurement(
    payload: ProcurementCreateIn,
    *,
    repo: RepositoryDep,
    session: SessionDep,
) -> ProcurementOut:
    """Creates a procurement and returns 409 if the title + company pair is a duplicate."""
    if _has_duplicate_pair(
        repo,
        title=payload.title,
        company=payload.company,
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Procurement with title '{payload.title}' "
                f"and company '{payload.company}' already exists"
            ),
        )

    domain_item = Procurement(
        id=_make_record_id(
            title=payload.title,
            company=payload.company,
        ),
        title=payload.title,
        company=payload.company,
        amount=payload.amount,
        category=payload.category,
    )

    saved = repo.add_one(domain_item)
    session.commit()

    return ProcurementOut.of(saved)
