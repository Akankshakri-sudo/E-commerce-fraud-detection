"""Application configuration via environment variables (.env supported)."""
from __future__ import annotations

import os

try:  # pydantic-settings v2
    from pydantic_settings import BaseSettings

    class Settings(BaseSettings):
        DATABASE_URL: str = "sqlite:///data/processed/fraud_platform.db"
        SECRET_KEY: str = "dev-secret-change-me"
        ALGORITHM: str = "HS256"
        ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
        CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"
        RISK_CONFIG_PATH: str = ""
        ML_MODELS_DIR: str = "ml_models"

        SEED_ADMIN_USERNAME: str = "admin"
        SEED_ADMIN_PASSWORD: str = "admin123"
        SEED_ANALYST_USERNAME: str = "analyst"
        SEED_ANALYST_PASSWORD: str = "analyst123"
        SEED_INVESTIGATOR_USERNAME: str = "investigator"
        SEED_INVESTIGATOR_PASSWORD: str = "investigator123"

        class Config:
            env_file = ".env"
            extra = "ignore"
except ImportError:  # minimal fallback
    class Settings:  # type: ignore
        def __init__(self):
            self.DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///data/processed/fraud_platform.db")
            self.SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")
            self.ALGORITHM = os.environ.get("ALGORITHM", "HS256")
            self.ACCESS_TOKEN_EXPIRE_MINUTES = int(os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", 480))
            self.CORS_ORIGINS = os.environ.get("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000")
            self.RISK_CONFIG_PATH = os.environ.get("RISK_CONFIG_PATH", "")
            self.ML_MODELS_DIR = os.environ.get("ML_MODELS_DIR", "ml_models")
            for role in ("ADMIN", "ANALYST", "INVESTIGATOR"):
                setattr(self, f"SEED_{role}_USERNAME", os.environ.get(f"SEED_{role}_USERNAME", role.lower()))
                setattr(self, f"SEED_{role}_PASSWORD", os.environ.get(f"SEED_{role}_PASSWORD", f"{role.lower()}123"))


settings = Settings()
