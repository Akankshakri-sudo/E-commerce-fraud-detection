"""
Service Layer: Orchestrates business logic between repositories, fraud engine, and API endpoints.
Following clean architecture: Router -> Service -> Repository -> Database.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from backend.app.core import security
from backend.app.core.config import settings
from backend.app.fraud.predictor import predict_return
from backend.app.fraud.rules import evaluate_return
from backend.app.models import User
from backend.app.repositories.repositories import (CustomerRepository, DashboardRepository,
                                                    FraudCaseRepository, ProductRepository,
                                                    ReturnRepository)
from backend.app.schemas.schemas import (CaseStatusUpdate, CustomerOut, CustomerRiskDetail,
                                          CustomerWithRisk, DashboardSummary, FraudCaseDetail,
                                          FraudCaseOut, LoginRequest, ModelPerformance, NoteCreate,
                                          PredictRequest, PredictResponse, ProductReturnStats,
                                          RegisterRequest, ReturnItemOut, ReturnWithRisk, TokenResponse,
                                          UserOut)


# ---------------------------------------------------------------- Auth Service
class AuthService:
    def __init__(self, db: Session):
        self.db = db

    def authenticate_user(self, req: LoginRequest) -> TokenResponse | None:
        user = self.db.query(User).filter(User.username == req.username).first()
        if not user or not user.is_active:
            return None
        if not security.verify_password(req.password, user.hashed_password):
            return None
        token = security.create_access_token(username=user.username, role=user.role)
        return TokenResponse(access_token=token, token_type="bearer", user=UserOut.model_validate(user))

    def register_user(self, req: RegisterRequest) -> UserOut:
        existing = self.db.query(User).filter(User.username == req.username).first()
        if existing:
            raise ValueError(f"Username '{req.username}' is already taken.")
        hashed = security.hash_password(req.password)
        user = User(username=req.username, email=req.email, hashed_password=hashed, role=req.role)
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return UserOut.model_validate(user)

    def ensure_seed_users(self) -> None:
        """Seed default admin, analyst, and investigator if no users exist."""
        if self.db.query(User).count() > 0:
            return
        seeds = [
            (settings.SEED_ADMIN_USERNAME, settings.SEED_ADMIN_PASSWORD, "ADMIN", "admin@platform.local"),
            (settings.SEED_ANALYST_USERNAME, settings.SEED_ANALYST_PASSWORD, "ANALYST", "analyst@platform.local"),
            (settings.SEED_INVESTIGATOR_USERNAME, settings.SEED_INVESTIGATOR_PASSWORD, "INVESTIGATOR", "investigator@platform.local"),
        ]
        for username, password, role, email in seeds:
            hashed = security.hash_password(password)
            self.db.add(User(username=username, email=email, hashed_password=hashed, role=role))
        self.db.commit()


# ---------------------------------------------------------------- Dashboard Service
class DashboardService:
    def __init__(self, db: Session):
        self.repo = DashboardRepository(db)

    def get_summary(self) -> DashboardSummary:
        base = self.repo.base_counts()
        flagged = self.repo.flagged_counts()
        
        tot_orders = base["total_orders"]
        tot_returns = base["total_returns"]
        del_orders = base["delivered_orders"]
        
        ret_rate = round((tot_returns / del_orders * 100), 2) if del_orders > 0 else 0.0
        susp_returns = flagged["potentially_suspicious_returns"]
        susp_rate = round((susp_returns / tot_returns * 100), 2) if tot_returns > 0 else 0.0
        
        mismatch_cnt = base["product_mismatch_returns"]
        mismatch_rate = round((mismatch_cnt / tot_returns * 100), 2) if tot_returns > 0 else 0.0

        return DashboardSummary(
            total_orders=tot_orders,
            delivered_orders=del_orders,
            total_returns=tot_returns,
            return_rate_pct=ret_rate,
            potentially_suspicious_returns=susp_returns,
            suspicious_return_rate_pct=susp_rate,
            high_risk_returns=flagged["high_risk_returns"],
            potentially_suspicious_refund_exposure=flagged["potentially_suspicious_refund_exposure"],
            product_mismatch_returns=mismatch_cnt,
            product_mismatch_rate_pct=mismatch_rate,
            average_return_value=base["average_return_value"],
            total_customers=base["total_customers"],
            average_order_value=base["average_order_value"],
        )

    def get_monthly_trends(self) -> list[dict]:
        return self.repo.monthly_trend()

    def get_category_breakdown(self) -> list[dict]:
        return self.repo.category_breakdown()

    def get_region_breakdown(self) -> list[dict]:
        return self.repo.region_breakdown()


# ---------------------------------------------------------------- Return Service
class ReturnService:
    def __init__(self, db: Session):
        self.repo = ReturnRepository(db)

    def list_returns(
        self,
        page: int = 1,
        page_size: int = 25,
        risk_level: str | None = None,
        category: str | None = None,
        mismatch: bool | None = None,
        status_filter: str | None = None,
        search: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        flagged_only: bool = False,
    ) -> tuple[list[ReturnWithRisk], int]:
        items, total = self.repo.list(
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
        return [ReturnWithRisk(**item) for item in items], total

    def get_return(self, return_id: str) -> ReturnWithRisk | None:
        data = self.repo.get(return_id)
        if not data:
            return None
        return ReturnWithRisk(**data)

    def get_timing_buckets(self) -> list[dict]:
        return self.repo.timing_buckets()


# ---------------------------------------------------------------- Customer Service
class CustomerService:
    def __init__(self, db: Session):
        self.repo = CustomerRepository(db)

    def list_customers(
        self,
        page: int = 1,
        page_size: int = 25,
        risk_level: str | None = None,
        search: str | None = None,
        region: str | None = None,
        segment: str | None = None,
        min_risk_score: int | None = None,
    ) -> tuple[list[CustomerWithRisk], int]:
        items, total = self.repo.list(
            page=page,
            page_size=page_size,
            risk_level=risk_level,
            search=search,
            region=region,
            segment=segment,
            min_risk_score=min_risk_score,
        )
        return [CustomerWithRisk(**item) for item in items], total

    def get_customer_detail(self, customer_id: str) -> CustomerRiskDetail | None:
        data = self.repo.get(customer_id)
        if not data:
            return None
        cust_out = CustomerOut.model_validate(data["customer"])
        return CustomerRiskDetail(
            customer=cust_out,
            features=data["features"],
            risk_score=data["risk_score"],
            risk_level=data["risk_level"],
            recent_returns=data["recent_returns"],
        )


# ---------------------------------------------------------------- Fraud Case Service
class FraudCaseService:
    def __init__(self, db: Session):
        self.repo = FraudCaseRepository(db)
        self.db = db

    def list_cases(
        self,
        page: int = 1,
        page_size: int = 25,
        risk_level: str | None = None,
        status_filter: str | None = None,
        search: str | None = None,
    ) -> tuple[list[FraudCaseOut], int]:
        cases, total = self.repo.list(
            page=page, page_size=page_size, risk_level=risk_level, status_filter=status_filter, search=search
        )
        return [FraudCaseOut.model_validate(c) for c in cases], total

    def get_case_detail(self, case_id: int) -> FraudCaseDetail | None:
        import json
        case_obj = self.repo.get(case_id)
        if not case_obj:
            return None

        # deserialize risk_reasons if stored as JSON string or dict
        reasons_list = []
        raw_reasons = case_obj.risk_reasons
        if isinstance(raw_reasons, str):
            try:
                raw_reasons = json.loads(raw_reasons)
            except Exception:
                raw_reasons = None

        if isinstance(raw_reasons, dict):
            reasons_list = raw_reasons.get("texts", [])

        # Fetch return detail
        ret_repo = ReturnRepository(self.db)
        ret_data = ret_repo.get(case_obj.return_id)

        # Fetch customer detail
        cust_repo = CustomerRepository(self.db)
        cust_data = cust_repo.get(case_obj.customer_id)

        # Fetch notes
        notes_objs = self.repo.notes(case_id)
        notes_list = [
            {
                "id": n.id,
                "author_name": n.author_name,
                "note": n.note,
                "created_at": n.created_at.isoformat() if n.created_at else None,
            }
            for n in notes_objs
        ]

        out = FraudCaseDetail(
            case_id=case_obj.case_id,
            return_id=case_obj.return_id,
            order_id=case_obj.order_id,
            customer_id=case_obj.customer_id,
            risk_score=case_obj.risk_score,
            risk_level=case_obj.risk_level,
            product_mismatch=case_obj.product_mismatch,
            price_difference=case_obj.price_difference,
            price_difference_pct=case_obj.price_difference_pct,
            return_rate=case_obj.return_rate,
            previous_suspicious_returns=case_obj.previous_suspicious_returns,
            investigation_status=case_obj.investigation_status,
            created_at=case_obj.created_at,
            risk_reasons=raw_reasons if isinstance(raw_reasons, dict) else None,
            reasons=reasons_list,
            message=f"Case classified as {case_obj.risk_level} risk. Investigation recommended.",
            return_details=ret_data,
            customer_history=cust_data["features"] if cust_data else None,
            notes=notes_list,
        )
        return out

    def update_status(self, case_id: int, status_update: CaseStatusUpdate) -> FraudCaseOut | None:
        updated = self.repo.set_status(case_id, status_update.investigation_status)
        if not updated:
            return None
        return FraudCaseOut.model_validate(updated)

    def add_note(self, case_id: int, note_in: NoteCreate, user: User) -> dict:
        case_obj = self.repo.get(case_id)
        if not case_obj:
            raise ValueError(f"Case {case_id} not found.")
        note_obj = self.repo.add_note(case_id, note_in.note, user)
        return {
            "id": note_obj.id,
            "case_id": note_obj.case_id,
            "author_name": note_obj.author_name,
            "note": note_obj.note,
            "created_at": note_obj.created_at.isoformat() if note_obj.created_at else None,
        }

    def get_status_counts(self) -> dict:
        return self.repo.status_counts()


# ---------------------------------------------------------------- Product Service
class ProductService:
    def __init__(self, db: Session):
        self.repo = ProductRepository(db)

    def top_returned_products(
        self, page: int = 1, page_size: int = 25, category: str | None = None
    ) -> tuple[list[ProductReturnStats], int]:
        items, total = self.repo.top_returned(page=page, page_size=page_size, category=category)
        return [ProductReturnStats(**item) for item in items], total

    def brand_stats(self) -> list[dict]:
        return self.repo.brand_stats()


# ---------------------------------------------------------------- Fraud Prediction Service
class FraudPredictionService:
    def __init__(self, db: Session):
        self.db = db

    def predict(self, req: PredictRequest) -> PredictResponse:
        features = {}
        target_return_id = req.return_id

        if target_return_id:
            from backend.app.models import ReturnFeature
            rf = self.db.query(ReturnFeature).filter(ReturnFeature.return_id == target_return_id).first()
            if rf:
                features = {
                    "product_mismatch": rf.product_mismatch,
                    "price_difference_pct": rf.price_difference_pct,
                    "price_difference": rf.price_difference,
                    "days_to_return": rf.days_to_return,
                    "refund_amount": rf.refund_amount,
                    "ordered_product_price": rf.ordered_product_price,
                    "customer_return_rate": rf.customer_return_rate,
                    "prev_suspicious_count": rf.prev_suspicious_count,
                    "customer_account_age_days": rf.customer_account_age_days,
                    "order_value": rf.order_value,
                    "customer_prev_return_count": rf.customer_prev_return_count,
                    "prev_mismatch_count": rf.prev_mismatch_count,
                    "customer_average_return_value": rf.customer_average_return_value,
                    "category_return_rate": rf.category_return_rate,
                }
        elif req.features:
            features = req.features

        result = predict_return(features)
        return PredictResponse(
            return_id=target_return_id,
            rule_engine=result["rule_engine"],
            ml_model=result["ml_model"],
        )

    def model_performance(self) -> ModelPerformance:
        import json
        import os

        reports_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "reports"))
        metrics_file = os.path.join(reports_dir, "model_metrics.json")
        
        models_list = []
        best_model = None
        rule_baseline = None
        group_split = None
        label_prov = "Rule Engine High/Medium scores + synthetic behavior ground truth labels"

        if os.path.exists(metrics_file):
            with open(metrics_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                models_list = data.get("models", [])
                best_model = data.get("best_model")
                rule_baseline = data.get("rule_engine_baseline")
                group_split = data.get("group_split_check")
                if "label_provenance" in data:
                    label_prov = data["label_provenance"]

        return ModelPerformance(
            models=models_list,
            best_model=best_model,
            rule_engine_baseline=rule_baseline,
            group_split_check=group_split,
            label_provenance=label_prov,
        )
