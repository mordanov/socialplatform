"""Auth service integration tests."""
import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import patch, AsyncMock

from app.main import app


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.mark.asyncio
async def test_health(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_register_success(client):
    mock_result = {"cognito_sub": "test-sub-123"}
    with patch("app.api.register_user", return_value=mock_result):
        resp = await client.post("/api/v1/auth/register", json={
            "email": "test@example.com",
            "username": "testuser",
            "password": "SecurePass1",
            "given_name": "Test",
            "family_name": "User",
        })
    assert resp.status_code == 201
    data = resp.json()
    assert data["email"] == "test@example.com"
    assert data["username"] == "testuser"


@pytest.mark.asyncio
async def test_register_invalid_username(client):
    resp = await client.post("/api/v1/auth/register", json={
        "email": "test@example.com",
        "username": "bad username!",
        "password": "SecurePass1",
        "given_name": "Test",
        "family_name": "User",
    })
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_login_success(client):
    mock_tokens = {
        "access_token": "fake-access",
        "id_token": "fake-id",
        "refresh_token": "fake-refresh",
        "expires_in": 3600,
    }
    with patch("app.api.login_user", return_value=mock_tokens):
        resp = await client.post("/api/v1/auth/login", json={
            "email": "test@example.com",
            "password": "SecurePass1",
        })
    assert resp.status_code == 200
    assert resp.json()["token_type"] == "Bearer"


@pytest.mark.asyncio
async def test_login_wrong_password(client):
    from fastapi import HTTPException
    with patch("app.api.login_user", side_effect=HTTPException(status_code=401, detail="Invalid credentials")):
        resp = await client.post("/api/v1/auth/login", json={
            "email": "test@example.com",
            "password": "wrongpassword",
        })
    assert resp.status_code == 401
