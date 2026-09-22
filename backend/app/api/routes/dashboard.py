"""Executive Dashboard API routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.core.deps import get_current_user, get_db
from backend.app.schemas.schemas import BreakdownPoint, DashboardSummary, TimePoint
from backend.app.services.services import DashboardService

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardSummary)
def get_dashboard_summary(
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    service = DashboardService(db)
    return service.get_summary()


@router.get("/monthly", response_model=list[TimePoint])
def get_monthly_trends(
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    service = DashboardService(db)
    items = service.get_monthly_trends()
    return [TimePoint(**item) for item in items]


@router.get("/categories", response_model=list[BreakdownPoint])
def get_category_breakdown(
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    service = DashboardService(db)
    items = service.get_category_breakdown()
    return [BreakdownPoint(**item) for item in items]


@router.get("/regions", response_model=list[BreakdownPoint])
def get_region_breakdown(
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    service = DashboardService(db)
    items = service.get_region_breakdown()
    return [BreakdownPoint(**item) for item in items]
