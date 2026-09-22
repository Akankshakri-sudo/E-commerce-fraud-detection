"""
Builds and EXECUTES the four EDA notebooks (analytics/notebooks/*.ipynb) so
they ship with outputs and figures (reports/figures/*.png).

Usage:  python scripts/build_notebooks.py
"""
from __future__ import annotations

import os
import sys

import nbformat as nbf
from nbclient import NotebookClient

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NB_DIR = os.path.join(ROOT, "analytics", "notebooks")
FIG_DIR = os.path.join(ROOT, "reports", "figures")

SETUP = """\
import os, sys
import pandas as pd
import numpy as np
import matplotlib
import matplotlib.pyplot as plt
import seaborn as sns
from sqlalchemy import create_engine

sns.set_theme(style="whitegrid", palette="deep")
plt.rcParams["figure.dpi"] = 110
pd.set_option("display.max_columns", 50)

ROOT = r"{root}"
os.chdir(ROOT)
ENGINE = create_engine(os.environ.get(
    "DATABASE_URL", "sqlite:///data/processed/fraud_platform.db"))
FIG = "reports/figures"
os.makedirs(FIG, exist_ok=True)

def save(fig, name):
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, name), bbox_inches="tight")
    plt.show()
""".format(root=ROOT)


def md(text: str) -> nbf.v4.NotebookNode:
    return nbf.v4.new_markdown_cell(text)


def code(source: str) -> nbf.v4.NotebookNode:
    return nbf.v4.new_code_cell(SETUP + "\n\n" + source)


NB1_CELLS = [
    md("# 01 - Data Exploration\n"
       "First look at the validated e-commerce dataset loaded by the ETL "
       "pipeline. This notebook explores **what the data looks like** - "
       "volumes, quality, price structure and order trends. Fraud-specific "
       "analysis follows in notebooks 03 and 04."),
    md("## 1. Load tables"),
    code("""\
tables = {}
for t in ("customers", "products", "orders", "order_items", "returns", "payments"):
    tables[t] = pd.read_sql(f"SELECT * FROM {t}", ENGINE)

overview = pd.DataFrame({
    "rows": {k: len(v) for k, v in tables.items()},
    "columns": {k: v.shape[1] for k, v in tables.items()},
})
overview"""),
    md("## 2. Data quality summary (from the ETL report)\n"
       "The ETL quarantines duplicates, FK violations and invalid values - "
       "nothing is dropped silently. See `reports/data_quality_report.md` "
       "for the full action log."),
    code("""\
import json
with open("reports/data_quality_report.json") as f:
    dq = json.load(f)
pd.DataFrame(dq["tables"])[["table", "total_records", "duplicate_records",
                            "invalid_records", "valid_records"]]"""),
    md("## 3. Missing values in the cleaned tables"),
    code("""\
for name in ("customers", "products", "orders"):
    df = tables[name]
    miss = df.isna().sum()
    miss = miss[miss > 0]
    if len(miss):
        print(f"--- {name} ---")
        print(miss.to_string())
print("\\nNote: missing delivery_date = order not delivered yet (expected).")"""),
    md("## 4. Catalog structure & price distribution"),
    code("""\
products = tables["products"]
cat_counts = products["category"].value_counts()

fig, axes = plt.subplots(1, 2, figsize=(13, 4.5))
cat_counts.plot(kind="barh", ax=axes[0], color="#2563eb")
axes[0].set_title("Products per category")
axes[0].set_xlabel("count")
sns.boxplot(data=products, y="category", x="price", ax=axes[1], fliersize=1)
axes[1].set_title("Price distribution by category (INR)")
axes[1].set_xscale("log")
save(fig, "01_price_by_category.png")"""),
    code("""\
products.groupby("category")["price"].agg(["count", "mean", "median", "max"]).round(0)"""),
    md("## 5. Order volume over time"),
    code("""\
orders = tables["orders"]
orders["order_date"] = pd.to_datetime(orders["order_date"])
monthly = (orders.set_index("order_date")
                 .resample("ME").size().rename("orders"))

fig, ax = plt.subplots(figsize=(12, 4))
monthly.plot(ax=ax, marker="o", color="#2563eb")
ax.set_title("Orders per month")
ax.set_ylabel("orders")
save(fig, "01_monthly_orders.png")"""),
    md("## 6. Order status and payment mix"),
    code("""\
fig, axes = plt.subplots(1, 2, figsize=(11, 4))
orders["order_status"].value_counts().plot(kind="bar", ax=axes[0], color="#0ea5e9")
axes[0].set_title("Order status mix")
tables["payments"]["payment_method"].value_counts().plot(kind="bar", ax=axes[1], color="#8b5cf6")
axes[1].set_title("Payment method mix")
fig.tight_layout(); plt.show()

print("Average order value (DELIVERED): ",
      round(orders.loc[orders.order_status=='DELIVERED','total_amount'].mean(), 0), "INR")"""),
]

