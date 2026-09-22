"""Pytest fixtures for backend tests."""
from __future__ import annotations

import os
import sys
from typing import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from backend.app.core.deps import get_db
from backend.app.core.security import create_access_token, hash_password
from backend.app.main import app
from backend.app.models.entities import Base, User

# Use an in-memory SQLite DB for fast testing
TEST_DATABASE_URL = "sqlite:///:memory:"


@pytest.fixture(scope="session")
def test_engine():
    engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    return engine


@pytest.fixture(scope="function")
def db_session(test_engine) -> Generator[Session, None, None]:
    connection = test_engine.connect()
    transaction = connection.begin()
    session_factory = sessionmaker(bind=connection, autoflush=False, expire_on_commit=False)
    session = session_factory()

    yield session

    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture(scope="function")
def client(db_session: Session) -> Generator[TestClient, None, None]:
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture(scope="function")
def admin_user(db_session: Session) -> User:
    user = User(username="testadmin", email="admin@test.com", hashed_password=hash_password("admin123"), role="ADMIN")
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture(scope="function")
def analyst_user(db_session: Session) -> User:
    user = User(username="testanalyst", email="analyst@test.com", hashed_password=hash_password("analyst123"), role="ANALYST")
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture(scope="function")
def investigator_user(db_session: Session) -> User:
    user = User(username="testinvestigator", email="investigator@test.com", hashed_password=hash_password("investigator123"), role="INVESTIGATOR")
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture(scope="function")
def admin_token(admin_user: User) -> str:
    return create_access_token(username=admin_user.username, role=admin_user.role)


@pytest.fixture(scope="function")
def analyst_token(analyst_user: User) -> str:
    return create_access_token(username=analyst_user.username, role=analyst_user.role)


@pytest.fixture(scope="function")
def investigator_token(investigator_user: User) -> str:
    return create_access_token(username=investigator_user.username, role=investigator_user.role)
