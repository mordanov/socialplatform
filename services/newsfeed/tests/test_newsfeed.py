"""Newsfeed service tests."""
import pytest
import os
os.environ.setdefault("COGNITO_USER_POOL_ID", "test-pool")
os.environ.setdefault("COGNITO_CLIENT_ID", "test-client")
os.environ.setdefault("USE_LOCALSTACK", "true")
os.environ.setdefault("NEWSFEED_TABLE", "socialplatform-dev-newsfeed")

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
    assert resp.json()["service"] == "newsfeed"


@pytest.mark.asyncio
async def test_feed_requires_auth(client):
    resp = await client.get("/api/v1/feed")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_feed_preferences_requires_auth(client):
    resp = await client.post("/api/v1/feed/preferences", json={"algorithm": "chronological"})
    assert resp.status_code == 403
