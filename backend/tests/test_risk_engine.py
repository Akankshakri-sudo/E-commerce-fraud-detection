"""Tests for the rule-based risk scoring engine."""
from __future__ import annotations

from backend.app.fraud.rules import evaluate_customer, evaluate_return, level_for_score


def test_level_for_score_boundaries():
    assert level_for_score(0) == "LOW"
    assert level_for_score(30) == "LOW"
    assert level_for_score(31) == "MEDIUM"
    assert level_for_score(60) == "MEDIUM"
    assert level_for_score(61) == "HIGH"
    assert level_for_score(100) == "HIGH"


def test_product_mismatch_scoring():
    features = {
        "product_mismatch": 1,
        "price_difference_pct": 0.0,
        "customer_return_rate": 0.1,
        "prev_suspicious_count": 0,
        "days_to_return": 10,
        "refund_amount": 1000.0,
        "ordered_product_price": 1000.0,
        "customer_account_age_days": 365,
    }
    result = evaluate_return(features)
    assert "product_mismatch" in result.triggered
    assert result.triggered["product_mismatch"] == 35
    assert result.score >= 35
    assert any("match" in r.lower() or "different" in r.lower() for r in result.reasons)


def test_large_price_difference_scoring():
    features = {
        "product_mismatch": 1,
        "price_difference_pct": 85.0,  # 85% price diff
        "customer_return_rate": 0.1,
        "prev_suspicious_count": 0,
        "days_to_return": 10,
        "refund_amount": 1000.0,
        "ordered_product_price": 12000.0,
        "customer_account_age_days": 365,
    }
    result = evaluate_return(features)
    assert result.triggered.get("product_mismatch") == 35
    assert result.triggered.get("large_price_difference") == 20
    assert result.score >= 55
    assert result.level in ("MEDIUM", "HIGH")


def test_high_risk_combination():
    features = {
        "product_mismatch": 1,            # +35
        "price_difference_pct": 80.0,     # +20
        "customer_return_rate": 0.65,     # +20
        "prev_suspicious_count": 3,       # +15
        "days_to_return": 1,              # +10
        "refund_amount": 25000.0,
        "ordered_product_price": 30000.0,
        "customer_account_age_days": 180,
    }
    result = evaluate_return(features)
    assert result.level == "HIGH"
    assert result.score >= 61
    assert len(result.reasons) >= 3


def test_customer_risk_evaluation():
    cf = {
        "return_rate": 0.70,
        "suspicious_return_count": 3,
        "product_mismatch_count": 4,
        "high_value_return_count": 2,
        "delivered_orders": 10,
        "account_age_days": 120,
    }
    result = evaluate_customer(cf)
    assert result.score > 30
    assert result.level in ("MEDIUM", "HIGH")
    assert len(result.reasons) >= 2
