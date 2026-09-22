"""Repository layer: every database read/write used by the services.

Queries are written with SQLAlchemy Core against the ORM table metadata so
they run identically on PostgreSQL and SQLite. The few dialect-specific date
computations are centralised in `days_between_sql`.
"""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Select, and_, asc, case, delete, desc, func, literal, or_, select, update
from sqlalchemy.orm import Session, aliased

from backend.app.models import (Customer, CustomerFeature, FraudCase, InvestigationNote,
                                Order, OrderItem, Product, Return, ReturnFeature, User)

FLAG_LEVELS = ("MEDIUM", "HIGH")
PAGE_DEFAULT = 25
PAGE_MAX = 200


def days_between_sql(later, earlier):
    """Dialect-safe integer day difference (later - earlier)."""
    from sqlalchemy import text
    bind = later.table.bind if hasattr(later, "table") else None
    # compiled at query time; decide on the engine dialect via the session
    return case(
        # placeholder replaced by dialect-specific helper below
    ) if False else _DaysBetween(later, earlier)


class _DaysBetween:
    """Lazily compiled date difference that adapts to the active dialect."""

    def __init__(self, later, earlier):
        self.later, self.earlier = later, earlier

    def compile(self, dialect_name: str):
        if dialect_name == "sqlite":
            from sqlalchemy import cast, Integer, func
            return cast(func.julianday(self.later) - func.julianday(self.earlier), Integer)
        from sqlalchemy import func
        return func.date_diff(self.later, self.earlier)  # Postgres: date - date = int


def _days(later, earlier, db: Session):
    expr = _DaysBetween(later, earlier)
    name = db.get_bind().dialect.name
    if name == "sqlite":
        from sqlalchemy import cast, Integer, func
        return cast(func.julianday(later) - func.julianday(earlier), Integer)
    from sqlalchemy import func
    return func.cast(func.date_part("day", later - earlier), Integer) \
        if name == "postgresql" else (later - earlier)


