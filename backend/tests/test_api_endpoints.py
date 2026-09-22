"""Tests for FastAPI endpoints."""
from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.models.entities import Customer, FraudCase, Order, Product, Return


def seed_test_data(db: Session):
    c1 = Customer(
        customer_id="C1001",
        name="Test Customer",
        email="test@cust.com",
        location="Mumbai",
        region="West",
        customer_segment="VIP",
        registration_date=date(2023, 1, 1),
    )
    p1 = Product(
        product_id="P1001",
        product_name="Premium Headphones",
        category="Electronics",
        brand="BrandA",
        price=12999.0,
        cost=8000.0,
        seller_id="S101",
    )
    p2 = Product(
        product_id="P2045",
        product_name="Generic Headphones",
        category="Electronics",
        brand="BrandB",
        price=1499.0,
        cost=800.0,
        seller_id="S102",
    )
    o1 = Order(
        order_id="ORD1001",
        customer_id="C1001",
        order_date=date(2023, 5, 1),
        delivery_date=date(2023, 5, 3),
        order_status="DELIVERED",
        total_amount=12999.0,
    )
    r1 = Return(
        return_id="RET1001",
        order_id="ORD1001",
        customer_id="C1001",
        ordered_product_id="P1001",
        returned_product_id="P2045",
        return_date=date(2023, 5, 4),
        return_reason="Defective",
        refund_amount=12999.0,
        return_status="APPROVED",
    )
    fc1 = FraudCase(
        return_id="RET1001",
        order_id="ORD1001",
        customer_id="C1001",
        risk_score=85,
        risk_level="HIGH",
        product_mismatch=1,
        price_difference=11500.0,
        price_difference_pct=88.4,
        return_rate=0.6,
        previous_suspicious_returns=2,
        investigation_status="PENDING",
    )

    db.add_all([c1, p1, p2, o1, r1, fc1])
    db.commit()


def test_health_check(client: TestClient):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_dashboard_summary_endpoint(client: TestClient, analyst_token: str, db_session: Session):
    seed_test_data(db_session)
    response = client.get("/api/dashboard/summary", headers={"Authorization": f"Bearer {analyst_token}"})
    assert response.status_code == 200
    data = response.json()
    assert "total_orders" in data
    assert "total_returns" in data
    assert "return_rate_pct" in data
    assert "disclaimer" in data


def test_list_returns_endpoint(client: TestClient, analyst_token: str, db_session: Session):
    seed_test_data(db_session)
    response = client.get("/api/returns", headers={"Authorization": f"Bearer {analyst_token}"})
    assert response.status_code == 200
    data = response.json()
    assert "data" in data
    assert "pagination" in data
    assert len(data["data"]) >= 1


def test_list_customers_endpoint(client: TestClient, analyst_token: str, db_session: Session):
    seed_test_data(db_session)
    response = client.get("/api/customers", headers={"Authorization": f"Bearer {analyst_token}"})
    assert response.status_code == 200
    data = response.json()
    assert "data" in data
    assert len(data["data"]) >= 1


def test_fraud_cases_endpoint(client: TestClient, analyst_token: str, db_session: Session):
    seed_test_data(db_session)
    response = client.get("/api/fraud-cases", headers={"Authorization": f"Bearer {analyst_token}"})
    assert response.status_code == 200
    data = response.json()
    assert len(data["data"]) >= 1
    assert data["data"][0]["risk_level"] == "HIGH"


def test_update_fraud_case_status_endpoint(client: TestClient, investigator_token: str, db_session: Session):
    seed_test_data(db_session)
    case = db_session.query(FraudCase).first()
    assert case is not None

    payload = {"investigation_status": "UNDER_REVIEW"}
    response = client.put(
        f"/api/fraud-cases/{case.case_id}/status",
        json=payload,
        headers={"Authorization": f"Bearer {investigator_token}"},
    )
    assert response.status_code == 200
    assert response.json()["investigation_status"] == "UNDER_REVIEW"


def test_add_case_note_endpoint(client: TestClient, investigator_token: str, db_session: Session):
    seed_test_data(db_session)
    case = db_session.query(FraudCase).first()
    assert case is not None

    payload = {"note": "Investigated item photos. Confirmed mismatched wireless headphones."}
    response = client.post(
        f"/api/fraud-cases/{case.case_id}/notes",
        json=payload,
        headers={"Authorization": f"Bearer {investigator_token}"},
    )
    assert response.status_code == 200
    assert response.json()["note"] == payload["note"]


def test_fraud_predict_endpoint(client: TestClient, analyst_token: str):
    payload = {
        "features": {
            "product_mismatch": 1,
            "price_difference_pct": 75.0,
            "days_to_return": 1,
            "customer_return_rate": 0.55,
            "prev_suspicious_count": 2,
            "refund_amount": 15000.0,
        }
    }
    response = client.post("/api/fraud/predict", json=payload, headers={"Authorization": f"Bearer {analyst_token}"})
    assert response.status_code == 200
    data = response.json()
    assert "rule_engine" in data
    assert data["rule_engine"]["score"] > 50
    assert "disclaimer" in data
