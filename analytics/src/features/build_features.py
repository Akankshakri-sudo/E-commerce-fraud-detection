"""
Feature Engineering Pipeline (spec sections 10, 11)
===================================================
Builds the two feature stores used by the risk engine and the ML models:

  * customer_features  - cumulative per-customer behaviour (end of data window)
  * return_features    - per-return, POINT-IN-TIME features

Point-in-time discipline: for a given return, customer history features only
aggregate events STRICTLY BEFORE that return's date. This prevents target
leakage (a customer's later behaviour must not explain their earlier return)
and mirrors what a real scoring system could compute at decision time.

"Demand-side" suspicious history definition (leak-free, objective):
  a previous return counts as suspicious-history if it had a product mismatch
  OR its refund exceeded the price paid. This is what the rule engine's
  `previous_suspicious_returns` uses. In production this field would be fed by
  confirmed investigation outcomes instead.
"""
from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
HIGH_VALUE_PCTL = 0.95  # threshold for "high-value return" (95th pct of refunds)


def load_tables(engine) -> dict[str, pd.DataFrame]:
    tables = {}
    for t in ("customers", "orders", "order_items", "returns", "products"):
        tables[t] = pd.read_sql(f"SELECT * FROM {t}", engine)
    return tables


def build_return_features(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    customers, orders, items, returns, products = (
        tables["customers"], tables["orders"], tables["order_items"],
        tables["returns"], tables["products"])

    orders = orders.copy()
    orders["order_date"] = pd.to_datetime(orders["order_date"])
    orders["delivery_date"] = pd.to_datetime(orders["delivery_date"])
    returns = returns.copy()
    returns["return_date"] = pd.to_datetime(returns["return_date"])
    customers = customers.copy()
    customers["registration_date"] = pd.to_datetime(customers["registration_date"])

    order_value = orders.set_index("order_id")["total_amount"]
    delivery = orders.set_index("order_id")["delivery_date"]
    reg_date = customers.set_index("customer_id")["registration_date"]

    item_price = items.set_index("order_item_id")["unit_price"]
    # per (order, product) the price actually paid for the ordered item
    paid = (items.groupby(["order_id", "product_id"])["unit_price"].mean()
                 .rename("paid_price").reset_index())
    returned_price = (products.set_index("product_id")["price"]
                              .reindex(returns["returned_product_id"]).to_numpy())
    ordered_price = (returns.merge(paid, left_on=["order_id", "ordered_product_id"],
                                   right_on=["order_id", "product_id"], how="left")
                            ["paid_price"].to_numpy())
    # fallback: catalog price if item price lookup failed
    catalog = products.set_index("product_id")["price"]
    ordered_price = np.where(np.isnan(ordered_price),
                             catalog.reindex(returns["ordered_product_id"]).to_numpy(),
                             ordered_price)

    f = pd.DataFrame({
        "return_id": returns["return_id"].to_numpy(),
        "order_id": returns["order_id"].to_numpy(),
        "customer_id": returns["customer_id"].to_numpy(),
        "return_date": returns["return_date"].to_numpy(),
    })
    f["order_value"] = f["order_id"].map(order_value)
    f["product_mismatch"] = (returns["ordered_product_id"].to_numpy()
                             != returns["returned_product_id"].to_numpy()).astype(int)
    f["ordered_product_price"] = ordered_price
    f["returned_product_price"] = returned_price
    f["price_difference"] = f["ordered_product_price"] - f["returned_product_price"]
    f["price_difference_pct"] = np.where(
        f["ordered_product_price"] > 0,
        f["price_difference"] / f["ordered_product_price"] * 100, 0.0)
    f["refund_amount"] = returns["refund_amount"].to_numpy()

    deliv = f["order_id"].map(delivery)
    f["days_to_return"] = (f["return_date"] - deliv).dt.days
    # delivery unknown (never delivered) should not happen post-ETL; guard anyway
    f["days_to_return"] = f["days_to_return"].fillna(30).clip(lower=0)

    # ---------------- point-in-time customer history --------------------------
    ret = returns[["return_id", "customer_id", "return_date", "ordered_product_id",
                   "returned_product_id", "refund_amount"]].copy()
    ret = ret.merge(f[["return_id", "product_mismatch"]], on="return_id")
    ret["is_suspicious_hist"] = (
        (ret["product_mismatch"] == 1)
        | (ret["refund_amount"] > f.set_index("return_id")
           ["ordered_product_price"].reindex(ret["return_id"]).to_numpy())
    ).astype(int)
    ret = ret.sort_values(["customer_id", "return_date", "return_id"])

    ordcust = orders[["order_id", "customer_id", "order_date", "order_status"]].copy()
    ordcust = ordcust.sort_values(["customer_id", "order_date"])

    # cumulative counts BEFORE current event (shift within group)
    ret["cum_returns"] = ret.groupby("customer_id").cumcount()
    ret["cum_suspicious"] = (ret.groupby("customer_id")["is_suspicious_hist"]
                                .cumsum() - ret["is_suspicious_hist"])
    ret["cum_mismatch"] = (ret.groupby("customer_id")["product_mismatch"]
                              .cumsum() - ret["product_mismatch"])
    ret["cum_refund"] = (ret.groupby("customer_id")["refund_amount"]
                            .cumsum() - ret["refund_amount"])
    ret["prev_gap_days"] = ret.groupby("customer_id")["return_date"].diff().dt.days
    # exact point-in-time delivered-order count via searchsorted per customer
    deliv_sorted = (ordcust[ordcust["order_status"] == "DELIVERED"]
                    .groupby("customer_id")["order_date"].apply(list))
    def delivered_before(cid: str, ts) -> int:
        lst = deliv_sorted.get(cid, [])
        return int(np.searchsorted(np.array(lst, dtype="datetime64[ns]"),
                                   np.datetime64(pd.Timestamp(ts)), side="left"))
    f_cid = f["customer_id"].to_numpy()
    f_ts = pd.to_datetime(f["return_date"]).to_numpy()
    f["delivered_orders_before"] = [
        delivered_before(c, t) for c, t in zip(f_cid, f_ts)]

    hist = ret.set_index("return_id")
    f["customer_prev_return_count"] = f["return_id"].map(hist["cum_returns"]).fillna(0)
    f["prev_suspicious_count"] = f["return_id"].map(hist["cum_suspicious"]).fillna(0).astype(int)
    f["prev_mismatch_count"] = f["return_id"].map(hist["cum_mismatch"]).fillna(0).astype(int)
    prev_refund_sum = f["return_id"].map(hist["cum_refund"]).fillna(0.0)
    prev_cnt = f["customer_prev_return_count"].replace(0, np.nan)
    f["customer_average_return_value"] = (prev_refund_sum / prev_cnt).fillna(0.0)
    f["customer_return_rate"] = (f["customer_prev_return_count"]
                                 / f["delivered_orders_before"].replace(0, np.nan)).fillna(0.0).clip(0, 1.0)

    f["customer_account_age_days"] = (
        f["return_date"] - f["customer_id"].map(reg_date)).dt.days.clip(lower=0)

    # category-level historical return rate (point-in-time, item grain)
    cat_of = products.set_index("product_id")["category"]
    ret_cat = ret["ordered_product_id"].map(cat_of)
    ret2 = pd.DataFrame({
        "return_date": pd.to_datetime(ret["return_date"]),
        "category": ret_cat,
    })
    items_cat = items.copy()
    items_cat["category"] = items_cat["product_id"].map(cat_of)
    items_cat = items_cat.merge(
        orders[["order_id", "order_date", "order_status"]], on="order_id")
    deliv_items = (items_cat[items_cat["order_status"] == "DELIVERED"]
                   [["category", "order_date"]])
    daily_ret = ret2.groupby(["category", pd.Grouper(key="return_date", freq="D")]).size()
    daily_del = deliv_items.groupby(["category", pd.Grouper(key="order_date", freq="D")]).size()
    cum_ret = daily_ret.groupby(level=0).cumsum()
    cum_del = daily_del.groupby(level=0).cumsum()
    cat_rr = (cum_ret / cum_del.replace(0, np.nan)).rename("cat_rr")
    key = pd.MultiIndex.from_arrays([ret_cat,
                                     pd.to_datetime(ret["return_date"]).dt.floor("D")])
    f["category_return_rate"] = cat_rr.reindex(key, method="ffill").fillna(0.05).to_numpy()

    f["days_since_prev_return"] = (f["return_id"]
                                   .map(ret.set_index("return_id")["prev_gap_days"])
                                   .fillna(90).clip(0, 365).astype(int))

    keep = ["return_id", "order_id", "customer_id", "return_date", "order_value",
            "product_mismatch", "ordered_product_price", "returned_product_price",
            "price_difference", "price_difference_pct", "days_to_return",
            "refund_amount", "customer_return_rate", "customer_prev_return_count",
            "prev_mismatch_count", "prev_suspicious_count",
            "customer_account_age_days", "customer_average_return_value",
            "category_return_rate", "days_since_prev_return"]
    return f[keep]


def build_customer_features(tables: dict[str, pd.DataFrame],
                            return_features: pd.DataFrame,
                            engine) -> pd.DataFrame:
    """Cumulative customer features (spec section 10) + risk rollup."""
    customers, orders = tables["customers"], tables["orders"]
    returns = tables["returns"]

    cf = pd.DataFrame({"customer_id": customers["customer_id"]})
    agg_orders = orders.groupby("customer_id").agg(
        total_orders=("order_id", "count"),
        average_order_value=("total_amount", "mean"))
    delivered = (orders[orders["order_status"] == "DELIVERED"]
                 .groupby("customer_id").size().rename("delivered_orders"))
    agg_ret = returns.groupby("customer_id").agg(
        total_returns=("return_id", "count"),
        total_refund_amount=("refund_amount", "sum"),
        average_refund_value=("refund_amount", "mean"))
    ret_time = returns.copy()
    deliv_map = orders.set_index("order_id")["delivery_date"]
    ret_time["delivery_date"] = ret_time["order_id"].map(deliv_map)
    ret_time["days_to_return"] = ((pd.to_datetime(ret_time["return_date"])
                                   - pd.to_datetime(ret_time["delivery_date"])).dt.days)
    avg_rt = ret_time.groupby("customer_id")["days_to_return"].mean().rename("average_return_time")

    feat = return_features.groupby("customer_id").agg(
        product_mismatch_count=("product_mismatch", "sum"))
    # suspicious-history snapshot as of each customer's most recent return
    susp = return_features.sort_values("return_date").groupby("customer_id").tail(1)
    susp = susp.set_index("customer_id")[["prev_suspicious_count", "prev_mismatch_count"]]
    hv_threshold = (return_features.loc[return_features["refund_amount"] > 0,
                                        "refund_amount"].quantile(HIGH_VALUE_PCTL))
    hv = (return_features[return_features["refund_amount"] >= hv_threshold]
          .groupby("customer_id").size().rename("high_value_return_count"))

    cf = (cf.merge(agg_orders, on="customer_id", how="left")
            .merge(delivered, on="customer_id", how="left")
            .merge(agg_ret, on="customer_id", how="left")
            .merge(avg_rt, on="customer_id", how="left")
            .merge(feat, on="customer_id", how="left")
            .merge(susp, on="customer_id", how="left")
            .merge(hv, on="customer_id", how="left"))
    for c in ("total_orders", "delivered_orders", "total_returns",
              "product_mismatch_count", "high_value_return_count",
              "prev_suspicious_count", "prev_mismatch_count"):
        cf[c] = cf[c].fillna(0).astype(int)
    cf["suspicious_return_count"] = cf["prev_suspicious_count"]
    cf["product_mismatch_count"] = cf["prev_mismatch_count"]
    cf["return_rate"] = (cf["total_returns"] / cf["delivered_orders"].replace(0, np.nan)).fillna(0.0)
    cf["average_order_value"] = cf["average_order_value"].fillna(0.0)
    cf["average_refund_value"] = cf["average_refund_value"].fillna(0.0)
    cf["total_refund_amount"] = cf["total_refund_amount"].fillna(0.0)
    cf["average_return_time"] = cf["average_return_time"].fillna(0.0).round(1)
    end_ts = pd.Timestamp("2026-08-31")
    cf["account_age_days"] = ((end_ts - pd.to_datetime(
        customers.set_index("customer_id")["registration_date"])).dt.days).clip(lower=0).to_numpy()
    cf = cf[["customer_id", "total_orders", "delivered_orders", "total_returns",
             "return_rate", "total_refund_amount", "average_order_value",
             "average_refund_value", "suspicious_return_count",
             "product_mismatch_count", "average_return_time",
             "high_value_return_count", "account_age_days"]]
    return cf


def persist(engine, return_features: pd.DataFrame, customer_features: pd.DataFrame) -> None:
    rf = return_features.copy()
    rf["computed_at"] = pd.Timestamp.now()
    cf = customer_features.copy()
    cf["computed_at"] = pd.Timestamp.now()
    rf.to_sql("return_features", engine, if_exists="replace", index=False,
              chunksize=10_000)
    cf.to_sql("customer_features", engine, if_exists="replace", index=False,
              chunksize=10_000)
    # add primary keys (to_sql created plain tables)
    with engine.begin() as conn:
        if engine.dialect.name == "sqlite":
            conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_rf ON return_features(return_id)"))
            conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_cf ON customer_features(customer_id)"))
        else:
            conn.execute(text("ALTER TABLE return_features ADD PRIMARY KEY (return_id)"))
            conn.execute(text("ALTER TABLE customer_features ADD PRIMARY KEY (customer_id)"))


def main() -> None:
    engine = create_engine(os.environ.get(
        "DATABASE_URL", "sqlite:///" + os.path.join(ROOT, "data", "processed", "fraud_platform.db")))
    print("[features] loading tables ...", flush=True)
    tables = load_tables(engine)
    print("[features] building return-level (point-in-time) features ...", flush=True)
    rf = build_return_features(tables)
    print(f"[features]   {len(rf):,} return features", flush=True)
    print("[features] building customer-level features ...", flush=True)
    cf = build_customer_features(tables, rf, engine)
    print(f"[features]   {len(cf):,} customer features", flush=True)
    persist(engine, rf, cf)
    rf.to_csv(os.path.join(ROOT, "data", "processed", "return_features.csv"), index=False)
    cf.to_csv(os.path.join(ROOT, "data", "processed", "customer_features.csv"), index=False)
    print("[features] saved to database + data/processed/*.csv", flush=True)


if __name__ == "__main__":
    main()
