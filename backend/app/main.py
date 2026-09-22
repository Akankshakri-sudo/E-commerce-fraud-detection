"""FastAPI Main Application Entry Point."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.routes import (analytics, auth, customers, dashboard,
                                    fraud, fraud_cases, products, returns)
from backend.app.core.config import settings
from backend.app.db.session import SessionLocal, engine
from backend.app.models.entities import Base
from backend.app.services.services import AuthService


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Ensure database tables exist
    Base.metadata.create_all(bind=engine)
    # Seed default users
    db = SessionLocal()
    try:
        auth_service = AuthService(db)
        auth_service.ensure_seed_users()
    finally:
        db.close()
    yield


app = FastAPI(
    title="E-Commerce Return Fraud Detection & Analytics Platform",
    description="Analytics-first decision-support platform for identifying and investigating abusive or mismatched product returns.",
    version="1.0.0",
    lifespan=lifespan,
)

# Configure CORS
origins = [origin.strip() for origin in settings.CORS_ORIGINS.split(",") if origin.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins if origins else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API Routers under /api prefix
app.include_router(auth.router, prefix="/api")
app.include_router(dashboard.router, prefix="/api")
app.include_router(returns.router, prefix="/api")
app.include_router(customers.router, prefix="/api")
app.include_router(fraud_cases.router, prefix="/api")
app.include_router(products.router, prefix="/api")
app.include_router(analytics.router, prefix="/api")
app.include_router(fraud.router, prefix="/api")


@app.get("/api/health", tags=["Health"])
def health_check():
    return {
        "status": "healthy",
        "service": "E-Commerce Return Fraud Analytics Platform API",
        "version": "1.0.0",
    }