# ===========================================================================
# Dashboard
# ===========================================================================
class DashboardRepository:
    def __init__(self, db: Session):
        self.db = db

    def base_counts(self) -> dict:
        delivered = select(func.count()).select_from(Order).where(
            Order.order_status == "DELIVERED")
        orders = select(func.count()).select_from(Order)
        returns = select(func.count()).select_from(Return)
        mismatch = select(func.count()).select_from(Return).where(
            Return.ordered_product_id != Return.returned_product_id)
        avg_refund = select(func.coalesce(func.avg(Return.refund_amount), 0.0)).where(
            Return.refund_amount > 0)
        customers = select(func.count()).select_from(Customer)
        avg_order = select(func.coalesce(func.avg(Order.total_amount), 0.0)).where(
            Order.order_status == "DELIVERED")
        approved_refunds = select(func.coalesce(func.sum(Return.refund_amount), 0.0)).where(
            Return.return_status == "APPROVED")
        q = lambda s: self.db.execute(s).scalar() or 0  # noqa: E731
        return {
            "total_orders": q(orders), "delivered_orders": q(delivered),
            "total_returns": q(returns), "product_mismatch_returns": q(mismatch),
            "average_return_value": float(q(avg_refund)),
            "total_customers": q(customers),
            "average_order_value": float(q(avg_order)),
            "total_refunds_approved": float(q(approved_refunds)),
        }

    def flagged_counts(self) -> dict:
        flagged = (select(func.count(), func.sum(case((FraudCase.risk_level == "HIGH", 1), else_=0)))
                   .where(FraudCase.risk_level.in_(FLAG_LEVELS)))
        exposure = (select(func.coalesce(func.sum(Return.refund_amount), 0.0))
                    .select_from(FraudCase)
                    .join(Return, Return.return_id == FraudCase.return_id)
                    .where(FraudCase.risk_level.in_(FLAG_LEVELS),
                           Return.return_status == "APPROVED"))
        n_flagged = self.db.execute(flagged).one()
        return {
            "potentially_suspicious_returns": int(n_flagged[0] or 0),
            "high_risk_returns": int(n_flagged[1] or 0),
            "potentially_suspicious_refund_exposure": float(self.db.execute(exposure).scalar() or 0),
        }

    def monthly_trend(self) -> list[dict]:
        month_ret = func.strftime("%Y-%m", Return.return_date) \
            if self.db.get_bind().dialect.name == "sqlite" \
            else func.to_char(Return.return_date, "YYYY-MM")
        rows = (self.db.execute(
            select(month_ret.label("period"),
                   func.count().label("returns_count"),
                   func.sum(case((Return.ordered_product_id != Return.returned_product_id,
                                  1), else_=0)).label("mismatch_count"))
            .group_by("period").order_by(asc("period"))).all())
        flagged_month = month_ret
        susp = dict(self.db.execute(
            select(flagged_month, func.count())
            .select_from(FraudCase).join(Return, Return.return_id == FraudCase.return_id)
            .where(FraudCase.risk_level.in_(FLAG_LEVELS))
            .group_by(flagged_month)).all())
        out = []
        for period, cnt, mism in rows:
            out.append({"period": period, "returns_count": int(cnt),
                        "mismatch_count": int(mism or 0),
                        "suspicious_count": int(susp.get(period, 0))})
        return out

    def category_breakdown(self) -> list[dict]:
        # returns and mismatches per category of the ORDERED product
        ret_by_cat = (select(Product.category.label("label"),
                             func.count().label("returns_count"),
                             func.sum(case((Return.ordered_product_id != Return.returned_product_id,
                                            1), else_=0)).label("mismatch_count"),
                             func.coalesce(func.sum(Return.refund_amount), 0.0).label("refund_amount"))
                      .select_from(Return)
                      .join(Product, Product.product_id == Return.ordered_product_id)
                      .group_by(Product.category))
        # delivered items per category for a fair return rate
        items_by_cat = (select(Product.category.label("label"),
                               func.count().label("items"))
                        .select_from(OrderItem)
                        .join(Order, Order.order_id == OrderItem.order_id)
                        .join(Product, Product.product_id == OrderItem.product_id)
                        .where(Order.order_status == "DELIVERED")
                        .group_by(Product.category))
        ret = {r.label: r for r in self.db.execute(ret_by_cat).all()}
        items = {r.label: int(r.items) for r in self.db.execute(items_by_cat).all()}
        out = []
        for label, r in ret.items():
            delivered_items = items.get(label, 0)
            out.append({
                "label": label, "returns_count": int(r.returns_count),
                "mismatch_count": int(r.mismatch_count or 0),
                "refund_amount": float(r.refund_amount or 0),
                "return_rate_pct": round(float(r.returns_count) / delivered_items * 100, 2)
                if delivered_items else None})
        return sorted(out, key=lambda d: -(d["returns_count"]))

    def region_breakdown(self) -> list[dict]:
        ret_by_region = (select(Customer.region.label("label"),
                                func.count().label("returns_count"))
                         .select_from(Return).join(Customer, Customer.customer_id == Return.customer_id)
                         .group_by(Customer.region))
        del_by_region = (select(Customer.region.label("label"), func.count().label("orders"))
                         .select_from(Order).join(Customer, Customer.customer_id == Order.customer_id)
                         .where(Order.order_status == "DELIVERED")
                         .group_by(Customer.region))
        ret = {r.label: int(r.returns_count) for r in self.db.execute(ret_by_region).all()}
        dele = {r.label: int(r.orders) for r in self.db.execute(del_by_region).all()}
        return [{"label": k, "returns_count": v, "return_rate_pct":
                 round(v / dele[k] * 100, 2) if dele.get(k) else None,
                 "refund_amount": 0.0, "mismatch_count": 0}
                for k, v in sorted(ret.items(), key=lambda kv: -kv[1])]


