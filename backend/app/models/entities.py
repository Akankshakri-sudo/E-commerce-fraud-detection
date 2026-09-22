"""
SQLAlchemy 2.0 ORM models - single source of truth for the database schema.
The ETL pipeline, analytics jobs and the FastAPI backend all import from here.
"""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (JSON, CheckConstraint, Date, DateTime, Float, ForeignKey,
                        Index, Integer, String, Text, UniqueConstraint, func)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------- auth
class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20))  # ADMIN | ANALYST | INVESTIGATOR
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


# ---------------------------------------------------------------- core domain
class Customer(Base):
    __tablename__ = "customers"

    customer_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(128))
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    registration_date: Mapped[date] = mapped_column(Date)
    location: Mapped[str] = mapped_column(String(64), index=True)
    region: Mapped[str] = mapped_column(String(32), index=True)
    customer_segment: Mapped[str] = mapped_column(String(32), index=True)


class Product(Base):
    __tablename__ = "products"

    product_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    product_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    category: Mapped[str] = mapped_column(String(64), index=True)
    brand: Mapped[str] = mapped_column(String(64), index=True)
    price: Mapped[float] = mapped_column(Float)
    cost: Mapped[float] = mapped_column(Float)
    seller_id: Mapped[str] = mapped_column(String(16))


class Order(Base):
    __tablename__ = "orders"

    order_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    customer_id: Mapped[str] = mapped_column(String(16), ForeignKey("customers.customer_id"), index=True)
    order_date: Mapped[date] = mapped_column(Date, index=True)
    delivery_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    order_status: Mapped[str] = mapped_column(String(20), index=True)
    total_amount: Mapped[float] = mapped_column(Float)


class OrderItem(Base):
    __tablename__ = "order_items"

    order_item_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    order_id: Mapped[str] = mapped_column(String(16), ForeignKey("orders.order_id"), index=True)
    product_id: Mapped[str] = mapped_column(String(16), ForeignKey("products.product_id"), index=True)
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[float] = mapped_column(Float)

    __table_args__ = (CheckConstraint("quantity > 0", name="ck_items_qty_positive"),)


class Return(Base):
    __tablename__ = "returns"

    return_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    order_id: Mapped[str] = mapped_column(String(16), ForeignKey("orders.order_id"), index=True)
    customer_id: Mapped[str] = mapped_column(String(16), ForeignKey("customers.customer_id"), index=True)
    ordered_product_id: Mapped[str] = mapped_column(String(16), ForeignKey("products.product_id"), index=True)
    returned_product_id: Mapped[str] = mapped_column(String(16), ForeignKey("products.product_id"), index=True)
    return_date: Mapped[date] = mapped_column(Date, index=True)
    return_reason: Mapped[str] = mapped_column(String(128))
    refund_amount: Mapped[float] = mapped_column(Float)
    return_status: Mapped[str] = mapped_column(String(20), index=True)


class Payment(Base):
    __tablename__ = "payments"

    payment_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    order_id: Mapped[str] = mapped_column(String(16), ForeignKey("orders.order_id"), index=True)
    customer_id: Mapped[str] = mapped_column(String(16), ForeignKey("customers.customer_id"), index=True)
    # nullable: a cancelled Cash-on-Delivery order was never paid
    payment_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    payment_method: Mapped[str] = mapped_column(String(32), index=True)
    amount: Mapped[float] = mapped_column(Float)
    payment_status: Mapped[str] = mapped_column(String(20), index=True)


class Inventory(Base):
    __tablename__ = "inventory"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    warehouse_id: Mapped[str] = mapped_column(String(16), index=True)
    product_id: Mapped[str] = mapped_column(String(16), ForeignKey("products.product_id"), index=True)
    warehouse_city: Mapped[str] = mapped_column(String(64))
    stock_quantity: Mapped[int] = mapped_column(Integer, default=0)
    reorder_level: Mapped[int] = mapped_column(Integer, default=0)
    last_restock_date: Mapped[date | None] = mapped_column(Date, nullable=True)


