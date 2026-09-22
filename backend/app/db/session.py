"""Database session management. URL comes from DATABASE_URL (see .env.example)."""
from __future__ import annotations

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
DEFAULT_DB = "sqlite:///data/processed/fraud_platform.db"


def get_database_url() -> str:
    return os.environ.get("DATABASE_URL", DEFAULT_DB)


def make_engine(url: str | None = None, **kwargs):
    url = url or get_database_url()
    if url.startswith("sqlite"):
        kwargs.setdefault("connect_args", {"check_same_thread": False})
    return create_engine(url, **kwargs)


engine = make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> "Session":
    """FastAPI dependency."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