NB2_CELLS = [
    md("# 02 - Customer Analysis\n"
       "Customer behaviour from the `customer_features` store built by the "
       "feature pipeline (point-in-time discipline documented in the "
       "feature builder)."),
    md("## 1. Load customer features"),
    code("""\
cf = pd.read_sql("SELECT * FROM customer_features", ENGINE)
print(f"{len(cf):,} customers")
cf.head()"""),
    md("## 2. Ordering intensity"),
    code("""\
fig, axes = plt.subplots(1, 2, figsize=(12, 4))
cf["total_orders"].clip(upper=15).hist(bins=15, ax=axes[0], color="#2563eb")
axes[0].set_title("Orders per customer (capped at 15)")
axes[0].set_xlabel("orders")
cf["average_order_value"].clip(upper=100000).hist(bins=40, ax=axes[1], color="#10b981")
axes[1].set_title("Average order value (INR)")
save(fig, "02_order_intensity.png")

cf[["total_orders", "delivered_orders", "average_order_value"]].describe().round(1)"""),
    md("## 3. Return rate distribution\n"
       "Most customers never return. A small group returns heavily - which "
       "is exactly why the rule engine requires *supporting* evidence "
       "(mismatch, price gap, timing) before labelling a case HIGH."),
    code("""\
fig, axes = plt.subplots(1, 2, figsize=(12, 4))
active = cf[cf["delivered_orders"] >= 2]
active["return_rate"].hist(bins=30, ax=axes[0], color="#f59e0b")
axes[0].set_title(f"Return rate (customers with >=2 delivered orders, n={len(active):,})")
axes[0].set_xlabel("return rate")
sns.scatterplot(data=active.sample(min(4000, len(active)), random_state=1),
                x="total_returns", y="total_refund_amount",
                alpha=0.25, ax=axes[1])
axes[1].set_title("Returns vs total refund amount")
save(fig, "02_return_rate_distribution.png")

print("Share of customers with return rate >= 50%:",
      round((active['return_rate'] >= 0.5).mean() * 100, 2), "%")"""),
    md("## 4. Behaviour by segment and region"),
    code("""\
customers = pd.read_sql("SELECT * FROM customers", ENGINE)
cf2 = cf.merge(customers[["customer_id", "customer_segment", "region"]],
               on="customer_id")
seg = cf2.groupby("customer_segment").agg(
    customers=("customer_id", "count"),
    avg_return_rate=("return_rate", "mean"),
    avg_refund=("total_refund_amount", "mean")).round(3)
display(seg)

reg = cf2.groupby("region").agg(
    avg_return_rate=("return_rate", "mean"),
    customers=("customer_id", "count")).round(3).sort_values("avg_return_rate", ascending=False)
display(reg)
print("Interpretation: regional differences are patterns, not proof of fraud -") 
print("category mix and logistics quality also drive return rates.")"""),
    md("## 5. Customer risk rollup (rule engine output)"),
    code("""\
fig, axes = plt.subplots(1, 2, figsize=(12, 4))
cf["risk_level"].value_counts().reindex(["LOW", "MEDIUM", "HIGH"]).plot(
    kind="bar", ax=axes[0], color=["#22c55e", "#f59e0b", "#ef4444"])
axes[0].set_title("Customer risk levels")
cf["risk_score"].hist(bins=25, ax=axes[1], color="#6366f1")
axes[1].set_title("Customer risk score distribution")
save(fig, "02_customer_risk.png")

top = cf.nlargest(10, "risk_score")[
    ["customer_id", "total_orders", "total_returns", "return_rate",
     "suspicious_return_count", "product_mismatch_count", "risk_score", "risk_level"]]
top"""),
]