# ---------------------------------------------------------------- fraud engine
class FraudCase(Base):
    """One case per flagged return. Scores are *risk indicators*, never
    confirmed fraud verdicts - see project methodology docs."""
    __tablename__ = "fraud_cases"

    case_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    return_id: Mapped[str] = mapped_column(String(16), ForeignKey("returns.return_id"),
                                           unique=True, index=True)
    order_id: Mapped[str] = mapped_column(String(16), ForeignKey("orders.order_id"), index=True)
    customer_id: Mapped[str] = mapped_column(String(16), ForeignKey("customers.customer_id"), index=True)
    risk_score: Mapped[int] = mapped_column(Integer, index=True)
    risk_level: Mapped[str] = mapped_column(String(10), index=True)  # LOW | MEDIUM | HIGH
    product_mismatch: Mapped[int] = mapped_column(Integer)           # 0/1
    price_difference: Mapped[float] = mapped_column(Float)
    price_difference_pct: Mapped[float] = mapped_column(Float)
    return_rate: Mapped[float] = mapped_column(Float)                # customer return rate at case time
    previous_suspicious_returns: Mapped[int] = mapped_column(Integer)
    risk_reasons: Mapped[list | None] = mapped_column(JSON, nullable=True)   # [{rule, points, reason}]
    engine_name: Mapped[str] = mapped_column(String(64), default="rule-based-risk-engine")
    engine_version: Mapped[str] = mapped_column(String(16), default="1.0.0")
    investigation_status: Mapped[str] = mapped_column(String(24), default="PENDING", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class InvestigationNote(Base):
    __tablename__ = "investigation_notes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[int] = mapped_column(Integer, ForeignKey("fraud_cases.case_id"), index=True)
    author_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    author_name: Mapped[str] = mapped_column(String(64), default="system")
    note: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


# ---------------------------------------------------------------- feature store
class CustomerFeature(Base):
    """Customer-level analytical features (section 10 of the project spec)."""
    __tablename__ = "customer_features"

    customer_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    total_orders: Mapped[int] = mapped_column(Integer)
    delivered_orders: Mapped[int] = mapped_column(Integer)
    total_returns: Mapped[int] = mapped_column(Integer)
    return_rate: Mapped[float] = mapped_column(Float)
    total_refund_amount: Mapped[float] = mapped_column(Float)
    average_order_value: Mapped[float] = mapped_column(Float)
    average_refund_value: Mapped[float] = mapped_column(Float)
    suspicious_return_count: Mapped[int] = mapped_column(Integer)
    product_mismatch_count: Mapped[int] = mapped_column(Integer)
    average_return_time: Mapped[float] = mapped_column(Float)
    high_value_return_count: Mapped[int] = mapped_column(Integer)
    account_age_days: Mapped[int] = mapped_column(Integer)
    risk_score: Mapped[int] = mapped_column(Integer, default=0)      # customer-level rollup
    risk_level: Mapped[str] = mapped_column(String(10), default="LOW")
    computed_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class ReturnFeature(Base):
    """Return-level (point-in-time) features used by the rule engine and ML."""
    __tablename__ = "return_features"

    return_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    order_id: Mapped[str] = mapped_column(String(16), ForeignKey("orders.order_id"), index=True)
    customer_id: Mapped[str] = mapped_column(String(16), ForeignKey("customers.customer_id"), index=True)
    order_value: Mapped[float] = mapped_column(Float)
    product_mismatch: Mapped[int] = mapped_column(Integer)
    ordered_product_price: Mapped[float] = mapped_column(Float)
    returned_product_price: Mapped[float] = mapped_column(Float)
    price_difference: Mapped[float] = mapped_column(Float)
    price_difference_pct: Mapped[float] = mapped_column(Float)
    days_to_return: Mapped[int] = mapped_column(Integer)
    refund_amount: Mapped[float] = mapped_column(Float)
    customer_return_rate: Mapped[float] = mapped_column(Float)        # point-in-time
    customer_prev_return_count: Mapped[int] = mapped_column(Integer)  # point-in-time
    prev_mismatch_count: Mapped[int] = mapped_column(Integer)         # point-in-time
    prev_suspicious_count: Mapped[int] = mapped_column(Integer)       # point-in-time (from engine)
    customer_account_age_days: Mapped[int] = mapped_column(Integer)
    customer_average_return_value: Mapped[float] = mapped_column(Float)
    category_return_rate: Mapped[float] = mapped_column(Float)        # category-level historical
    days_since_prev_return: Mapped[int | None] = mapped_column(Integer, nullable=True)
    computed_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


ALL_MODELS = [User, Customer, Product, Order, OrderItem, Return, Payment, Inventory,
              FraudCase, InvestigationNote, CustomerFeature, ReturnFeature]
