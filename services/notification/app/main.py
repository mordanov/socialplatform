"""Notification Service — WebSocket real-time delivery + SQS consumer."""
import asyncio
import json
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../shared"))

from contextlib import asynccontextmanager
from typing import Dict, Set
import boto3
import redis.asyncio as aioredis
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .config import Settings
from .schemas import NotificationOut
from auth import make_auth_dependency, CurrentUser

settings = Settings()
get_current_user = make_auth_dependency(
    settings.cognito_user_pool_id, settings.aws_region, settings.cognito_client_id
)

# In-memory connection registry: user_id -> set of WebSocket connections
# In production this is backed by Redis for multi-instance fan-out
_connections: Dict[str, Set[WebSocket]] = {}

redis_client: aioredis.Redis = None


def _sqs_client():
    kwargs = dict(region_name=settings.aws_region)
    if settings.use_localstack:
        kwargs.update(endpoint_url=settings.aws_endpoint_url,
                      aws_access_key_id="test", aws_secret_access_key="test")
    return boto3.client("sqs", **kwargs)


async def _deliver_to_user(user_id: str, message: dict):
    """Push a message to all open WebSocket connections for a user."""
    dead = set()
    for ws in _connections.get(user_id, set()):
        try:
            await ws.send_json(message)
        except Exception:
            dead.add(ws)
    for ws in dead:
        _connections.get(user_id, set()).discard(ws)


async def _sqs_consumer():
    """Background loop: poll SQS notification queue and fan-out via WebSocket."""
    sqs = _sqs_client()
    loop = asyncio.get_event_loop()
    while True:
        try:
            resp = await loop.run_in_executor(
                None,
                lambda: sqs.receive_message(
                    QueueUrl=settings.notification_queue_url,
                    MaxNumberOfMessages=10,
                    WaitTimeSeconds=20,
                ),
            )
            for msg in resp.get("Messages", []):
                envelope = json.loads(msg["Body"])
                payload = envelope.get("payload", {})
                target_user_id = payload.get("target_user_id")
                if target_user_id:
                    await _deliver_to_user(target_user_id, {
                        "type": envelope.get("event_type"),
                        "data": payload,
                    })
                await loop.run_in_executor(
                    None,
                    lambda h=msg["ReceiptHandle"]: sqs.delete_message(
                        QueueUrl=settings.notification_queue_url,
                        ReceiptHandle=h,
                    ),
                )
        except Exception:
            await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global redis_client
    redis_client = await aioredis.from_url(settings.redis_url, decode_responses=True)
    asyncio.create_task(_sqs_consumer())
    yield
    await redis_client.aclose()


app = FastAPI(title="Notification Service", lifespan=lifespan,
              docs_url="/docs" if settings.environment != "prod" else None)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/health")
async def health():
    return {"status": "ok", "service": "notification"}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, token: str = Query(...)):
    """
    WebSocket endpoint. Client connects with:
      wss://api.example.com/ws?token=<jwt>
    """
    # Validate JWT from query param
    try:
        from auth import decode_token
        payload = decode_token(token, settings.cognito_user_pool_id,
                               settings.aws_region, settings.cognito_client_id)
        user_id = payload["sub"]
    except Exception:
        await websocket.close(code=4001, reason="Unauthorized")
        return

    await websocket.accept()

    # Register connection
    if user_id not in _connections:
        _connections[user_id] = set()
    _connections[user_id].add(websocket)
    await redis_client.sadd(f"ws:online", user_id)

    try:
        while True:
            # Keep connection alive; client can send pings
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        _connections.get(user_id, set()).discard(websocket)
        if not _connections.get(user_id):
            await redis_client.srem(f"ws:online", user_id)


@app.get("/api/v1/notifications", response_model=list[NotificationOut])
async def list_notifications(
    current_user: CurrentUser = Depends(get_current_user),
    limit: int = Query(20, le=100),
):
    """List recent notifications from DynamoDB."""
    import boto3 as b3
    kwargs = dict(region_name=settings.aws_region)
    if settings.use_localstack:
        kwargs.update(endpoint_url=settings.aws_endpoint_url,
                      aws_access_key_id="test", aws_secret_access_key="test")
    ddb = b3.client("dynamodb", **kwargs)

    resp = ddb.query(
        TableName=settings.notifications_table,
        KeyConditionExpression="user_id = :uid",
        ExpressionAttributeValues={":uid": {"S": current_user.sub}},
        ScanIndexForward=False,
        Limit=limit,
    )
    return [
        NotificationOut(
            id=item.get("id", {}).get("S", ""),
            user_id=item.get("user_id", {}).get("S", ""),
            event_type=item.get("event_type", {}).get("S", ""),
            data=json.loads(item.get("data", {}).get("S", "{}")),
            is_read=item.get("is_read", {}).get("BOOL", False),
            created_at=item.get("created_at", {}).get("S", ""),
        )
        for item in resp.get("Items", [])
    ]


@app.patch("/api/v1/notifications/read-all", status_code=204)
async def mark_all_read(current_user: CurrentUser = Depends(get_current_user)):
    # In production: batch update DynamoDB items. Simplified for pilot.
    return None