# ===========================================================================
# Returns
# ===========================================================================
class ReturnRepository:
    def __init__(self, db: Session):
        self.db = db

    def list(self, *, page: int = 1, page_size: int = PAGE_DEFAULT,
             risk_level: str | None = None, category: str | None = None,
             mismatch: bool | None = None, status_filter: str | None = None,
             search: str | None = None, date_from: date | None = None,
             date_to: date | None = None, flagged_only: bool = False) -> tuple[list[dict], int]:
        F = FraudCase
        po, pr = aliased(Product, name="po"), aliased(Product, name="pr")
        q = (select(Return, F.risk_score, F.risk_level, F.price_difference,
                    F.product_mismatch,
                    po.product_name.label("ordered_name"),
                    pr.product_name.label("returned_name"),
                    po.category.label("category"))
             .join(Order, Order.order_id == Return.order_id)
             .join(po, po.product_id == Return.ordered_product_id)
             .join(pr, pr.product_id == Return.returned_product_id)
             .outerjoin(F, F.return_id == Return.return_id))
        q = q.set_label_style(None)
        if mismatch is not None:
            q = q.where((Return.ordered_product_id != Return.returned_product_id)
                        if mismatch else (Return.ordered_product_id == Return.returned_product_id))
        if category:
            q = q.where(po.category == category)
        if status_filter:
            q = q.where(Return.return_status == status_filter.upper())
        if date_from:
            q = q.where(Return.return_date >= date_from)
        if date_to:
            q = q.where(Return.return_date <= date_to)
        if flagged_only:
            q = q.where(F.risk_level.in_(FLAG_LEVELS))
        if risk_level:
            q = q.where(F.risk_level == risk_level.upper())
        if search:
            like = f"%{search.lower()}%"
            q = q.where(or_(func.lower(Return.return_id).like(like),
                            func.lower(Return.order_id).like(like),
                            func.lower(Return.customer_id).like(like),
                            func.lower(po.product_name).like(like)))
        count = self.db.execute(select(func.count()).select_from(q.subquery())).scalar() or 0
        rows = (self.db.execute(q.order_by(desc(F.risk_score), desc(Return.return_date))
                                .offset((page - 1) * page_size).limit(page_size)).all())
        out = [{
            "return_id": r.Return.return_id, "order_id": r.Return.order_id,
            "customer_id": r.Return.customer_id,
            "ordered_product_id": r.Return.ordered_product_id,
            "returned_product_id": r.Return.returned_product_id,
            "return_date": r.Return.return_date, "return_reason": r.Return.return_reason,
            "refund_amount": r.Return.refund_amount, "return_status": r.Return.return_status,
            "risk_score": r.risk_score, "risk_level": r.risk_level,
            "price_difference": r.price_difference,
            "product_mismatch": bool(r.product_mismatch),
            "ordered_product_name": r.ordered_name, "returned_product_name": r.returned_name,
            "category": r.category,
            "days_to_return": None,
        } for r in rows]
        return out, int(count)

    def get(self, return_id: str) -> dict | None:
        F = FraudCase
        po, pr = aliased(Product, name="po"), aliased(Product, name="pr")
        q = (select(Return, F.risk_score, F.risk_level, F.price_difference,
                    F.price_difference_pct, F.risk_reasons, F.investigation_status,
                    F.case_id,
                    Order.order_date, Order.order_status, Order.total_amount,
                    po.product_name.label("ordered_name"), po.price.label("ordered_price"),
                    po.category.label("category"), po.brand.label("brand"),
                    pr.product_name.label("returned_name"), pr.price.label("returned_price"),
                    Customer.name.label("customer_name"), Customer.location, Customer.region)
             .join(Order, Order.order_id == Return.order_id)
             .join(po, po.product_id == Return.ordered_product_id)
             .join(pr, pr.product_id == Return.returned_product_id)
             .join(Customer, Customer.customer_id == Return.customer_id)
             .outerjoin(F, F.return_id == Return.return_id)
             .where(Return.return_id == return_id))
        r = self.db.execute(q).first()
        if r is None:
            return None
        d = {
            "return_id": r.Return.return_id, "order_id": r.Return.order_id,
            "customer_id": r.Return.customer_id,
            "ordered_product_id": r.Return.ordered_product_id,
            "returned_product_id": r.Return.returned_product_id,
            "return_date": r.Return.return_date, "return_reason": r.Return.return_reason,
            "refund_amount": r.Return.refund_amount, "return_status": r.Return.return_status,
            "risk_score": r.risk_score, "risk_level": r.risk_level,
            "price_difference": r.price_difference,
            "price_difference_pct": r.price_difference_pct,
            "risk_reasons": r.risk_reasons, "investigation_status": r.investigation_status,
            "case_id": r.case_id,
            "order_date": r.order_date, "order_status": r.order_status,
            "order_total": r.total_amount,
            "ordered_product_name": r.ordered_name, "ordered_product_price": r.ordered_price,
            "returned_product_name": r.returned_name, "returned_product_price": r.returned_price,
            "category": r.category, "brand": r.brand,
            "customer_name": r.customer_name, "location": r.location, "region": r.region,
        }
        feat = self.db.execute(select(ReturnFeature)
                               .where(ReturnFeature.return_id == return_id)).scalar_one_or_none()
        if feat:
            for k in ("days_to_return", "customer_return_rate", "customer_account_age_days",
                      "prev_suspicious_count", "order_value"):
                d[k] = getattr(feat, k, None)
        return d

    def timing_buckets(self) -> list[dict]:
        rows = self.db.execute(
            select(Return, Order.delivery_date)).all()
        buckets = {"0-2 days": 0, "3-7 days": 0, "8-14 days": 0, "15+ days": 0}
        for ret, delivery in rows:
            if delivery is None:
                continue
            days = (ret.return_date - delivery).days
            key = ("0-2 days" if days <= 2 else "3-7 days" if days <= 7
                   else "8-14 days" if days <= 14 else "15+ days")
            buckets[key] += 1
        return [{"label": k, "returns_count": v} for k, v in buckets.items()]


