"""
Fraud Pipeline: score all returns with the rule engine and persist fraud_cases.
================================================================================
1. Loads return_features from the database.
2. Scores every return with the explainable rule engine.
3. Persists one fraud_case per return with reasons (JSON), score and level.
4. Seeds a realistic investigation workflow on a slice of HIGH cases
   (UNDER_REVIEW / CLEARED / CONFIRMED_SUSPICIOUS + notes) so the case
   management UI has meaningful data.
5. Rolls the engine up to customer-level risk (customer_features table).

Usage:  python scripts/run_fraud_pipeline.py
"""
from __future__ import annotations

import os
import random
import sys

import numpy as np
import pandas as pd
from sqlalchemy import text

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from backend.app.db.session import make_engine            # noqa: E402
from backend.app.fraud.rules import evaluate_customer, evaluate_return  # noqa: E402

random.seed(42)


def score_returns(engine) -> pd.DataFrame:
    rf = pd.read_sql("SELECT * FROM return_features", engine)
    print(f"[fraud] scoring {len(rf):,} returns ...", flush=True)
    rows = []
    recs = rf.to_dict("records")
    for f in recs:
        r = evaluate_return(f)
        rows.append({
            "return_id": f["return_id"],
            "order_id": f["order_id"],
            "customer_id": f["customer_id"],
            "risk_score": r.score,
            "risk_level": r.level,
            "product_mismatch": int(f["product_mismatch"]),
            "price_difference": float(f["price_difference"]),
            "price_difference_pct": float(f["price_difference_pct"]),
            "return_rate": float(f["customer_return_rate"]),
            "previous_suspicious_returns": int(f["prev_suspicious_count"]),
            "risk_reasons": [{"rule": k, "points": v}
                             for k, v in r.triggered.items()],
            "reason_texts": r.reasons,
            "engine_name": r.engine_name,
            "engine_version": r.engine_version,
        })
    return pd.DataFrame(rows)


def seed_investigation_workflow(engine, cases: pd.DataFrame) -> None:
    """Give a slice of HIGH cases a realistic investigation state."""
    rng = random.Random(7)
    high = cases.index[cases["risk_level"] == "HIGH"].tolist()
    sample = rng.sample(high, k=min(len(high), 400))
    for idx in sample:
        outcome = rng.choices(
            ["UNDER_REVIEW", "CLEARED", "CONFIRMED_SUSPICIOUS"],
            weights=[0.35, 0.30, 0.35])[0]
        cases.loc[idx, "investigation_status"] = outcome
        cases.loc[idx, "_note"] = {
            "UNDER_REVIEW": "Case picked up for review. Contacting warehouse for "
                            "return receiving photos.",
            "CLEARED": "Investigated - returned item verified against order. "
                       "Mismatch was a warehouse scanning error. No action.",
            "CONFIRMED_SUSPICIOUS": "Investigation confirmed the returned item does "
                                    "not match the order. Escalated to risk team; "
                                    "refund holds applied on future returns.",
        }[outcome]


def persist_cases(engine, cases: pd.DataFrame) -> None:
    """Merge score output into fraud_cases (replace-all reload)."""
    import json
    load = cases.copy()
    load["created_at"] = pd.Timestamp.now()
    load["investigation_status"] = load["investigation_status"].fillna("PENDING")
    # combine rule ids + human-readable reasons into one JSON structure;
    # serialise because pandas to_sql binds plain parameters (no JSON type)
    load["risk_reasons"] = [
        json.dumps({"rules": rules, "texts": texts})
        for rules, texts in zip(load["risk_reasons"], load["reason_texts"])]
    load = load.drop(columns=["reason_texts", "_note"], errors="ignore")
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM investigation_notes"))
        conn.execute(text("DELETE FROM fraud_cases"))
    load.to_sql("fraud_cases", engine, if_exists="append", index=False, chunksize=5000)

    notes = cases[cases.get("_note", pd.Series(dtype=object)).notna()] \
        if "_note" in cases.columns else cases.iloc[0:0]
    if len(notes):
        nid = 1
        note_rows = []
        for _, c in notes.iterrows():
            note_rows.append({"case_id": None, "case_ref_return_id": c["return_id"],
                              "author_name": "investigator", "note": c["_note"],
                              "created_at": pd.Timestamp.now().isoformat()})
        # map return_id -> case_id
        ids = pd.read_sql("SELECT case_id, return_id FROM fraud_cases", engine)
        idmap = dict(zip(ids["return_id"], ids["case_id"]))
        with engine.begin() as conn:
            for nr in note_rows:
                cid = idmap.get(nr.pop("case_ref_return_id"))
                if cid is None:
                    continue
                nr["case_id"] = cid
                conn.execute(text(
                    "INSERT INTO investigation_notes (case_id, author_name, note, created_at) "
                    "VALUES (:case_id, :author_name, :note, :created_at)"), nr)
                nid += 1
        print(f"[fraud] seeded {len(note_rows)} investigation notes", flush=True)


def update_customer_risk(engine) -> pd.DataFrame:
    cf = pd.read_sql("SELECT * FROM customer_features", engine)
    print(f"[fraud] rolling up risk for {len(cf):,} customers ...", flush=True)
    scores, levels = [], []
    for rec in cf.to_dict("records"):
        r = evaluate_customer(rec)
        scores.append(r.score)
        levels.append(r.level)
    cf["risk_score"] = scores
    cf["risk_level"] = levels
    cf["computed_at"] = pd.Timestamp.now()
    cf.to_sql("customer_features", engine, if_exists="replace", index=False, chunksize=10_000)
    with engine.begin() as conn:
        conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_cf_id ON customer_features(customer_id)"))
    cf.to_csv(os.path.join(ROOT, "data", "processed", "customer_features.csv"), index=False)
    return cf


def main() -> None:
    engine = make_engine()
    cases = score_returns(engine)
    print("[fraud] risk level distribution:")
    print(cases["risk_level"].value_counts().to_string())
    print(f"[fraud] mean score: {cases['risk_score'].mean():.1f}, "
          f"max: {cases['risk_score'].max()}")
    seed_investigation_workflow(engine, cases)
    persist_cases(engine, cases)
    cf = update_customer_risk(engine)
    print("[fraud] customer risk distribution:")
    print(cf["risk_level"].value_counts().to_string())
    print("[fraud] done.")


if __name__ == "__main__":
    main()
