"""Like Service — DynamoDB + Redis counter."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../shared"))

from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import Field
import boto3
import redis.asyncio as aioredis

from config import BaseSettings
from auth import make_auth_dependency, CurrentUser
from event_publisher import EventPublisher


class Settings(BaseSettings):
    cognito_user_pool_id: str = Field(..., env="COGNITO_USER_POOL_ID")
    cognito_client_id: str = Field(..., env="COGNITO_CLIENT_ID")
    likes_table: str = Field("socialplatform-dev-likes", env="LIKES_TABLE")


settings = Settings()
get_current_user = make_auth_dependency(
    settings.cognito_user_pool_id, settings.aws_region, settings.cognito_client_id
)
publisher = EventPublisher(settings, "like")
redis_client: aioredis.Redis = None


def _ddb():
    kwargs = dict(region_name=settings.aws_region)
    if settings.use_localstack:
        kwargs.update(endpoint_url=settings.aws_endpoint_url,
                      aws_access_key_id="test", aws_secret_access_key="test")
    return boto3.client("dynamodb", **kwargs)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global redis_client
    redis_client = await aioredis.from_url(settings.redis_url, decode_responses=True)
    yield
    await redis_client.aclose()


app = FastAPI(title="Like Service", lifespan=lifespan,
              docs_url="/docs" if settings.environment != "prod" else None)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/health")
async def health():
    return {"status": "ok", "service": "like"}


@app.post("/api/v1/posts/{post_id}/like", status_code=201)
async def like_post(post_id: str, current_user: CurrentUser = Depends(get_current_user)):
    ddb = _ddb()
    try:
        ddb.put_item(
            TableName=settings.likes_table,
            Item={
                "post_id": {"S": post_id},
                "user_id": {"S": current_user.sub},
            },
            ConditionExpression="attribute_not_exists(post_id)",
        )
    except ddb.exceptions.ConditionalCheckFailedException:
        raise HTTPException(status_code=409, detail="Already liked")

    # Increment Redis counter
    await redis_client.incr(f"likes:{post_id}")

    publisher.publish(settings.notification_queue_url, "post.liked", {
        "post_id": post_id,
        "liker_id": current_user.sub,
    })
    publisher.publish(settings.analytics_queue_url, "post.liked", {
        "post_id": post_id, "user_id": current_user.sub
    })
    return {"post_id": post_id, "liked": True}


@app.delete("/api/v1/posts/{post_id}/like", status_code=204)
async def unlike_post(post_id: str, current_user: CurrentUser = Depends(get_current_user)):
    ddb = _ddb()
    ddb.delete_item(
        TableName=settings.likes_table,
        Key={"post_id": {"S": post_id}, "user_id": {"S": current_user.sub}},
    )
    await redis_client.decr(f"likes:{post_id}")
    return None


@app.get("/api/v1/posts/{post_id}/likes/count")
async def like_count(post_id: str, _: CurrentUser = Depends(get_current_user)):
    count = await redis_client.get(f"likes:{post_id}")
    if count is None:
        # Cold start: count from DynamoDB
        ddb = _ddb()
        resp = ddb.query(
            TableName=settings.likes_table,
            KeyConditionExpression="post_id = :pid",
            ExpressionAttributeValues={":pid": {"S": post_id}},
            Select="COUNT",
        )
        count = resp["Count"]
        await redis_client.set(f"likes:{post_id}", count)
    return {"post_id": post_id, "count": int(count)}


@app.get("/api/v1/posts/{post_id}/likes/me")
async def did_i_like(post_id: str, current_user: CurrentUser = Depends(get_current_user)):
    ddb = _ddb()
    resp = ddb.get_item(
        TableName=settings.likes_table,
        Key={"post_id": {"S": post_id}, "user_id": {"S": current_user.sub}},
    )
    return {"post_id": post_id, "liked": "Item" in resp}
