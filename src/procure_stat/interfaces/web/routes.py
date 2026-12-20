"""Web interface routes."""

from __future__ import annotations

import math
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from starlette.responses import Response

from procure_stat.adapters.persistence.watchlist_repository import (
    SqlWatchlistRepository,
)
from procure_stat.domain.read_models import UserRecord
from procure_stat.interfaces.api.deps import RepositoryDep, get_session
from procure_stat.interfaces.web.auth_routes import get_csrf_token
from procure_stat.interfaces.web.deps import get_optional_current_user

WEB_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(WEB_DIR / "templates"))

router = APIRouter()


def normalize_search_query(value: str | None) -> str | None:
    """Normalizes a search query by removing redundant whitespace."""
    if value is None:
        return None

    normalized = " ".join(value.split())

    return normalized or None


def parse_optional_amount(
    value: str | None,
    parameter_name: str,
) -> float | None:
    """Parses and validates an optional amount query parameter."""
    if value is None or not value.strip():
        return None

    normalized = value.strip()

    if "," in normalized and "." in normalized:
        raise HTTPException(
            status_code=422,
            detail=(f"{parameter_name} must use either a comma or a dot as decimal separator"),
        )

    normalized = normalized.replace(",", ".")

    try:
        decimal_amount = Decimal(normalized)
    except InvalidOperation:
        raise HTTPException(
            status_code=422,
            detail=f"{parameter_name} must be a valid number",
        ) from None

    if not decimal_amount.is_finite() or decimal_amount < 0:
        raise HTTPException(
            status_code=422,
            detail=(f"{parameter_name} must be a finite non-negative number"),
        )

    amount = float(decimal_amount)

    if not math.isfinite(amount):
        raise HTTPException(
            status_code=422,
            detail=(f"{parameter_name} must be a finite non-negative number"),
        )

    return amount


@router.get("/", name="dashboard")
def dashboard(
    request: Request,
    repo: RepositoryDep,
    current_user: Annotated[
        UserRecord | None,
        Depends(get_optional_current_user),
    ],
) -> Response:
    """Renders the dashboard with live procurement statistics."""
    context = {
        "title": "Dashboard",
        "current_user": current_user,
        "total_procurements": repo.count(),
        "total_amount": repo.total_amount(),
        "unique_companies": repo.count_companies(),
        "categories_count": repo.count_categories(),
        "average_amount": repo.average_amount(),
        "top_companies": repo.top_companies(limit=10),
        "top_procurements": repo.search(
            sort_by="amount",
            sort_order="desc",
            limit=5,
        ),
    }

    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context=context,
    )


