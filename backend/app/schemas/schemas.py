"""Pydantic v2 request/response schemas."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------- auth
class LoginRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=6, max_length=128)


class RegisterRequest(LoginRequest):
    email: str | None = None
    role: Literal["ADMIN", "ANALYST", "INVESTIGATOR"] = "ANALYST"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    email: str | None
    role: str
    is_active: bool


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------------------------------------------------------------- common
class Page(BaseModel):
    page: int
    page_size: int
    total: int
    total_pages: int


# ---------------------------------------------------------------- dashboard
class DashboardSummary(BaseModel):
    total_orders: int
    delivered_orders: int
    total_returns: int
    return_rate_pct: float
    potentially_suspicious_returns: int
    suspicious_return_rate_pct: float
    high_risk_returns: int
    potentially_suspicious_refund_exposure: float
    product_mismatch_returns: int
    product_mismatch_rate_pct: float
    average_return_value: float
    total_customers: int
    average_order_value: float
    # careful wording per project spec
    disclaimer: str = ("Scores are risk indicators from a decision-support "
                       "system; they do not prove fraudulent intent.")


class TimePoint(BaseModel):
    period: str
    returns_count: int = 0
    suspicious_count: int = 0
    mismatch_count: int = 0
    refund_amount: float = 0.0


class BreakdownPoint(BaseModel):
    label: str
    returns_count: int
    mismatch_count: int = 0
    return_rate_pct: float | None = None
    refund_amount: float = 0.0


# ---------------------------------------------------------------- returns
class ReturnItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    return_id: str
    order_id: str
    customer_id: str
    ordered_product_id: str
    returned_product_id: str
    return_date: date
    return_reason: str
    refund_amount: float
    return_status: str


class ReturnWithRisk(ReturnItemOut):
    product_mismatch: bool = False
    risk_score: int | None = None
    risk_level: str | None = None
    ordered_product_name: str | None = None
    returned_product_name: str | None = None
    category: str | None = None
    price_difference: float | None = None
    days_to_return: int | None = None


# ---------------------------------------------------------------- customers
class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    customer_id: str
    name: str
    email: str | None
    location: str
    region: str
    customer_segment: str


class CustomerWithRisk(CustomerOut):
    total_orders: int = 0
    delivered_orders: int = 0
    total_returns: int = 0
    return_rate: float = 0.0
    total_refund_amount: float = 0.0
    suspicious_return_count: int = 0
    product_mismatch_count: int = 0
    risk_score: int = 0
    risk_level: str = "LOW"


class CustomerRiskDetail(BaseModel):
    customer: CustomerOut
    features: dict[str, Any]
    risk_score: int
    risk_level: str
    recent_returns: list[dict[str, Any]]


# ---------------------------------------------------------------- fraud cases
class FraudReason(BaseModel):
    rule: str
    points: int


class FraudCaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    case_id: int
    return_id: str
    order_id: str
    customer_id: str
    risk_score: int
    risk_level: str
    product_mismatch: int
    price_difference: float
    price_difference_pct: float
    return_rate: float
    previous_suspicious_returns: int
    investigation_status: str
    created_at: datetime | None = None


class FraudCaseDetail(FraudCaseOut):
    risk_reasons: dict[str, Any] | None = None
    reasons: list[str] = []
    message: str = ""
    return_details: dict[str, Any] | None = None
    customer_history: dict[str, Any] | None = None
    notes: list[dict[str, Any]] = []


class CaseStatusUpdate(BaseModel):
    investigation_status: Literal["PENDING", "UNDER_REVIEW", "CLEARED",
                                  "CONFIRMED_SUSPICIOUS"]


class NoteCreate(BaseModel):
    note: str = Field(min_length=3, max_length=4000)


# ---------------------------------------------------------------- products
class ProductReturnStats(BaseModel):
    product_id: str
    product_name: str | None
    category: str
    brand: str
    returns_count: int
    mismatch_count: int
    total_refund: float
    avg_refund: float


# ---------------------------------------------------------------- analytics
class MonthlyPoint(BaseModel):
    month: str
    orders_count: int = 0
    returns_count: int = 0
    suspicious_count: int = 0
    mismatch_count: int = 0
    refund_amount: float = 0.0
    return_rate_pct: float = 0.0


# ---------------------------------------------------------------- fraud predict
class PredictRequest(BaseModel):
    """Either provide return_id to score a stored return, or raw features."""
    return_id: str | None = None
    features: dict[str, float] | None = None


class PredictResponse(BaseModel):
    return_id: str | None = None
    rule_engine: dict[str, Any]
    ml_model: dict[str, Any] | None = None
    disclaimer: str = ("Combined decision-support output. A high score means "
                       "'investigate', never 'confirmed fraud'.")


class ModelPerformance(BaseModel):
    models: list[dict[str, Any]]
    best_model: dict[str, Any] | None = None
    rule_engine_baseline: dict[str, Any] | None = None
    group_split_check: dict[str, Any] | None = None
    label_provenance: str
