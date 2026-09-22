"""Tests for authentication and authorization logic."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.app.core.security import create_access_token, decode_token, hash_password, verify_password


def test_password_hashing():
    raw_password = "SecretPassword123"
    hashed = hash_password(raw_password)
    assert hashed != raw_password
    assert verify_password(raw_password, hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_jwt_token_generation_and_decoding():
    username = "testuser"
    role = "ANALYST"
    token = create_access_token(username=username, role=role, expires_minutes=60)
    payload = decode_token(token)
    assert payload["sub"] == username
    assert payload["role"] == role


def test_login_endpoint(client: TestClient, analyst_user):
    response = client.post("/api/auth/login", json={"username": "testanalyst", "password": "analyst123"})
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["username"] == "testanalyst"
    assert data["user"]["role"] == "ANALYST"


def test_login_invalid_credentials(client: TestClient, analyst_user):
    response = client.post("/api/auth/login", json={"username": "testanalyst", "password": "wrongpassword"})
    assert response.status_code == 401


def test_get_current_user_profile(client: TestClient, analyst_token: str):
    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {analyst_token}"})
    assert response.status_code == 200
    data = response.json()
    assert data["username"] == "testanalyst"
    assert data["role"] == "ANALYST"


def test_register_user_as_admin(client: TestClient, admin_token: str):
    payload = {
        "username": "newanalyst",
        "password": "Password123!",
        "email": "newanalyst@test.com",
        "role": "ANALYST",
    }
    response = client.post("/api/auth/register", json=payload, headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200
    data = response.json()
    assert data["username"] == "newanalyst"
    assert data["role"] == "ANALYST"


def test_register_user_forbidden_for_analyst(client: TestClient, analyst_token: str):
    payload = {
        "username": "unauthorizeduser",
        "password": "Password123!",
        "role": "ANALYST",
    }
    response = client.post("/api/auth/register", json=payload, headers={"Authorization": f"Bearer {analyst_token}"})
    assert response.status_code == 403
