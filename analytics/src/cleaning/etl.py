"""
ETL Pipeline: raw CSV -> validate -> clean -> validate FKs -> PostgreSQL/SQLite
==============================================================================
Design principles (per project spec, Module 1 / Data Quality section):

  * Nothing is removed silently. Every cleaning action is counted and reported.
  * Rows that fail validation are QUARANTINED to data/processed/quarantine/
    with the failure reason, and excluded from the load.
  * Foreign-key violations are validated against the *cleaned* parent tables,
    so invalid rows cascade (an invalid product invalidates its order_items).
  * A full data-quality report (JSON + Markdown) is produced per run.

Tables: customers, products, orders, order_items, returns, payments, inventory
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import datetime

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.types import DATE, DATETIME, FLOAT, INTEGER, TEXT, VARCHAR

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
RAW = os.path.join(ROOT, "data", "raw")
QUARANTINE = os.path.join(ROOT, "data", "processed", "quarantine")
REPORTS = os.path.join(ROOT, "reports")

INT_COLS = {"quantity", "stock_quantity", "reorder_level"}
FLOAT_COLS = {"price", "cost", "unit_price", "total_amount", "amount",
              "refund_amount"}
DATE_COLS = {"order_date", "delivery_date", "return_date", "payment_date",
             "registration_date", "last_restock_date"}
STR_COLS = {"customer_id", "name", "email", "location", "region",
            "customer_segment", "product_id", "product_name", "category",
            "brand", "seller_id", "order_id", "order_status", "order_item_id",
            "return_id", "ordered_product_id", "returned_product_id",
            "return_reason", "return_status", "payment_id", "payment_date",
            "payment_method", "payment_status", "warehouse_id",
            "warehouse_city"}

UPPER_COLS = {"order_status", "return_status", "payment_status",
              "customer_segment"}
STRIP_COLS = {"name", "product_name", "category", "brand", "location", "region",
              "return_reason", "email"}


@dataclass
class TableQuality:
    """Accumulates the data-quality story of one table."""
    name: str
    total_records: int = 0
    missing_values: dict = field(default_factory=dict)
    duplicate_records: int = 0
    invalid_records: int = 0
    valid_records: int = 0
    cleaning_actions: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "table": self.name,
            "total_records": self.total_records,
            "missing_values": self.missing_values,
            "duplicate_records": self.duplicate_records,
            "invalid_records": self.invalid_records,
            "valid_records": self.valid_records,
            "cleaning_actions": self.cleaning_actions,
        }


def _coerce_types(df: pd.DataFrame, q: TableQuality, table: str) -> pd.DataFrame:
    """Type coercion + invalid-value detection. Returns cleaned df."""
    actions = []
    for col in df.columns:
        base = col
        if base in DATE_COLS:
            original = df[col].copy()
            df[col] = pd.to_datetime(df[col], errors="coerce").dt.date
            bad = df[col].isna() & original.notna()
            if bad.any():
                q.invalid_records += int(bad.sum())
                q.cleaning_actions.append(
                    f"{int(bad.sum())} rows failed {col} date parsing (unparseable/invalid dates)")
        elif base in INT_COLS:
            df[col] = pd.to_numeric(df[col], errors="coerce")
            bad = df[col].isna()
            if bad.any():
                q.invalid_records += int(bad.sum())
            df[col] = df[col].astype("Int64")
        elif base in FLOAT_COLS:
            df[col] = pd.to_numeric(df[col], errors="coerce")
            bad = df[col].isna()
            if bad.any():
                q.invalid_records += int(bad.sum())
        elif base in STR_COLS:
            df[col] = df[col].astype("string")
            df[col] = df[col].str.strip()
            if base in UPPER_COLS:
                df[col] = df[col].str.upper()
    # domain checks
    if "quantity" in df.columns:
        bad = df["quantity"] <= 0
        if bad.any():
            df.loc[bad, "quantity"] = pd.NA
            q.invalid_records += int(bad.sum())
            q.cleaning_actions.append(
                f"{int(bad.sum())} rows had non-positive quantity (invalid)")
    if table == "products" and "price" in df.columns:
        bad = df["price"] <= 0
        if bad.any():
            df.loc[bad, "price"] = pd.NA  # flagged invalid; quarantined with FK cascade
            q.cleaning_actions.append(
                f"{int(bad.sum())} products had non-positive price (invalid)")
    return df


def _normalize_categories(df: pd.DataFrame, q: TableQuality) -> pd.DataFrame:
    for col in df.columns:
        if col in STRIP_COLS:
            df[col] = df[col].str.strip()
    if "category" in df.columns:
        canonical = {c.title(): c for c in [
            "Electronics", "Mobiles & Accessories", "Fashion", "Footwear",
            "Home & Kitchen", "Beauty & Personal Care", "Sports & Fitness",
            "Toys & Baby", "Books & Stationery", "Appliances"]}
        df["category"] = df["category"].map(lambda x: canonical.get(x, x))
    return df


def validate_table(name: str, required_pk: str, numeric_nonnull: list[str],
                   dedupe_subset: list[str] | None = None) -> tuple[pd.DataFrame, TableQuality]:
    """Load raw CSV, validate, clean, dedupe. Returns (clean_df, quality)."""
    path = os.path.join(RAW, f"{name}.csv")
    df = pd.read_csv(path)
    q = TableQuality(name=name)
    q.total_records = len(df)

    # ---- required columns present?
    if required_pk not in df.columns:
        raise ValueError(f"Table {name}: required column {required_pk} missing from raw file")
    missing_cols = [c for c in numeric_nonnull if c not in df.columns]
    if missing_cols:
        raise ValueError(f"Table {name}: columns missing from raw file: {missing_cols}")

    # ---- missing values snapshot (before cleaning)
    q.missing_values = {c: int(df[c].isna().sum()) for c in df.columns
                        if df[c].isna().any()}

    # ---- duplicates on the table's natural key
    dedupe_key = dedupe_subset or [required_pk]
    dup_mask = df.duplicated(subset=dedupe_key, keep="first")
    q.duplicate_records = int(dup_mask.sum())
    if q.duplicate_records:
        _quarantine(df[dup_mask], f"{name}_duplicate_{'_'.join(dedupe_key)}")
        df = df[~dup_mask].copy()
        q.cleaning_actions.append(
            f"{q.duplicate_records} duplicate rows on key {dedupe_key} dropped "
            f"(kept first occurrence)")

    # ---- types / dates / categories
    df = _coerce_types(df, q, name)
    df = _normalize_categories(df, q)

    # ---- rows whose key fields could not be coerced are invalid
    key_fields = [required_pk] + numeric_nonnull
    bad_mask = df[key_fields].isna().any(axis=1)
    if bad_mask.any():
        _quarantine(df[bad_mask], f"{name}_invalid_values")
        df = df[~bad_mask].copy()
    q.valid_records = len(df)
    return df, q


def _quarantine(df: pd.DataFrame, reason: str) -> None:
    os.makedirs(QUARANTINE, exist_ok=True)
    df.to_csv(os.path.join(QUARANTINE, f"{reason}.csv"), index=False)


def _check_fk(child: pd.DataFrame, child_col: str, parent_ids: set,
              child_name: str, parent_name: str, q: TableQuality) -> pd.DataFrame:
    """Quarantine child rows whose FK does not exist in the cleaned parent."""
    bad = ~child[child_col].isin(parent_ids)
    n = int(bad.sum())
    if n:
        _quarantine(child[bad], f"{child_name}_orphan_{child_col}_vs_{parent_name}")
        child = child[~bad].copy()
        q.invalid_records += n
        q.cleaning_actions.append(
            f"{n} rows quarantined: {child_col} not found in {parent_name} "
            f"(foreign-key violation)")
    return child


def run_etl(engine) -> dict:
    """Full ETL: validate all tables, cascade FK checks, load to DB, report."""
    reports: dict[str, TableQuality] = {}
    os.makedirs(REPORTS, exist_ok=True)

    print("[ETL] validating raw tables ...", flush=True)
    customers, q = validate_table("customers", "customer_id", [])
    reports["customers"] = q
    products, q = validate_table("products", "product_id", ["price"])
    reports["products"] = q
    orders, q = validate_table("orders", "order_id", ["total_amount"])
    reports["orders"] = q
    order_items, q = validate_table("order_items", "order_item_id",
                                    ["quantity", "unit_price"])
    reports["order_items"] = q
    returns, q = validate_table("returns", "return_id", ["refund_amount"])
    reports["returns"] = q
    payments, q = validate_table("payments", "payment_id", ["amount"])
    reports["payments"] = q
    # inventory grain is (warehouse x product): dedupe on the pair, not the product
    inventory, q = validate_table("inventory", "product_id", ["stock_quantity"],
                                  dedupe_subset=["warehouse_id", "product_id"])
    reports["inventory"] = q

    # ---------------- foreign-key validation (against CLEANED parents) --------
    print("[ETL] validating foreign keys ...", flush=True)
    cust_ids = set(customers["customer_id"])
    prod_ids = set(products["product_id"])
    order_ids = set(orders["order_id"])

    orders = _check_fk(orders, "customer_id", cust_ids, "orders", "customers", reports["orders"])
    order_items = _check_fk(order_items, "order_id", set(orders["order_id"]),
                            "order_items", "orders", reports["order_items"])
    order_items = _check_fk(order_items, "product_id", prod_ids,
                            "order_items", "products", reports["order_items"])
    payments = _check_fk(payments, "order_id", order_ids, "payments", "orders", reports["payments"])
    payments = _check_fk(payments, "customer_id", cust_ids, "payments", "customers", reports["payments"])
    inventory = _check_fk(inventory, "product_id", prod_ids, "inventory", "products", reports["inventory"])
    returns = _check_fk(returns, "order_id", order_ids, "returns", "orders", reports["returns"])
    returns = _check_fk(returns, "customer_id", cust_ids, "returns", "customers", reports["returns"])
    returns = _check_fk(returns, "ordered_product_id", prod_ids, "returns", "products", reports["returns"])
    returns = _check_fk(returns, "returned_product_id", prod_ids, "returns", "products", reports["returns"])

    # attach the unit price paid, used by feature engineering + refund checks
    unit_ref = order_items.groupby("order_id")["unit_price"].mean().rename("unit_price_ref")
    returns = returns.merge(unit_ref, left_on="order_id", right_index=True, how="left")
    bad_refund = (returns["refund_amount"] > returns["unit_price_ref"]) & (returns["refund_amount"] > 0)
    if bad_refund.any():
        reports["returns"].cleaning_actions.append(
            f"{int(bad_refund.sum())} returns have refund exceeding the price paid "
            f"(kept for investigation - soft anomaly, not removed)")

    # ---------------- load to database ----------------------------------------
    print("[ETL] loading into database ...", flush=True)
    dtype_map = {
        "customer_id": VARCHAR(16), "name": VARCHAR(128), "email": VARCHAR(255),
        "registration_date": DATE, "location": VARCHAR(64), "region": VARCHAR(32),
        "customer_segment": VARCHAR(32), "product_id": VARCHAR(16),
        "product_name": VARCHAR(255), "category": VARCHAR(64), "brand": VARCHAR(64),
        "price": FLOAT, "cost": FLOAT, "seller_id": VARCHAR(16),
        "order_id": VARCHAR(16), "order_date": DATE, "delivery_date": DATE,
        "order_status": VARCHAR(20), "total_amount": FLOAT,
        "order_item_id": VARCHAR(16), "quantity": INTEGER, "unit_price": FLOAT,
        "return_id": VARCHAR(16), "ordered_product_id": VARCHAR(16),
        "returned_product_id": VARCHAR(16), "return_date": DATE,
        "return_reason": VARCHAR(128), "refund_amount": FLOAT,
        "return_status": VARCHAR(20), "payment_id": VARCHAR(16),
        "payment_date": DATE, "payment_method": VARCHAR(32), "amount": FLOAT,
        "warehouse_id": VARCHAR(16), "warehouse_city": VARCHAR(64),
        "stock_quantity": INTEGER, "reorder_level": INTEGER,
        "last_restock_date": DATE,
    }
    tables = {"customers": customers, "products": products, "orders": orders,
              "order_items": order_items, "returns": returns, "payments": payments,
              "inventory": inventory}
    with engine.begin() as conn:
        conn.execute(text("PRAGMA foreign_keys = ON" if engine.dialect.name == "sqlite"
                          else "SELECT 1"))
    for name, df in tables.items():
        load = df.drop(columns=[c for c in ("_fraud_actor", "_serial_returner",
                                            "_is_super_fraud", "_kind", "_is_fraud",
                                            "_tier", "_days_to_return",
                                            "unit_price_ref") if c in df.columns])
        for col in ("registration_date", "order_date", "delivery_date", "return_date",
                    "payment_date", "last_restock_date"):
            if col in load.columns:
                load = load.copy()
                load[col] = pd.to_datetime(load[col], errors="coerce").dt.date
        if "quantity" in load.columns:
            load = load.copy()
            load["quantity"] = load["quantity"].astype("int64")
        if "stock_quantity" in load.columns:
            load = load.copy()
            load["stock_quantity"] = load["stock_quantity"].astype("int64")
            load["reorder_level"] = load["reorder_level"].astype("int64")
        load.to_sql(name, engine, if_exists="append", index=False, chunksize=20_000,
                    dtype={k: v for k, v in dtype_map.items() if k in load.columns})
        print(f"       {name}: {len(load):,} rows loaded", flush=True)

    # valid = total - duplicates - invalid (incl. FK-cascade quarantines)
    for q in reports.values():
        q.valid_records = q.total_records - q.duplicate_records - q.invalid_records
    report = write_quality_report(reports)
    return report


def write_quality_report(reports: dict[str, TableQuality]) -> dict:
    """Data-quality report: JSON + human-readable Markdown."""
    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "source": "data/raw (synthetic generator, seed=42)",
        "tables": [q.to_dict() for q in reports.values()],
    }
    os.makedirs(REPORTS, exist_ok=True)
    with open(os.path.join(REPORTS, "data_quality_report.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    lines = ["# Data Quality Report", "",
             f"Generated: {payload['generated_at']}", "",
             "| Table | Total | Duplicates | Invalid | Valid |",
             "|---|---:|---:|---:|---:|"]
    for q in reports.values():
        lines.append(f"| {q.name} | {q.total_records:,} | {q.duplicate_records:,} | "
                     f"{q.invalid_records:,} | {q.valid_records:,} |")
    lines += ["", "## Cleaning actions by table", ""]
    for q in reports.values():
        lines.append(f"### {q.name}")
        if q.missing_values:
            lines.append("Missing values: " + ", ".join(
                f"{k} ({v:,})" for k, v in q.missing_values.items()))
        if not q.cleaning_actions:
            lines.append("- No actions required")
        for a in q.cleaning_actions:
            lines.append(f"- {a}")
        lines.append("")
    with open(os.path.join(REPORTS, "data_quality_report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"[ETL] data-quality report -> reports/data_quality_report.md")
    return payload


if __name__ == "__main__":
    import sys
    sys.path.insert(0, ROOT)
    from backend.app.db.session import make_engine
    from backend.app.models import ALL_MODELS, Base

    eng = make_engine()
    Base.metadata.drop_all(eng)
    Base.metadata.create_all(eng)
    print(f"[ETL] schema created on {eng.url}")
    run_etl(eng)
