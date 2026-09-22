"""API routes package."""
from backend.app.api.routes import (analytics, auth, customers, dashboard,
                                    fraud, fraud_cases, products, returns)

__all__ = [
    "auth",
    "dashboard",
    "returns",
    "customers",
    "fraud_cases",
    "products",
    "analytics",
    "fraud",
]
