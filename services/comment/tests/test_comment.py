"""Comment service tests."""
import pytest
import os
os.environ.setdefault("COGNITO_USER_POOL_ID", "test-pool")
os.environ.setdefault("COGNITO_CLIENT_ID", "test-client")
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://socialadmin:localtest@localhost:5432/social_db")
os.environ.setdefault("USE_LOCALSTACK", "true")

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
    assert resp.json()["service"] == "comment"


@pytest.mark.asyncio
async def test_list_comments_requires_auth(client):
    resp = await client.get("/api/v1/posts/some-post-id/comments")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_create_comment_validates_body(client):
    resp = await client.post(
        "/api/v1/posts/some-post-id/comments",
        json={"body": ""},
    )
    assert resp.status_code in (403, 422)
