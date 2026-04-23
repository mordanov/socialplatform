"""Search service tests."""
import pytest
import os
os.environ.setdefault("COGNITO_USER_POOL_ID", "test-pool")
os.environ.setdefault("COGNITO_CLIENT_ID", "test-client")
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://socialadmin:localtest@localhost:5432/social_db")
os.environ.setdefault("USE_LOCALSTACK", "true")
os.environ.setdefault("SEARCH_BACKEND", "postgres")

from httpx import AsyncClient, ASGITransport
from app.main import app


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.mark.asyncio
async def test_health(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["service"] == "search"
    assert data["backend"] == "postgres"


@pytest.mark.asyncio
async def test_search_requires_auth(client):
    resp = await client.get("/api/v1/search?q=hello")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_search_rejects_empty_query(client):
    resp = await client.get("/api/v1/search?q=")
    assert resp.status_code in (403, 422)


@pytest.mark.asyncio
async def test_search_rejects_invalid_type(client):
    resp = await client.get("/api/v1/search?q=hello&type=invalid")
    assert resp.status_code in (403, 422)
