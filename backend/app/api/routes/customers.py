"""Customer Analytics API routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.core.deps import get_current_user, get_db
from backend.app.schemas.schemas import CustomerRiskDetail, CustomerWithRisk
from backend.app.services.services import CustomerService

router = APIRouter(prefix="/customers", tags=["Customers"])


@router.get("", response_model=dict)
def list_customers(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    risk_level: str | None = Query(None),
    search: str | None = Query(None),
    region: str | None = Query(None),
    segment: str | None = Query(None),
    min_risk_score: int | None = Query(None),
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    service = CustomerService(db)
    items, total = service.list_customers(
        page=page,
        page_size=page_size,
        risk_level=risk_level,
        search=search,
        region=region,
        segment=segment,
        min_risk_score=min_risk_score,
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


@router.get("/{customer_id}", response_model=CustomerRiskDetail)
def get_customer_detail(
    customer_id: str,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    service = CustomerService(db)
    detail = service.get_customer_detail(customer_id)
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Customer '{customer_id}' not found.",
        )
    return detail


@router.get("/{customer_id}/risk", response_model=dict)
def get_customer_risk_summary(
    customer_id: str,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    service = CustomerService(db)
    detail = service.get_customer_detail(customer_id)
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Customer '{customer_id}' not found.",
        )
    return {
        "customer_id": detail.customer.customer_id,
        "name": detail.customer.name,
        "risk_score": detail.risk_score,
        "risk_level": detail.risk_level,
        "features": detail.features,
    }
