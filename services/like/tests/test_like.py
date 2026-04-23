"""Like service tests."""
import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import patch, MagicMock

# Import app after patching settings
import os
os.environ.setdefault("COGNITO_USER_POOL_ID", "test-pool")
os.environ.setdefault("COGNITO_CLIENT_ID", "test-client")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379")
os.environ.setdefault("LIKES_TABLE", "socialplatform-dev-likes")
os.environ.setdefault("USE_LOCALSTACK", "true")

from app.main import app


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.mark.asyncio
async def test_health(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["service"] == "like"