# ===========================================================================
# Customers
# ===========================================================================
class CustomerRepository:
    def __init__(self, db: Session):
        self.db = db

    def list(self, *, page: int = 1, page_size: int = PAGE_DEFAULT,
             risk_level: str | None = None, search: str | None = None,
             region: str | None = None, segment: str | None = None,
             min_risk_score: int | None = None) -> tuple[list[dict], int]:
        q = (select(Customer, CustomerFeature)
             .outerjoin(CustomerFeature, CustomerFeature.customer_id == Customer.customer_id))
        if risk_level:
            q = q.where(CustomerFeature.risk_level == risk_level.upper())
        if min_risk_score is not None:
            q = q.where(CustomerFeature.risk_score >= min_risk_score)
        if region:
            q = q.where(Customer.region == region)
        if segment:
            q = q.where(Customer.customer_segment == segment)
        if search:
            like = f"%{search.lower()}%"
            q = q.where(or_(func.lower(Customer.customer_id).like(like),
                            func.lower(Customer.name).like(like),
                            func.lower(func.coalesce(Customer.email, "")).like(like)))
        count = self.db.execute(select(func.count()).select_from(q.subquery())).scalar() or 0
        rows = (self.db.execute(q.order_by(desc(func.coalesce(CustomerFeature.risk_score, 0)),
                                        asc(Customer.customer_id))
                                .offset((page - 1) * page_size).limit(page_size)).all())
        out = []
        for cust, feat in rows:
            out.append({
                "customer_id": cust.customer_id, "name": cust.name, "email": cust.email,
                "location": cust.location, "region": cust.region,
                "customer_segment": cust.customer_segment,
                "total_orders": getattr(feat, "total_orders", 0) or 0,
                "delivered_orders": getattr(feat, "delivered_orders", 0) or 0,
                "total_returns": getattr(feat, "total_returns", 0) or 0,
                "return_rate": getattr(feat, "return_rate", 0.0) or 0.0,
                "total_refund_amount": getattr(feat, "total_refund_amount", 0.0) or 0.0,
                "suspicious_return_count": getattr(feat, "suspicious_return_count", 0) or 0,
                "product_mismatch_count": getattr(feat, "product_mismatch_count", 0) or 0,
                "risk_score": getattr(feat, "risk_score", 0) or 0,
                "risk_level": getattr(feat, "risk_level", "LOW") or "LOW",
            })
        return out, int(count)

    def get(self, customer_id: str) -> dict | None:
        cust = self.db.get(Customer, customer_id)
        if cust is None:
            return None
        feat = self.db.get(CustomerFeature, customer_id)
        returns = self.db.execute(
            select(Return, FraudCase.risk_score, FraudCase.risk_level)
            .outerjoin(FraudCase, FraudCase.return_id == Return.return_id)
            .where(Return.customer_id == customer_id)
            .order_by(desc(Return.return_date)).limit(25)).all()
        orders_stats = self.db.execute(
            select(func.count().label("n"),
                   func.coalesce(func.sum(Order.total_amount), 0.0))
            .where(Order.customer_id == customer_id)).one()
        risk_reasons = None
        if feat and feat.risk_score and feat.risk_score > 0:
            from backend.app.fraud.rules import evaluate_customer
            r = evaluate_customer({
                "return_rate": feat.return_rate or 0.0,
                "suspicious_return_count": feat.suspicious_return_count or 0,
                "product_mismatch_count": feat.product_mismatch_count or 0,
                "high_value_return_count": feat.high_value_return_count or 0,
                "delivered_orders": feat.delivered_orders or 0,
                "account_age_days": feat.account_age_days or 0,
            })
            risk_reasons = r.reasons
        return {
            "customer": cust,
            "features": {
                "total_orders": int(orders_stats.n or 0),
                "lifetime_order_value": float(orders_stats[1] or 0),
                **({c: getattr(feat, c, None) for c in (
                    "total_orders", "delivered_orders", "total_returns", "return_rate",
                    "total_refund_amount", "average_order_value", "average_refund_value",
                    "suspicious_return_count", "product_mismatch_count",
                    "average_return_time", "high_value_return_count", "account_age_days")}
                   if feat else {}),
            },
            "risk_score": getattr(feat, "risk_score", 0) or 0,
            "risk_level": getattr(feat, "risk_level", "LOW") or "LOW",
            "risk_reasons": risk_reasons,
            "recent_returns": [{
                "return_id": r.Return.return_id, "order_id": r.Return.order_id,
                "return_date": r.Return.return_date, "refund_amount": r.Return.refund_amount,
                "return_reason": r.Return.return_reason,
                "product_mismatch": r.Return.ordered_product_id != r.Return.returned_product_id,
                "risk_score": r.risk_score, "risk_level": r.risk_level,
            } for r in returns],
        }


