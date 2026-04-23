"""Newsfeed Service — fan-out-on-write to DynamoDB, Redis cache."""
import asyncio, json, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../shared"))

from contextlib import asynccontextmanager
from datetime import datetime, timezone, timedelta
from fastapi import FastAPI, Depends, Query as QParam
from fastapi.middleware.cors import CORSMiddleware
from pydantic import Field, BaseModel
import boto3
import redis.asyncio as aioredis

from config import BaseSettings
from auth import make_auth_dependency, CurrentUser

FEED_CACHE_TTL = 300  # 5 minutes


class Settings(BaseSettings):
    cognito_user_pool_id: str = Field(..., env="COGNITO_USER_POOL_ID")
    cognito_client_id: str = Field(..., env="COGNITO_CLIENT_ID")
    newsfeed_table: str = Field("socialplatform-dev-newsfeed", env="NEWSFEED_TABLE")
    newsfeed_queue_url: str = Field("", env="NEWSFEED_QUEUE_URL")


settings = Settings()
get_current_user = make_auth_dependency(
    settings.cognito_user_pool_id, settings.aws_region, settings.cognito_client_id
)
redis_client: aioredis.Redis = None


def _ddb():
    kwargs = dict(region_name=settings.aws_region)
    if settings.use_localstack:
        kwargs.update(endpoint_url=settings.aws_endpoint_url,
                      aws_access_key_id="test", aws_secret_access_key="test")
    return boto3.client("dynamodb", **kwargs)


def _sqs():
    kwargs = dict(region_name=settings.aws_region)
    if settings.use_localstack:
        kwargs.update(endpoint_url=settings.aws_endpoint_url,
                      aws_access_key_id="test", aws_secret_access_key="test")
    return boto3.client("sqs", **kwargs)


async def _fanout_worker():
    """Consume post.created events and write to followers' feeds."""
    sqs = _sqs()
    ddb = _ddb()
    while True:
        try:
            resp = sqs.receive_message(
                QueueUrl=settings.newsfeed_queue_url,
                MaxNumberOfMessages=10,
                WaitTimeSeconds=20,
            )
            for msg in resp.get("Messages", []):
                envelope = json.loads(msg["Body"])
                payload = envelope.get("payload", {})
                post_id = payload.get("post_id")
                author_id = payload.get("author_id")

                if post_id and author_id:
                    # In production: fetch follower list from Profile service or DB
                    # For pilot: write to author's own feed as demonstration
                    ttl = int((datetime.now(timezone.utc) + timedelta(days=30)).timestamp())
                    ddb.put_item(
                        TableName=settings.newsfeed_table,
                        Item={
                            "user_id": {"S": author_id},
                            "created_at": {"S": payload.get("created_at", datetime.now(timezone.utc).isoformat())},
                            "post_id": {"S": post_id},
                            "post_type": {"S": payload.get("post_type", "text")},
                            "author_id": {"S": author_id},
                            "ttl": {"N": str(ttl)},
                        },
                    )
                    # Invalidate feed cache for this user
                    if redis_client:
                        await redis_client.delete(f"feed:{author_id}")

                sqs.delete_message(
                    QueueUrl=settings.newsfeed_queue_url,
                    ReceiptHandle=msg["ReceiptHandle"],
                )
        except Exception:
            await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global redis_client
    redis_client = await aioredis.from_url(settings.redis_url, decode_responses=True)
    if settings.newsfeed_queue_url:
        asyncio.create_task(_fanout_worker())
    yield
    await redis_client.aclose()


app = FastAPI(title="Newsfeed Service", lifespan=lifespan,
              docs_url="/docs" if settings.environment != "prod" else None)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/health")
async def health():
    return {"status": "ok", "service": "newsfeed"}


@app.get("/api/v1/feed")
async def get_feed(
    cursor: str = QParam(None),
    limit: int = QParam(20, ge=1, le=50),
    current_user: CurrentUser = Depends(get_current_user),
):
    cache_key = f"feed:{current_user.sub}"
    if not cursor and redis_client:
        cached = await redis_client.get(cache_key)
        if cached:
            return json.loads(cached)

    ddb = _ddb()
    kwargs = dict(
        TableName=settings.newsfeed_table,
        KeyConditionExpression="user_id = :uid",
        ExpressionAttributeValues={":uid": {"S": current_user.sub}},
        ScanIndexForward=False,
        Limit=limit,
    )
    if cursor:
        kwargs["ExclusiveStartKey"] = {
            "user_id": {"S": current_user.sub},
            "created_at": {"S": cursor},
        }

    resp = ddb.query(**kwargs)
    items = resp.get("Items", [])
    next_cursor = None
    if "LastEvaluatedKey" in resp:
        next_cursor = resp["LastEvaluatedKey"]["created_at"]["S"]

    result = {
        "feed": [
            {
                "post_id": i["post_id"]["S"],
                "post_type": i["post_type"]["S"],
                "author_id": i["author_id"]["S"],
                "created_at": i["created_at"]["S"],
            }
            for i in items
        ],
        "next_cursor": next_cursor,
    }

    if not cursor and redis_client:
        await redis_client.setex(cache_key, FEED_CACHE_TTL, json.dumps(result))

    return result


class FeedPreferences(BaseModel):
    algorithm: str = "chronological"  # chronological | algorithmic


@app.post("/api/v1/feed/preferences", status_code=204)
async def set_feed_preferences(
    body: FeedPreferences,
    current_user: CurrentUser = Depends(get_current_user),
):
    if redis_client:
        await redis_client.set(f"feed:pref:{current_user.sub}", body.algorithm)
    return None