@router.get("/tenders", name="tenders")
def tenders(
    request: Request,
    repo: RepositoryDep,
    session: Annotated[Session, Depends(get_session)],
    current_user: Annotated[
        UserRecord | None,
        Depends(get_optional_current_user),
    ],
    procurement: Annotated[str | None, Query()] = None,
    company: Annotated[str | None, Query()] = None,
    category: Annotated[str | None, Query()] = None,
    min_amount: Annotated[str | None, Query()] = None,
    max_amount: Annotated[str | None, Query()] = None,
    sort_by: Annotated[
        Literal["id", "amount", "title"],
        Query(),
    ] = "amount",
    sort_order: Annotated[
        Literal["asc", "desc"],
        Query(),
    ] = "desc",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Response:
    """Renders a filtered and paginated list of procurements."""
    procurement = normalize_search_query(procurement)
    company = normalize_search_query(company)
    category = normalize_search_query(category)

    parsed_min_amount = parse_optional_amount(
        min_amount,
        "min_amount",
    )
    parsed_max_amount = parse_optional_amount(
        max_amount,
        "max_amount",
    )

    if (
        parsed_min_amount is not None
        and parsed_max_amount is not None
        and parsed_min_amount > parsed_max_amount
    ):
        raise HTTPException(
            status_code=422,
            detail="min_amount cannot be greater than max_amount",
        )

    offset = (page - 1) * page_size

    items = repo.search(
        procurement=procurement,
        company=company,
        category=category,
        min_amount=parsed_min_amount,
        max_amount=parsed_max_amount,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=page_size,
        offset=offset,
    )

    saved_ids: set[str] = set()
    csrf_token = ""

    if current_user is not None:
        watchlist_repo = SqlWatchlistRepository(session)
        saved_ids = {item.id for item in watchlist_repo.list_for_user(current_user.id)}
        csrf_token = get_csrf_token(request)

    return_to = request.url.path
    if request.url.query:
        return_to += f"?{request.url.query}"

    total = repo.count_matching(
        procurement=procurement,
        company=company,
        category=category,
        min_amount=parsed_min_amount,
        max_amount=parsed_max_amount,
    )

    total_pages = max(1, (total + page_size - 1) // page_size)

    filter_params = {
        key: value
        for key, value in {
            "procurement": procurement,
            "company": company,
            "category": category,
            "min_amount": parsed_min_amount,
            "max_amount": parsed_max_amount,
            "sort_by": sort_by,
            "sort_order": sort_order,
            "page_size": page_size,
        }.items()
        if value is not None
    }

    previous_url = (
        str(
            request.url.include_query_params(
                **filter_params,
                page=page - 1,
            )
        )
        if page > 1
        else None
    )

    next_url = (
        str(
            request.url.include_query_params(
                **filter_params,
                page=page + 1,
            )
        )
        if page < total_pages
        else None
    )

    context = {
        "title": "Tenders",
        "current_user": current_user,
        "request": request,
        "items": items,
        "saved_ids": saved_ids,
        "csrf_token": csrf_token,
        "return_to": return_to,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "start_index": offset + 1 if total else 0,
        "end_index": min(offset + len(items), total),
        "procurement": procurement or "",
        "company": company or "",
        "category": category or "",
        "min_amount": parsed_min_amount,
        "max_amount": parsed_max_amount,
        "sort_by": sort_by,
        "sort_order": sort_order,
        "previous_url": previous_url,
        "next_url": next_url,
    }

    return templates.TemplateResponse(
        request=request,
        name="tenders/list.html",
        context=context,
    )


@router.get("/tenders/{record_id}", name="tender_detail")
def tender_detail(
    record_id: str,
    request: Request,
    repo: RepositoryDep,
    session: Annotated[Session, Depends(get_session)],
    current_user: Annotated[
        UserRecord | None,
        Depends(get_optional_current_user),
    ],
) -> Response:
    """Renders details of a single procurement record."""
    item = repo.get(record_id)

    if item is None:
        raise HTTPException(
            status_code=404,
            detail="Procurement not found",
        )

    is_saved = False
    csrf_token = ""

    if current_user is not None:
        watchlist_repo = SqlWatchlistRepository(session)
        is_saved = watchlist_repo.contains(current_user.id, item.id)
        csrf_token = get_csrf_token(request)

    return templates.TemplateResponse(
        request=request,
        name="tenders/detail.html",
        context={
            "title": item.title,
            "item": item,
            "current_user": current_user,
            "is_saved": is_saved,
            "csrf_token": csrf_token,
            "return_to": request.url.path,
        },
    )


@router.get("/analytics", name="analytics")
def analytics(
    request: Request,
    repo: RepositoryDep,
    current_user: Annotated[
        UserRecord | None,
        Depends(get_optional_current_user),
    ],
) -> Response:
    """Renders procurement analytics based on stored records."""
    total_procurements = repo.count()

    top_companies = repo.top_companies(limit=10)
    top_categories = repo.top_categories(limit=10)

    company_statistics = [
        {
            "name": company,
            "count": count,
            "percentage": (round(count / total_procurements * 100, 1) if total_procurements else 0),
        }
        for company, count in top_companies
    ]

    context = {
        "title": "Analytics",
        "current_user": current_user,
        "total_procurements": total_procurements,
        "total_amount": repo.total_amount(),
        "average_amount": repo.average_amount(),
        "unique_companies": repo.count_companies(),
        "categories_count": repo.count_categories(),
        "company_statistics": company_statistics,
        "company_chart_labels": [company for company, _ in top_companies],
        "company_chart_values": [count for _, count in top_companies],
        "category_chart_labels": [category for category, _ in top_categories],
        "category_chart_values": [count for _, count in top_categories],
        "top_procurements": repo.search(
            sort_by="amount",
            sort_order="desc",
            limit=10,
        ),
    }

    return templates.TemplateResponse(
        request=request,
        name="analytics.html",
        context=context,
    )
