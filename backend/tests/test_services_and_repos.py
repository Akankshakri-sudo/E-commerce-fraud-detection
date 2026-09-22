"""Tests for backend repositories and service layer."""
from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from backend.app.models.entities import Customer, FraudCase, Order, Product, Return
from backend.app.repositories.repositories import DashboardRepository, ReturnRepository
from backend.app.services.services import DashboardService, ReturnService


def seed_sample_db(db: Session):
    c = Customer(
        customer_id="C9000",
        name="Sample Cust",
        email="sample@test.com",
        location="Delhi",
        region="North",
        customer_segment="Regular",
        registration_date=date(2023, 1, 1),
    )
    p1 = Product(
        product_id="P9001",
        product_name="Laptop",
        category="Electronics",
        brand="Dell",
        price=50000.0,
        cost=40000.0,
        seller_id="S1",
    )
    p2 = Product(
        product_id="P9002",
        product_name="Mouse",
        category="Electronics",
        brand="Logitech",
        price=500.0,
        cost=300.0,
        seller_id="S1",
    )
    o = Order(
        order_id="ORD9000",
        customer_id="C9000",
        order_date=date(2023, 6, 1),
        delivery_date=date(2023, 6, 5),
        order_status="DELIVERED",
        total_amount=50000.0,
    )
    r = Return(
        return_id="RET9000",
        order_id="ORD9000",
        customer_id="C9000",
        ordered_product_id="P9001",
        returned_product_id="P9002",
        return_date=date(2023, 6, 6),
        return_reason="Wrong Item",
        refund_amount=50000.0,
        return_status="APPROVED",
    )
    fc = FraudCase(
        return_id="RET9000",
        order_id="ORD9000",
        customer_id="C9000",
        risk_score=90,
        risk_level="HIGH",
        product_mismatch=1,
        price_difference=49500.0,
        price_difference_pct=99.0,
        return_rate=1.0,
        previous_suspicious_returns=0,
        investigation_status="PENDING",
    )
    db.add_all([c, p1, p2, o, r, fc])
    db.commit()


def test_dashboard_repository(db_session: Session):
    seed_sample_db(db_session)
    repo = DashboardRepository(db_session)
    counts = repo.base_counts()
    assert counts["total_orders"] == 1
    assert counts["total_returns"] == 1
    assert counts["product_mismatch_returns"] == 1

    flagged = repo.flagged_counts()
    assert flagged["potentially_suspicious_returns"] == 1
    assert flagged["high_risk_returns"] == 1


def test_return_repository_list(db_session: Session):
    seed_sample_db(db_session)
    repo = ReturnRepository(db_session)
    returns, total = repo.list(page=1, page_size=10)
    assert total == 1
    assert returns[0]["return_id"] == "RET9000"
    assert returns[0]["product_mismatch"] is True


def test_dashboard_service(db_session: Session):
    seed_sample_db(db_session)
    service = DashboardService(db_session)
    summary = service.get_summary()
    assert summary.total_orders == 1
    assert summary.total_returns == 1
    assert summary.return_rate_pct == 100.0
    assert summary.product_mismatch_returns == 1
    assert summary.product_mismatch_rate_pct == 100.0


def test_return_service(db_session: Session):
    seed_sample_db(db_session)
    service = ReturnService(db_session)
    items, total = service.list_returns(page=1, page_size=10)
    assert total == 1
    assert items[0].return_id == "RET9000"
