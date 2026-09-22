"""
Machine Learning Pipeline (spec sections 15-17)
===============================================
Trains and evaluates return-level fraud-risk classifiers:

  * Logistic Regression (baseline, interpretable)
  * Decision Tree
  * Random Forest
  * (optional) XGBoost if installed

LABEL PROVENANCE - READ THIS
----------------------------
The dataset is synthetic. Ground truth labels come from the data generator,
which seeded deliberate fraud-actor behaviour (product swaps). These labels
stand in for what would be *confirmed investigation outcomes* in production.
They are NEVER loaded into the platform database - the DB only contains
engine-generated risk scores. Any production deployment must replace this
with real investigation feedback and re-validate (see README "Limitations").

METHOD NOTES
------------
* Imbalanced problem: ~8.5% positive. class_weight='balanced' everywhere;
  never report accuracy alone.
* Primary split: stratified train/val/test (70/15/15).
* Robustness check: GroupShuffleSplit by customer (no customer appears in
  both train and test) - reported separately.
* Model selection by PR-AUC on the validation split (more informative than
  ROC-AUC under heavy imbalance).
* Threshold tuning: pick the decision threshold that maximises F1 on the
  validation split; report metrics at 0.5 AND at the tuned threshold, plus
  the precision-recall trade-off explicitly.
* The ML model is trained WITHOUT the rule-engine score, so the comparison
  ML vs rules is honest. A production system would likely combine both.
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, confusion_matrix, f1_score,
                             precision_recall_curve, precision_score, recall_score,
                             roc_auc_score)
from sklearn.model_selection import GroupShuffleSplit, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
MODELS_DIR = os.environ.get("ML_MODELS_DIR", os.path.join(ROOT, "ml_models"))
REPORTS = os.path.join(ROOT, "reports")

FEATURES = [
    "product_mismatch", "price_difference_pct", "days_to_return",
    "refund_amount", "order_value", "customer_return_rate",
    "customer_prev_return_count", "prev_mismatch_count", "prev_suspicious_count",
    "customer_account_age_days", "customer_average_return_value",
    "category_return_rate", "days_since_prev_return",
]
RANDOM_STATE = 42


@dataclass
class SplitMetrics:
    precision: float
    recall: float
    f1: float
    roc_auc: float
    pr_auc: float
    confusion: list[list[int]]
    threshold: float


def _make_model(name: str):
    if name == "logistic_regression":
        return Pipeline([
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=2000, class_weight="balanced",
                                       random_state=RANDOM_STATE))])
    if name == "decision_tree":
        return Pipeline([
            ("clf", DecisionTreeClassifier(max_depth=8, min_samples_leaf=20,
                                           class_weight="balanced",
                                           random_state=RANDOM_STATE))])
    if name == "random_forest":
        return Pipeline([
            ("clf", RandomForestClassifier(n_estimators=300, max_depth=14,
                                           min_samples_leaf=5,
                                           class_weight="balanced",
                                           n_jobs=-1, random_state=RANDOM_STATE))])
    raise ValueError(f"unknown model {name}")


def _metrics(y_true, proba, threshold: float) -> SplitMetrics:
    pred = (proba >= threshold).astype(int)
    return SplitMetrics(
        precision=float(precision_score(y_true, pred, zero_division=0)),
        recall=float(recall_score(y_true, pred)),
        f1=float(f1_score(y_true, pred)),
        roc_auc=float(roc_auc_score(y_true, proba)),
        pr_auc=float(average_precision_score(y_true, proba)),
        confusion=confusion_matrix(y_true, pred).tolist(),
        threshold=float(threshold))


def tune_threshold(y_true: np.ndarray, proba: np.ndarray) -> float:
    prec, rec, thr = precision_recall_curve(y_true, proba)
    f1 = np.divide(2 * prec * rec, np.maximum(prec + rec, 1e-9))
    best = int(np.nanargmax(f1[:-1]))  # last precision/recall point has no threshold
    return float(thr[best])


def _get_engine():
    from sqlalchemy import create_engine
    engine_url = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{os.path.join(ROOT, 'data', 'processed', 'fraud_platform.db')}")
    return create_engine(engine_url)


def load_training_data(eng):
    rf = pd.read_sql("SELECT * FROM return_features", eng)
    gt = pd.read_csv(os.path.join(ROOT, "data", "processed", "ground_truth_labels.csv"))
    df = rf.merge(gt[["return_id", "is_fraud"]], on="return_id", how="inner")
    return df


def train() -> dict:
    eng = _get_engine()
    df = load_training_data(eng)
    X, y = df[FEATURES], df["is_fraud"].astype(int).to_numpy()

    X_tr, X_tmp, y_tr, y_tmp = train_test_split(X, y, test_size=0.30, stratify=y,
                                                random_state=RANDOM_STATE)
    X_val, X_te, y_val, y_te = train_test_split(X_tmp, y_tmp, test_size=0.50,
                                                stratify=y_tmp, random_state=RANDOM_STATE)
    print(f"[ml] train={len(X_tr):,} val={len(X_val):,} test={len(X_te):,} "
          f"(fraud rate train={y_tr.mean():.3%})", flush=True)

    results: dict[str, dict] = {}
    fitted: dict[str, Pipeline] = {}
    for name in ("logistic_regression", "decision_tree", "random_forest"):
        model = _make_model(name)
        model.fit(X_tr, y_tr)
        val_proba = model.predict_proba(X_val)[:, 1]
        thr = tune_threshold(y_val, val_proba)
        val = _metrics(y_val, val_proba, thr)
        val05 = _metrics(y_val, val_proba, 0.5)
        test_proba = model.predict_proba(X_te)[:, 1]
        test = _metrics(y_te, test_proba, thr)
        results[name] = {
            "validation": asdict(val), "validation_at_0.5": asdict(val05),
            "test": asdict(test),
        }
        fitted[name] = model
        print(f"[ml] {name}: val PR-AUC={val.pr_auc:.3f} ROC-AUC={val.roc_auc:.3f} "
              f"F1@{thr:.2f}={val.f1:.3f} | test F1={test.f1:.3f}", flush=True)

    best_name = max(results, key=lambda n: results[n]["validation"]["pr_auc"])
    best_model = fitted[best_name]

    # ---- robustness: customer-group split (no customer in train AND test) ----
    groups = df["customer_id"]
    gss = GroupShuffleSplit(n_splits=1, test_size=0.30, random_state=RANDOM_STATE)
    tr_idx, te_idx = next(gss.split(X, y, groups))
    gm = _make_model(best_name).fit(X.iloc[tr_idx], y[tr_idx])
    g_proba = gm.predict_proba(X.iloc[te_idx])[:, 1]
    g_thr = tune_threshold(y[te_idx], g_proba)
    group_check = _metrics(y[te_idx], g_proba, g_thr)
    print(f"[ml] group-split check ({best_name}): PR-AUC={group_check.pr_auc:.3f} "
          f"F1={group_check.f1:.3f}", flush=True)
    results["group_split_check"] = {"model": best_name, "test": asdict(group_check)}

    # ---- rule-engine comparison on the same test rows (HARD baseline) --------
    cases = pd.read_sql("SELECT return_id, risk_score FROM fraud_cases", eng)
    te_df = df.loc[X_te.index, ["return_id"]].copy()
    te_df["y"] = y_te
    te_df = te_df.merge(cases, on="return_id", how="left")
    rule_metrics = None
    if te_df["risk_score"].notna().any():
        rule_pred = (te_df["risk_score"] >= 31).astype(int).to_numpy()  # MEDIUM+HIGH
        rule_metrics = {
            "precision": float(precision_score(te_df["y"], rule_pred, zero_division=0)),
            "recall": float(recall_score(te_df["y"], rule_pred)),
            "f1": float(f1_score(te_df["y"], rule_pred)),
            "note": "rule engine: MEDIUM+HIGH treated as positive prediction"}
    results["rule_engine_baseline"] = rule_metrics

    # ---- persist model + metadata -------------------------------------------
    os.makedirs(MODELS_DIR, exist_ok=True)
    model_path = os.path.join(MODELS_DIR, "fraud_model.joblib")
    joblib.dump({"model": best_model, "model_name": best_name,
                 "features": FEATURES, "threshold": results[best_name]["test"]["threshold"],
                 "trained_at": pd.Timestamp.now().isoformat(),
                 "label_source": "synthetic generator ground truth (see docstring)"},
                model_path)

    # feature importances for explainability page
    clf = best_model.named_steps.get("clf")
    if hasattr(clf, "feature_importances_"):
        importances = sorted(zip(FEATURES, clf.feature_importances_.tolist()),
                             key=lambda t: -t[1])
    elif best_name == "logistic_regression":
        scaler = best_model.named_steps["scaler"]
        coefs = clf.coef_[0] * scaler.scale_
        importances = sorted(zip(FEATURES, np.abs(coefs).tolist()), key=lambda t: -t[1])
    else:
        importances = []
    results["best_model"] = {"name": best_name,
                             "feature_importances": importances,
                             "model_path": model_path}

    with open(os.path.join(REPORTS, "model_metrics.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    write_report(results, df)
    return results


def write_report(results: dict, df: pd.DataFrame) -> None:
    os.makedirs(REPORTS, exist_ok=True)
    best = results["best_model"]["name"]
    lines = [
        "# Model Evaluation Report", "",
        f"Trained: {pd.Timestamp.now():%Y-%m-%d %H:%M}",
        "",
        "## Label provenance",
        "Labels come from the synthetic data generator's seeded fraud-actor",
        "behaviour (product-swap returns). They stand in for *confirmed",
        "investigation outcomes* in production. They are never stored in the",
        "platform database; the platform only shows engine-derived risk.",
        "",
        "**Caveat:** because the seeded fraud signal is cleaner than real-world",
        "fraud, these metrics are an upper bound. Real deployments must expect",
        "lower precision/recall, label noise, drift, and adversarial adaptation.",
        "",
        f"Dataset: {len(df):,} returns, fraud rate {df['is_fraud'].mean():.2%}",
        "Split: stratified 70/15/15; robustness check uses a customer-group split.",
        "Selection metric: PR-AUC on validation (imbalanced problem).",
        "",
        "## Validation results",
        "| Model | PR-AUC | ROC-AUC | Precision | Recall | F1 |",
        "|---|---:|---:|---:|---:|---:|"]
    for name in ("logistic_regression", "decision_tree", "random_forest"):
        v = results[name]["validation"]
        lines.append(f"| {name} | {v['pr_auc']:.3f} | {v['roc_auc']:.3f} | "
                     f"{v['precision']:.3f} | {v['recall']:.3f} | {v['f1']:.3f} |")
    t = results[best]["test"]
    cm = t["confusion"]
    lines += [
        "", f"## Best model: `{best}` (test set, threshold {t['threshold']:.2f})", "",
        f"- PR-AUC **{t['pr_auc']:.3f}**, ROC-AUC **{t['roc_auc']:.3f}**",
        f"- Precision **{t['precision']:.3f}**, Recall **{t['recall']:.3f}**, F1 **{t['f1']:.3f}**",
        f"- Confusion matrix (rows = truth 0/1, cols = predicted 0/1):",
        f"  - TN={cm[0][0]}  FP={cm[0][1]}",
        f"  - FN={cm[1][0]}  TP={cm[1][1]}",
        "",
        "### Precision / Recall trade-off",
        "Recall matters when a missed fraud is expensive (refunded money lost);",
        "precision matters when investigation capacity is limited. The tuned",
        "threshold maximises F1 on validation; operational teams can move the",
        "threshold along the PR curve depending on investigator bandwidth.",
        "",
    ]
    gs = results.get("group_split_check")
    if gs:
        lines += [f"### Customer-group split check (`{gs['model']}`)",
                  f"- PR-AUC {gs['test']['pr_auc']:.3f}, F1 {gs['test']['f1']:.3f}",
                  "- No customer appears in both train and test halves.", ""]
    rb = results.get("rule_engine_baseline")
    if rb:
        lines += ["### Rule engine baseline (same test rows)",
                  f"- Precision {rb['precision']:.3f}, Recall {rb['recall']:.3f}, F1 {rb['f1']:.3f}",
                  "- The rule engine remains the transparent, auditable primary",
                  "  system; ML complements it where labelled outcomes exist.", ""]
    fi = results["best_model"].get("feature_importances") or []
    if fi:
        lines += ["### Feature importance (top 10)", "", "| Feature | Importance |",
                  "|---|---:|"]
        for fname, val in fi[:10]:
            lines.append(f"| `{fname}` | {val:.3f} |")
    with open(os.path.join(REPORTS, "model_evaluation.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("[ml] report -> reports/model_evaluation.md")


if __name__ == "__main__":
    train()
