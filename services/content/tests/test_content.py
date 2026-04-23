"""Content service tests."""
import pytest
import os
os.environ.setdefault("COGNITO_USER_POOL_ID", "test-pool")
os.environ.setdefault("COGNITO_CLIENT_ID", "test-client")
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://socialadmin:localtest@localhost:5432/social_db")
os.environ.setdefault("USE_LOCALSTACK", "true")
os.environ.setdefault("S3_BUCKET_MEDIA", "socialplatform-dev-media-000000000000")
os.environ.setdefault("CDN_DOMAIN", "localhost:4566")

from httpx import AsyncClient, ASGITransport
from unittest.mock import patch, MagicMock, AsyncMock

from app.main import app


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


def mock_user():
    from shared.auth import CurrentUser
    return CurrentUser(sub="user-123", email="test@example.com", groups=[])


@pytest.mark.asyncio
async def test_health(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["service"] == "content"


@pytest.mark.asyncio
async def test_create_post_requires_auth(client):
    resp = await client.post("/api/v1/posts", json={"body": "Hello world"})
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_presign_bad_content_type(client):
    with patch("app.api.media.get_current_user", return_value=mock_user()):
        resp = await client.post("/api/v1/media/presign", json={
            "content_type": "application/exe",
            "filename": "evil.exe",
        })
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_presign_valid_image(client):
    mock_s3 = MagicMock()
    mock_s3.generate_presigned_url.return_value = "https://s3.example.com/presigned"

    with patch("app.api.media.get_current_user", return_value=mock_user()), \
         patch("app.api.media._s3_client", return_value=mock_s3):
        resp = await client.post("/api/v1/media/presign", json={
            "content_type": "image/jpeg",
            "filename": "photo.jpg",
        })
    assert resp.status_code == 200
    data = resp.json()
    assert "upload_url" in data
    assert "object_key" in data
    assert data["object_key"].startswith("uploads/user-123/")
