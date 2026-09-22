"""Fraud Cases & Investigation Management API routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.core.deps import get_current_user, get_db, require_roles
from backend.app.models import User
from backend.app.schemas.schemas import CaseStatusUpdate, FraudCaseDetail, FraudCaseOut, NoteCreate
from backend.app.services.services import FraudCaseService

router = APIRouter(prefix="/fraud-cases", tags=["Fraud Cases"])


@router.get("", response_model=dict)
def list_cases(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    risk_level: str | None = Query(None),
    status_filter: str | None = Query(None, alias="status"),
    search: str | None = Query(None),
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    service = FraudCaseService(db)
    items, total = service.list_cases(
        page=page, page_size=page_size, risk_level=risk_level, status_filter=status_filter, search=search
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


@router.get("/high-risk", response_model=dict)
def list_high_risk_cases(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    search: str | None = Query(None),
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    service = FraudCaseService(db)
    items, total = service.list_cases(
        page=page, page_size=page_size, risk_level="HIGH", status_filter=None, search=search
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


@router.get("/status-counts", response_model=dict)
def get_status_counts(
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    service = FraudCaseService(db)
    return service.get_status_counts()


@router.get("/{case_id}", response_model=FraudCaseDetail)
def get_case_detail(
    case_id: int,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    service = FraudCaseService(db)
    detail = service.get_case_detail(case_id)
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Fraud case #{case_id} not found.",
        )
    return detail


@router.put("/{case_id}/status", response_model=FraudCaseOut)
def update_case_status(
    case_id: int,
    status_update: CaseStatusUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles("ADMIN", "INVESTIGATOR")),
):
    service = FraudCaseService(db)
    updated = service.update_status(case_id, status_update)
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Fraud case #{case_id} not found.",
        )
    return updated


@router.post("/{case_id}/notes", response_model=dict)
def add_case_note(
    case_id: int,
    note_in: NoteCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "INVESTIGATOR", "ANALYST")),
):
    service = FraudCaseService(db)
    try:
        return service.add_note(case_id, note_in, current_user)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
