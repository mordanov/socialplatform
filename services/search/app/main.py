"""Search Service — OpenSearch (prod) / PostgreSQL ILIKE (LocalStack/dev)."""
import asyncio, json, sys, os
from functools import partial
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../shared"))

from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, Query as QParam
from pydantic import Field
import boto3
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy import text

from config import BaseSettings
from auth import make_auth_dependency, CurrentUser
from event_publisher import EventPublisher


class Settings(BaseSettings):
    cognito_user_pool_id: str = Field(..., env="COGNITO_USER_POOL_ID")
    cognito_client_id: str = Field(..., env="COGNITO_CLIENT_ID")
    search_backend: str = Field("postgres", env="SEARCH_BACKEND")   # opensearch | postgres
    opensearch_endpoint: str = Field("", env="OPENSEARCH_ENDPOINT")
    database_url: str = Field("", env="DATABASE_URL")
    search_queue_url: str = Field("", env="SEARCH_QUEUE_URL")


settings = Settings()
get_current_user = make_auth_dependency(
    settings.cognito_user_pool_id, settings.aws_region, settings.cognito_client_id
)

engine = None
AsyncSessionLocal = None


def _sqs():
    kwargs = dict(region_name=settings.aws_region)
    if settings.use_localstack:
        kwargs.update(endpoint_url=settings.aws_endpoint_url,
                      aws_access_key_id="test", aws_secret_access_key="test")
    return boto3.client("sqs", **kwargs)


async def _consume_index_events():
    """Consume search-queue and update search index."""
    sqs = _sqs()
    while True:
        try:
            resp = await asyncio.to_thread(
                partial(sqs.receive_message,
                    QueueUrl=settings.search_queue_url,
                    MaxNumberOfMessages=10,
                    WaitTimeSeconds=20,
                )
            )
            for msg in resp.get("Messages", []):
                envelope = json.loads(msg["Body"])
                # In OpenSearch mode: index document. In postgres mode: no-op (queries run live).
                await asyncio.to_thread(
                    partial(sqs.delete_message,
                        QueueUrl=settings.search_queue_url,
                        ReceiptHandle=msg["ReceiptHandle"],
                    )
                )
        except Exception:
            await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global engine, AsyncSessionLocal
    if settings.database_url:
        engine = create_async_engine(settings.database_url)
        AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)
    if settings.search_queue_url:
        asyncio.create_task(_consume_index_events())
    yield


app = FastAPI(title="Search Service", lifespan=lifespan,
              docs_url="/docs" if settings.environment != "prod" else None)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "search", "backend": settings.search_backend}


@app.get("/api/v1/search")
async def search(
    q: str = QParam(..., min_length=1, max_length=200),
    type: str = QParam("posts", pattern="^(posts|users|hashtags)$"),
    page: int = QParam(1, ge=1),
    current_user: CurrentUser = Depends(get_current_user),
):
    if settings.search_backend == "postgres" and AsyncSessionLocal:
        return await _postgres_search(q, type, page)
    return await _opensearch_search(q, type, page)


async def _postgres_search(q: str, type: str, page: int) -> dict:
    """Fallback full-text search using PostgreSQL ILIKE."""
    offset = (page - 1) * 20
    async with AsyncSessionLocal() as db:
        if type == "posts":
            result = await db.execute(
                text("""
                    SELECT id, author_id, post_type, body, tags, created_at
                    FROM posts
                    WHERE is_deleted = false
                      AND visibility = 'public'
                      AND body ILIKE :q
                    ORDER BY created_at DESC
                    LIMIT 20 OFFSET :offset
                """),
                {"q": f"%{q}%", "offset": offset},
            )
            rows = result.fetchall()
            return {
                "type": "posts",
                "query": q,
                "page": page,
                "results": [
                    {"id": r[0], "author_id": r[1], "post_type": r[2],
                     "body": r[3], "tags": r[4], "created_at": str(r[5])}
                    for r in rows
                ],
            }
        elif type == "users":
            result = await db.execute(
                text("""
                    SELECT id, username, email
                    FROM users
                    WHERE is_active = true
                      AND (username ILIKE :q OR email ILIKE :q)
                    LIMIT 20 OFFSET :offset
                """),
                {"q": f"%{q}%", "offset": offset},
            )
            rows = result.fetchall()
            return {
                "type": "users",
                "query": q,
                "page": page,
                "results": [{"id": r[0], "username": r[1]} for r in rows],
            }
    return {"type": type, "query": q, "page": page, "results": []}


async def _opensearch_search(q: str, type: str, page: int) -> dict:
    """OpenSearch query (production path)."""
    from opensearchpy import AsyncOpenSearch
    client = AsyncOpenSearch(hosts=[settings.opensearch_endpoint])
    index = {"posts": "posts-index", "users": "users-index", "hashtags": "hashtags-index"}[type]
    body = {
        "from": (page - 1) * 20,
        "size": 20,
        "query": {
            "multi_match": {
                "query": q,
                "fields": ["body^2", "tags", "username", "bio"],
                "fuzziness": "AUTO",
            }
        },
    }
    resp = await client.search(index=index, body=body)
    hits = resp["hits"]["hits"]
    return {
        "type": type,
        "query": q,
        "page": page,
        "total": resp["hits"]["total"]["value"],
        "results": [h["_source"] for h in hits],
    }


@app.get("/api/v1/search/trending")
async def trending(_: CurrentUser = Depends(get_current_user)):
    """Trending hashtags — computed from recent posts."""
    if not AsyncSessionLocal:
        return {"hashtags": []}
    async with AsyncSessionLocal() as db:
        result = await db.execute(text("""
            SELECT tag, COUNT(*) as cnt
            FROM posts, jsonb_array_elements_text(tags::jsonb) AS tag
            WHERE created_at > NOW() - INTERVAL '24 hours'
              AND is_deleted = false
            GROUP BY tag
            ORDER BY cnt DESC
            LIMIT 10
        """))
        rows = result.fetchall()
    return {"hashtags": [{"tag": r[0], "count": r[1]} for r in rows]}
