"""Product Analytics API routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.core.deps import get_current_user, get_db
from backend.app.schemas.schemas import ProductReturnStats
from backend.app.services.services import ProductService

router = APIRouter(prefix="/products", tags=["Products"])


@router.get("/returns", response_model=dict)
def top_returned_products(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    category: str | None = Query(None),
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    service = ProductService(db)
    items, total = service.top_returned_products(page=page, page_size=page_size, category=category)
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


@router.get("/brand-stats", response_model=list[dict])
def get_brand_stats(
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    service = ProductService(db)
    return service.brand_stats()
