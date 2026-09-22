"""Fraud Prediction & Model Performance API routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.core.deps import get_current_user, get_db
from backend.app.schemas.schemas import ModelPerformance, PredictRequest, PredictResponse
from backend.app.services.services import FraudPredictionService

router = APIRouter(prefix="/fraud", tags=["Fraud Prediction"])


@router.post("/predict", response_model=PredictResponse)
def predict_fraud_risk(
    req: PredictRequest,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    service = FraudPredictionService(db)
    return service.predict(req)


@router.get("/performance", response_model=ModelPerformance)
def get_model_performance(
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    service = FraudPredictionService(db)
    return service.model_performance()
