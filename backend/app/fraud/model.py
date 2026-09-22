"""Model registry: loads the trained fraud model produced by
analytics/src/fraud/train.py (ml_models/fraud_model.joblib)."""
from __future__ import annotations

import os
from functools import lru_cache

import joblib

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
MODELS_DIR = os.environ.get("ML_MODELS_DIR", os.path.join(ROOT, "ml_models"))
MODEL_PATH = os.path.join(MODELS_DIR, "fraud_model.joblib")


class FraudModelBundle:
    """Thin wrapper around the persisted sklearn pipeline + metadata."""

    def __init__(self, bundle: dict):
        self.model = bundle["model"]
        self.name = bundle.get("model_name", "unknown")
        self.features: list[str] = bundle["features"]
        self.threshold: float = bundle.get("threshold", 0.5)
        self.trained_at = bundle.get("trained_at")

    def predict_proba(self, feature_row: dict) -> float:
        import pandas as pd

        X = pd.DataFrame([{k: feature_row.get(k, 0) for k in self.features}])
        return float(self.model.predict_proba(X)[:, 1][0])

    @property
    def classifier(self):
        return self.model.named_steps.get("clf")


@lru_cache(maxsize=1)
def load_model() -> FraudModelBundle | None:
    """Returns None when no model has been trained yet - the API still works
    with the rule engine alone (ML is an enhancement, not a dependency)."""
    if not os.path.exists(MODEL_PATH):
        return None
    return FraudModelBundle(joblib.load(MODEL_PATH))