# ===========================================================================
# Fraud cases
# ===========================================================================
class FraudCaseRepository:
    def __init__(self, db: Session):
        self.db = db

    def list(self, *, page: int = 1, page_size: int = PAGE_DEFAULT,
             risk_level: str | None = None, status_filter: str | None = None,
             search: str | None = None) -> tuple[list[FraudCase], int]:
        q = select(FraudCase)
        if risk_level:
            q = q.where(FraudCase.risk_level == risk_level.upper())
        if status_filter:
            q = q.where(FraudCase.investigation_status == status_filter.upper())
        if search:
            like = f"%{search.lower()}%"
            q = q.where(or_(func.lower(FraudCase.return_id).like(like),
                            func.lower(FraudCase.order_id).like(like),
                            func.lower(FraudCase.customer_id).like(like)))
        count = self.db.execute(select(func.count()).select_from(q.subquery())).scalar() or 0
        rows = (self.db.execute(q.order_by(desc(FraudCase.risk_score),
                                           desc(FraudCase.created_at))
                                .offset((page - 1) * page_size).limit(page_size)).scalars().all())
        return list(rows), int(count)

    def get(self, case_id: int) -> FraudCase | None:
        return self.db.get(FraudCase, case_id)

    def set_status(self, case_id: int, new_status: str) -> FraudCase | None:
        case_ = self.db.get(FraudCase, case_id)
        if case_ is None:
            return None
        case_.investigation_status = new_status
        self.db.commit()
        return case_

    def add_note(self, case_id: int, note: str, author: User) -> InvestigationNote:
        obj = InvestigationNote(case_id=case_id, author_id=author.id,
                                author_name=author.username, note=note)
        self.db.add(obj)
        self.db.commit()
        return obj

    def notes(self, case_id: int) -> list[InvestigationNote]:
        return list(self.db.execute(
            select(InvestigationNote).where(InvestigationNote.case_id == case_id)
            .order_by(asc(InvestigationNote.created_at))).scalars().all())

    def status_counts(self) -> dict:
        rows = self.db.execute(select(FraudCase.investigation_status, func.count())
                               .group_by(FraudCase.investigation_status)).all()
        return {k: int(v) for k, v in rows}


# ===========================================================================
# Products
# ===========================================================================
class ProductRepository:
    def __init__(self, db: Session):
        self.db = db

    def top_returned(self, *, page: int = 1, page_size: int = PAGE_DEFAULT,
                     category: str | None = None) -> tuple[list[dict], int]:
        q = (select(Product, func.count().label("returns_count"),
                    func.sum(case((Return.ordered_product_id != Return.returned_product_id,
                                   1), else_=0)).label("mismatch_count"),
                    func.coalesce(func.sum(Return.refund_amount), 0.0).label("total_refund"),
                    func.coalesce(func.avg(Return.refund_amount), 0.0).label("avg_refund"))
             .select_from(Return).join(Product, Product.product_id == Return.ordered_product_id)
             .group_by(Product.product_id))
        if category:
            q = q.where(Product.category == category)
        count = self.db.execute(
            select(func.count()).select_from(q.subquery())).scalar() or 0
        rows = self.db.execute(q.order_by(desc("returns_count"))
                               .offset((page - 1) * page_size).limit(page_size)).all()
        out = [{"product_id": r.Product.product_id, "product_name": r.Product.product_name,
                "category": r.Product.category, "brand": r.Product.brand,
                "returns_count": int(r.returns_count),
                "mismatch_count": int(r.mismatch_count or 0),
                "total_refund": float(r.total_refund or 0),
                "avg_refund": float(r.avg_refund or 0)} for r in rows]
        return out, int(count)

    def brand_stats(self) -> list[dict]:
        rows = self.db.execute(
            select(Product.brand, Product.category,
                   func.count().label("returns_count"),
                   func.sum(case((Return.ordered_product_id != Return.returned_product_id,
                                  1), else_=0)).label("mismatch_count"))
            .select_from(Return).join(Product, Product.product_id == Return.ordered_product_id)
            .group_by(Product.brand, Product.category)
            .order_by(desc("returns_count")).limit(20)).all()
        return [{"brand": r.brand, "category": r.category,
                 "returns_count": int(r.returns_count),
                 "mismatch_count": int(r.mismatch_count or 0)} for r in rows]