NB3_CELLS = [
    md("# 03 - Return Analysis\n"
       "Timing, reasons and category behaviour of returns (spec section 8)."),
    md("## 1. Load returns with order/product context"),
    code("""\
returns = pd.read_sql('''SELECT r.*, o.delivery_date, o.order_date, o.order_status,
                                p.category, p.brand, p.price AS ordered_price
                         FROM returns r
                         JOIN orders o ON o.order_id = r.order_id
                         JOIN products p ON p.product_id = r.ordered_product_id''', ENGINE)
returns["return_date"] = pd.to_datetime(returns["return_date"])
returns["delivery_date"] = pd.to_datetime(returns["delivery_date"])
returns["days_to_return"] = (returns["return_date"] - returns["delivery_date"]).dt.days
returns["is_mismatch"] = (returns["ordered_product_id"] != returns["returned_product_id"]).astype(int)
print(f"{len(returns):,} returns analysed")"""),
    md("## 2. Return timing"),
    code("""\
fig, axes = plt.subplots(1, 2, figsize=(12, 4))
returns["days_to_return"].clip(0, 30).hist(bins=30, ax=axes[0], color="#2563eb")
axes[0].set_title("Days from delivery to return")
axes[0].set_xlabel("days")
returns["weekday"] = returns["return_date"].dt.day_name()
order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
returns["weekday"].value_counts().reindex(order).plot(kind="bar", ax=axes[1], color="#0ea5e9")
axes[1].set_title("Returns by day of week")
save(fig, "03_return_timing.png")

returns["days_to_return"].describe().round(1)"""),
    md("## 3. Return reasons"),
    code("""\
fig, ax = plt.subplots(figsize=(9, 4))
returns["return_reason"].value_counts().plot(kind="barh", ax=ax, color="#8b5cf6")
ax.set_title("Return reasons")
save(fig, "03_return_reasons.png")"""),
    md("## 4. Monthly return trend + mismatch share"),
    code("""\
monthly = (returns.set_index("return_date")
            .resample("ME").agg(returns_count=("return_id", "count"),
                                mismatch_count=("is_mismatch", "sum")))
monthly["mismatch_pct"] = monthly["mismatch_count"] / monthly["returns_count"] * 100

fig, ax = plt.subplots(figsize=(12, 4))
ax2 = ax.twinx()
monthly["returns_count"].plot(ax=ax, color="#2563eb", marker="o", label="returns")
monthly["mismatch_pct"].plot(ax=ax2, color="#ef4444", alpha=0.7, label="mismatch %")
ax.set_title("Monthly returns and product-mismatch share")
ax.set_ylabel("returns"); ax2.set_ylabel("mismatch %")
ax2.legend(loc="upper left"); ax.legend(loc="upper right")
save(fig, "03_monthly_returns.png")"""),
    md("## 5. Category-wise return rate (item grain)"),
    code("""\
items = pd.read_sql('''SELECT oi.*, p.category, o.order_status, o.order_date
                       FROM order_items oi
                       JOIN products p ON p.product_id = oi.product_id
                       JOIN orders o ON o.order_id = oi.order_id''', ENGINE)
del_items = items[items["order_status"] == "DELIVERED"].groupby("category").size()
ret_items = returns.groupby("category").size()
cat = pd.DataFrame({"delivered_items": del_items, "returned_items": ret_items}).fillna(0)
cat["return_rate_pct"] = cat["returned_items"] / cat["delivered_items"] * 100
cat = cat.sort_values("return_rate_pct", ascending=False)

fig, ax = plt.subplots(figsize=(9, 4.5))
cat["return_rate_pct"].plot(kind="barh", ax=ax, color="#f59e0b")
ax.set_title("Item return rate by category (%)")
save(fig, "03_category_return_rate.png")
cat.round(2)"""),
    md("## 6. Refund amounts"),
    code("""\
fig, axes = plt.subplots(1, 2, figsize=(12, 4))
pos = returns[returns["refund_amount"] > 0]
pos["refund_amount"].hist(bins=40, ax=axes[0], color="#10b981")
axes[0].set_title("Refund amount distribution (INR)")
axes[0].set_xlabel("INR")
top_refund = returns.groupby("category")["refund_amount"].sum().sort_values()
top_refund.plot(kind="barh", ax=axes[1], color="#0ea5e9")
axes[1].set_title("Total refund amount by category (INR)")
save(fig, "03_refunds.png")

print("Total refunds (APPROVED): ", f"{pos['refund_amount'].sum():,.0f} INR")"""),
]

