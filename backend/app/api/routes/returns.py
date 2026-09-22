"""Return Analytics API routes."""
from __future__ import annotations

from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.core.deps import get_current_user, get_db
from backend.app.schemas.schemas import ReturnWithRisk
from backend.app.services.services import ReturnService

router = APIRouter(prefix="/returns", tags=["Returns"])


@router.get("", response_model=dict)
def list_returns(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    risk_level: str | None = Query(None),
    category: str | None = Query(None),
    mismatch: bool | None = Query(None),
    status_filter: str | None = Query(None, alias="status"),
    search: str | None = Query(None),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    flagged_only: bool = Query(False),
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    service = ReturnService(db)
    items, total = service.list_returns(
        page=page,
        page_size=page_size,
        risk_level=risk_level,
        category=category,
        mismatch=mismatch,
        status_filter=status_filter,
        search=search,
        date_from=date_from,
        date_to=date_to,
        flagged_only=flagged_only,
    )
    total_pages = (total + page_size - 1) // page_size if total > 0 else 1
    return {
        "data": [item.model_dump() for item in items],
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": total_pages,
        },
    }


@router.get("/timing-buckets", response_model=list[dict])
def get_timing_buckets(
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    service = ReturnService(db)
    return service.get_timing_buckets()


@router.get("/{return_id}", response_model=ReturnWithRisk)
def get_return(
    return_id: str,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    service = ReturnService(db)
    ret = service.get_return(return_id)
    if not ret:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Return '{return_id}' not found.",
        )
    return ret
