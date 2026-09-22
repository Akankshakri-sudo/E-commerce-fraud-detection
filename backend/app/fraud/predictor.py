"""
Fraud Predictor: combines the rule engine and the ML model into one response
=============================================================================
For every scored return the API returns BOTH signals:

  * rule_score / rule_level / reasons  - the transparent, auditable system
  * ml_probability / ml_prediction     - the trained classifier's view
  * ml_top_signals                     - per-instance explanations

Explanation honesty (spec section 17):
  * Logistic Regression gets exact per-instance contributions
    (coefficient x standardised feature value).
  * Tree ensembles get global feature importances restricted to the
    features that are materially active for this instance, clearly labelled
    as global importance - NOT claimed to be exact local attribution.
    (SHAP is optional; install it and the code will use it when available.)
"""
from __future__ import annotations

import numpy as np

from backend.app.fraud.model import FraudModelBundle, load_model
from backend.app.fraud.rules import RiskResult, evaluate_return

# features where "materially active" means a clearly elevated value
_ELEVATED = {
    "product_mismatch": lambda v: v >= 1,
    "price_difference_pct": lambda v: v >= 30,
    "days_to_return": lambda v: 0 <= v <= 3,
    "refund_amount": lambda v: v >= 10000,
    "order_value": lambda v: v >= 25000,
    "customer_return_rate": lambda v: v >= 0.4,
    "customer_prev_return_count": lambda v: v >= 3,
    "prev_mismatch_count": lambda v: v >= 1,
    "prev_suspicious_count": lambda v: v >= 1,
    "customer_account_age_days": lambda v: v <= 90,
    "customer_average_return_value": lambda v: v >= 5000,
    "category_return_rate": lambda v: v >= 0.25,
    "days_since_prev_return": lambda v: False,  # low value is not a signal
}


def _lr_contributions(bundle: FraudModelBundle, row: dict) -> list[tuple[str, float]]:
    """Exact per-instance contributions for Logistic Regression."""
    from pandas import DataFrame

    scaler = bundle.model.named_steps["scaler"]
    clf = bundle.classifier
    X = DataFrame([{k: row.get(k, 0) for k in bundle.features}])
    Xs = scaler.transform(X)[0]
    contributions = clf.coef_[0] * Xs
    pairs = sorted(zip(bundle.features, contributions.tolist()),
                   key=lambda t: -abs(t[1]))
    return [(f, float(c)) for f, c in pairs[:5] if abs(c) > 0.01]


def _tree_signals(bundle: FraudModelBundle, row: dict) -> list[tuple[str, float]]:
    """Global importances of this instance's elevated features (tree models)."""
    clf = bundle.classifier
    importances = dict(zip(bundle.features, clf.feature_importances_.tolist()))
    active = [(f, importances.get(f, 0.0)) for f, test in _ELEVATED.items()
              if f in row and test(float(row[f]))]
    active.sort(key=lambda t: -t[1])
    return active[:5]


def _shap_signals(bundle: FraudModelBundle, row: dict) -> list[tuple[str, float]] | None:
    try:
        import shap  # optional dependency
        from pandas import DataFrame

        X = DataFrame([{k: row.get(k, 0) for k in bundle.features}])
        explainer = shap.Explainer(bundle.model.predict_proba, X)
        vals = explainer(X)
        contrib = vals.values[0][:, 1] if vals.values.ndim == 3 else vals.values[0]
        pairs = sorted(zip(bundle.features, np.asarray(contrib).tolist()),
                       key=lambda t: -abs(t[1]))
        return [(f, float(c)) for f, c in pairs[:5]]
    except Exception:
        return None


def _ml_level(probability: float, threshold: float) -> str:
    if probability >= threshold:
        return "HIGH"
    if probability >= max(threshold / 2, 0.15):
        return "MEDIUM"
    return "LOW"


def predict_return(row: dict) -> dict:
    """Full dual-engine prediction for one return's feature dict."""
    rule: RiskResult = evaluate_return(row)
    bundle = load_model()

    out: dict = {
        "rule_engine": {
            "name": rule.engine_name,
            "version": rule.engine_version,
            "score": rule.score,
            "level": rule.level,
            "reasons": rule.reasons,
            "triggered_rules": rule.triggered,
            "message": rule.message,
        },
        "ml_model": None,
    }

    if bundle is not None:
        proba = bundle.predict_proba(row)
        shap_signals = _shap_signals(bundle, row)
        if shap_signals is not None:
            explanation, expl_type = shap_signals, "shap"
        elif bundle.name == "logistic_regression":
            explanation, expl_type = _lr_contributions(bundle, row), "per_instance_coefficients"
        else:
            explanation, expl_type = _tree_signals(bundle, row), "global_feature_importance"
        out["ml_model"] = {
            "name": bundle.name,
            "trained_at": bundle.trained_at,
            "probability": round(proba, 4),
            "decision_threshold": bundle.threshold,
            "prediction": "SUSPICIOUS" if proba >= bundle.threshold else "NOT_SUSPICIOUS",
            "level": _ml_level(proba, bundle.threshold),
            "top_signals": [{"feature": f, "contribution": round(v, 4)}
                            for f, v in (explanation or [])],
            "explanation_type": expl_type,
        }
    return out