NB4_CELLS = [
    md("# 04 - Fraud Signal Analysis\n"
       "Rule-engine output, ground-truth evaluation and the ML comparison.\n"
       "**Ground truth note:** labels come from the synthetic generator "
       "(seeded fraud behaviour). In production they would be confirmed "
       "investigation outcomes."),
    md("## 1. Risk score distribution"),
    code("""\
cases = pd.read_sql("SELECT * FROM fraud_cases", ENGINE)
gt = pd.read_csv("data/processed/ground_truth_labels.csv")
m = cases.merge(gt, on="return_id")

fig, axes = plt.subplots(1, 2, figsize=(12, 4))
cases["risk_score"].hist(bins=25, ax=axes[0], color="#6366f1")
axes[0].set_title("Risk score distribution (all returns)")
cases["risk_level"].value_counts().reindex(["LOW", "MEDIUM", "HIGH"]).plot(
    kind="bar", ax=axes[1], color=["#22c55e", "#f59e0b", "#ef4444"])
axes[1].set_title("Risk levels")
save(fig, "04_risk_scores.png")

cases.groupby("risk_level")["risk_score"].agg(["count", "min", "mean", "max"])"""),
    md("## 2. What do the rules catch?"),
    code("""\
import json
reason_rows = []
for _, c in cases.iterrows():
    payload = json.loads(c["risk_reasons"]) if isinstance(c["risk_reasons"], str) else c["risk_reasons"]
    for rule in payload.get("rules", []):
        reason_rows.append({"rule": rule["rule"], "points": rule["points"]})
rr = pd.DataFrame(reason_rows)
fig, ax = plt.subplots(figsize=(8, 3.6))
rr["rule"].value_counts().plot(kind="barh", ax=ax, color="#ef4444")
ax.set_title("Triggered rules across all scored returns")
save(fig, "04_rule_frequency.png")"""),
    md("## 3. Rule engine vs ground truth"),
    code("""\
from sklearn.metrics import confusion_matrix, precision_score, recall_score, f1_score

m["flag_med_high"] = m["risk_level"].isin(["MEDIUM", "HIGH"]).astype(int)
m["flag_high"] = (m["risk_level"] == "HIGH").astype(int)

for label, col in [("MEDIUM+HIGH", "flag_med_high"), ("HIGH only", "flag_high")]:
    print(f"--- treating {label} as 'suspicious' ---")
    print("  precision:", round(precision_score(m["is_fraud"], m[col]), 3),
          "| recall:", round(recall_score(m["is_fraud"], m[col]), 3),
          "| f1:", round(f1_score(m["is_fraud"], m[col]), 3))

cm = confusion_matrix(m["is_fraud"], m["flag_med_high"])
fig, ax = plt.subplots(figsize=(4.5, 3.8))
sns.heatmap(cm, annot=True, fmt="d", cmap="Blues",
            xticklabels=["not fraud", "fraud"], yticklabels=["not fraud", "fraud"], ax=ax)
ax.set_title("Rule engine (MEDIUM+HIGH) vs ground truth")
ax.set_xlabel("engine verdict"); ax.set_ylabel("ground truth")
save(fig, "04_rule_confusion.png")

missed = m[(m["is_fraud"]) & (m["risk_level"] == "LOW")]
print(f"\\nFraud returns the engine scored LOW: {len(missed)} "
      f"({len(missed)/m['is_fraud'].sum()*100:.1f}%) - realistic hard cases.")"""),
    md("## 4. Price-gap behaviour of mismatched returns"),
    code("""\
mm = m[m["product_mismatch"] == 1].copy()
mm["gap"] = mm["price_difference_pct"].clip(0, 100)
fig, ax = plt.subplots(figsize=(9, 4))
mm[mm["is_fraud"] == False]["gap"].hist(bins=30, alpha=0.6, ax=ax, color="#94a3b8")
mm[mm["is_fraud"] == True]["gap"].hist(bins=30, alpha=0.6, ax=ax, color="#ef4444")
ax.legend(["mismatch, not seeded fraud (honest mistakes)", "seeded fraud"])
ax.set_title("Price gap of mismatched returns (%)")
save(fig, "04_mismatch_price_gap.png")

print("Honest mismatches are mostly small gaps; fraud swaps concentrate at") 
print("large gaps - which is why the rule needs BOTH mismatch AND price gap.")"""),
    md("## 5. ML model comparison (from the training report)"),
    code("""\
with open("reports/model_metrics.json") as f:
    metrics = json.load(f)
rows = []
for name in ("logistic_regression", "decision_tree", "random_forest"):
    v = metrics[name]["validation"]
    rows.append({"model": name, "pr_auc": round(v["pr_auc"], 3),
                 "roc_auc": round(v["roc_auc"], 3), "precision": round(v["precision"], 3),
                 "recall": round(v["recall"], 3), "f1": round(v["f1"], 3)})
display(pd.DataFrame(rows))
if metrics.get("rule_engine_baseline"):
    print("\\nRule engine baseline (same test rows):",
          {k: round(v, 3) for k, v in metrics["rule_engine_baseline"].items()
           if isinstance(v, float)})
if metrics.get("group_split_check"):
    g = metrics["group_split_check"]["test"]
    print("Group-split robustness check:",
          {"pr_auc": round(g["pr_auc"], 3), "f1": round(g["f1"], 3)})"""),
    md("## 6. Feature importance of the best model"),
    code("""\
import joblib
bundle = joblib.load("ml_models/fraud_model.joblib")
clf = bundle["model"].named_steps.get("clf")
if hasattr(clf, "feature_importances_"):
    imp = pd.Series(clf.feature_importances_, index=bundle["features"]).sort_values()
elif hasattr(clf, "coef_"):
    scaler = bundle["model"].named_steps["scaler"]
    imp = pd.Series((clf.coef_[0] * scaler.scale_), index=bundle["features"]).abs().sort_values()
fig, ax = plt.subplots(figsize=(8, 4.5))
imp.tail(10).plot(kind="barh", ax=ax, color="#2563eb")
ax.set_title(f"Top features - {bundle['model_name']}")
save(fig, "04_feature_importance.png")"""),
    md("## Takeaways\n"
       "1. The rule engine's HIGH band is extremely precise (>99% vs ground "
       "truth) but recall-limited; MEDIUM+HIGH catches ~99% of seeded fraud "
       "with a manageable false-positive load.\n"
       "2. Mismatch + large price gap is the strongest signal, exactly as "
       "the business scenario describes.\n"
       "3. ML models confirm the same ordering of signals; in production "
       "they should be retrained on confirmed investigation outcomes.\n"
       "4. All 'suspicious' wording is deliberately non-accusatory: scores "
       "prioritise investigation, they never auto-declare fraud."),
]

NOTEBOOKS = [
    ("01_data_exploration.ipynb", NB1_CELLS),
    ("02_customer_analysis.ipynb", NB2_CELLS),
    ("03_return_analysis.ipynb", NB3_CELLS),
    ("04_fraud_analysis.ipynb", NB4_CELLS),
]


def main() -> None:
    os.makedirs(NB_DIR, exist_ok=True)
    os.makedirs(FIG_DIR, exist_ok=True)
    for name, cells in NOTEBOOKS:
        nb = nbf.v4.new_notebook(cells=cells,
                                 metadata={"kernelspec": {"name": "python3",
                                                          "display_name": "Python 3",
                                                          "language": "python"}})
        client = NotebookClient(nb, timeout=300, kernel_name="python3",
                                resources={"metadata": {"path": ROOT}})
        print(f"[nb] executing {name} ...", flush=True)
        client.execute()
        nbf.write(nb, os.path.join(NB_DIR, name))
        print(f"[nb] wrote {name} ({len(nb.cells)} cells)", flush=True)
    print("[nb] all notebooks executed.")


if __name__ == "__main__":
    main()
