"""Analytics API routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.core.deps import get_current_user, get_db
from backend.app.schemas.schemas import MonthlyPoint
from backend.app.services.services import DashboardService, ReturnService

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/monthly", response_model=list[MonthlyPoint])
def get_monthly_analytics(
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    service = DashboardService(db)
    items = service.get_monthly_trends()
    return [MonthlyPoint(**item) for item in items]


@router.get("/timing", response_model=list[dict])
def get_return_timing_analytics(
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    service = ReturnService(db)
    return service.get_timing_buckets()
