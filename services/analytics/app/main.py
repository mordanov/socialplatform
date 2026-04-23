"""Analytics Service — event ingestion + metrics API."""
import asyncio, json, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../shared"))

from contextlib import asynccontextmanager
from datetime import datetime, timezone, timedelta
from fastapi import FastAPI, Depends, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import boto3
import redis.asyncio as aioredis

from .config import Settings
from .database import init_db, AsyncSessionLocal
from .models import AnalyticsEvent, DailyMetric
from auth import make_auth_dependency, CurrentUser
from sqlalchemy import select, func, text

settings = Settings()
get_current_user = make_auth_dependency(
    settings.cognito_user_pool_id, settings.aws_region, settings.cognito_client_id
)
redis_client: aioredis.Redis = None


def require_admin(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user


def _sqs():
    kwargs = dict(region_name=settings.aws_region)
    if settings.use_localstack:
        kwargs.update(endpoint_url=settings.aws_endpoint_url,
                      aws_access_key_id="test", aws_secret_access_key="test")
    return boto3.client("sqs", **kwargs)


async def _ingest_events():
    """Background SQS consumer for analytics events."""
    sqs = _sqs()
    while True:
        try:
            resp = sqs.receive_message(
                QueueUrl=settings.analytics_queue_url,
                MaxNumberOfMessages=10,
                WaitTimeSeconds=20,
            )
            msgs = resp.get("Messages", [])
            if msgs:
                async with AsyncSessionLocal() as db:
                    for msg in msgs:
                        envelope = json.loads(msg["Body"])
                        event = AnalyticsEvent(
                            event_type=envelope.get("event_type", "unknown"),
                            producer_service=envelope.get("producer_service", ""),
                            payload=envelope.get("payload", {}),
                            occurred_at=datetime.now(timezone.utc),
                        )
                        db.add(event)
                        # Increment real-time Redis counters
                        if redis_client:
                            await redis_client.incr(f"counter:{event.event_type}")
                    await db.commit()
                for msg in msgs:
                    sqs.delete_message(
                        QueueUrl=settings.analytics_queue_url,
                        ReceiptHandle=msg["ReceiptHandle"],
                    )
        except Exception:
            await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global redis_client
    await init_db()
    redis_client = await aioredis.from_url(settings.redis_url, decode_responses=True)
    asyncio.create_task(_ingest_events())
    yield
    await redis_client.aclose()


app = FastAPI(title="Analytics Service", lifespan=lifespan,
              docs_url="/docs" if settings.environment != "prod" else None)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/health")
async def health():
    return {"status": "ok", "service": "analytics"}


@app.get("/api/v1/analytics/overview")
async def overview(_: CurrentUser = Depends(require_admin)):
    """Real-time counters + today's aggregated counts."""
    counts = {}
    if redis_client:
        for key in ["post.created", "post.liked", "comment.created", "account.deleted"]:
            val = await redis_client.get(f"counter:{key}")
            counts[key] = int(val) if val else 0

    async with AsyncSessionLocal() as db:
        today = datetime.now(timezone.utc).date()
        result = await db.execute(
            select(DailyMetric).where(DailyMetric.date == today)
        )
        today_metrics = result.scalar_one_or_none()

    return {
        "realtime_counters": counts,
        "today": today_metrics.to_dict() if today_metrics else {},
    }


@app.get("/api/v1/analytics/engagement")
async def engagement(
    days: int = Query(30, ge=1, le=90),
    _: CurrentUser = Depends(require_admin),
):
    """Engagement rate (likes + comments / total posts) over last N days."""
    async with AsyncSessionLocal() as db:
        since = datetime.now(timezone.utc) - timedelta(days=days)
        result = await db.execute(
            select(DailyMetric)
            .where(DailyMetric.date >= since.date())
            .order_by(DailyMetric.date)
        )
        rows = result.scalars().all()

    return {
        "days": days,
        "data": [
            {
                "date": r.date.isoformat(),
                "engagement_rate": (
                    (r.likes + r.comments) / r.posts if r.posts else 0
                ),
                "posts": r.posts,
                "likes": r.likes,
                "comments": r.comments,
            }
            for r in rows
        ],
    }


@app.get("/api/v1/analytics/growth")
async def growth(
    days: int = Query(30, ge=1, le=90),
    _: CurrentUser = Depends(require_admin),
):
    """New user signups and follower growth over last N days."""
    async with AsyncSessionLocal() as db:
        since = datetime.now(timezone.utc) - timedelta(days=days)
        result = await db.execute(
            select(DailyMetric)
            .where(DailyMetric.date >= since.date())
            .order_by(DailyMetric.date)
        )
        rows = result.scalars().all()

    return {
        "days": days,
        "data": [
            {
                "date": r.date.isoformat(),
                "new_users": r.new_users,
                "new_follows": r.new_follows,
            }
            for r in rows
        ],
    }


@app.get("/api/v1/analytics/retention")
async def retention(_: CurrentUser = Depends(require_admin)):
    """Cohort retention: D1, D7, D30 for users who signed up each week."""
    async with AsyncSessionLocal() as db:
        # Simplified cohort query using raw SQL for Aurora
        result = await db.execute(text("""
            WITH cohorts AS (
                SELECT
                    date_trunc('week', occurred_at)::date AS cohort_week,
                    payload->>'user_id' AS user_id,
                    occurred_at AS signup_at
                FROM analytics.events
                WHERE event_type = 'user.registered'
            ),
            activity AS (
                SELECT
                    payload->>'user_id' AS user_id,
                    occurred_at
                FROM analytics.events
                WHERE event_type IN ('post.created', 'post.liked', 'comment.created')
            )
            SELECT
                c.cohort_week,
                COUNT(DISTINCT c.user_id) AS cohort_size,
                COUNT(DISTINCT CASE WHEN a.occurred_at BETWEEN c.signup_at AND c.signup_at + INTERVAL '1 day' THEN a.user_id END) AS d1,
                COUNT(DISTINCT CASE WHEN a.occurred_at BETWEEN c.signup_at AND c.signup_at + INTERVAL '7 days' THEN a.user_id END) AS d7,
                COUNT(DISTINCT CASE WHEN a.occurred_at BETWEEN c.signup_at AND c.signup_at + INTERVAL '30 days' THEN a.user_id END) AS d30
            FROM cohorts c
            LEFT JOIN activity a ON a.user_id = c.user_id
            GROUP BY c.cohort_week
            ORDER BY c.cohort_week DESC
            LIMIT 12
        """))
        rows = result.fetchall()

    return {
        "cohorts": [
            {
                "week": str(r[0]),
                "cohort_size": r[1],
                "d1_retention": round(r[2] / r[1] * 100, 1) if r[1] else 0,
                "d7_retention": round(r[3] / r[1] * 100, 1) if r[1] else 0,
                "d30_retention": round(r[4] / r[1] * 100, 1) if r[1] else 0,
            }
            for r in rows
        ]
    }


@app.get("/api/v1/analytics/centrality")
async def centrality(_: CurrentUser = Depends(require_admin)):
    """Top users by social graph degree centrality (pre-computed weekly)."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(text("""
            SELECT user_id, degree_centrality, betweenness_approx
            FROM analytics.centrality_scores
            ORDER BY degree_centrality DESC
            LIMIT 50
        """))
        rows = result.fetchall()

    return {
        "top_users": [
            {
                "user_id": r[0],
                "degree_centrality": r[1],
                "betweenness_approx": r[2],
            }
            for r in rows
        ]
    }


@app.get("/api/v1/analytics/content")
async def top_content(
    days: int = Query(7, ge=1, le=30),
    _: CurrentUser = Depends(require_admin),
):
    """Top posts by engagement in the last N days."""
    async with AsyncSessionLocal() as db:
        since = datetime.now(timezone.utc) - timedelta(days=days)
        result = await db.execute(text("""
            SELECT
                payload->>'post_id' AS post_id,
                COUNT(*) FILTER (WHERE event_type = 'post.liked') AS likes,
                COUNT(*) FILTER (WHERE event_type = 'comment.created') AS comments,
                COUNT(*) FILTER (WHERE event_type = 'post.reacted') AS reactions
            FROM analytics.events
            WHERE occurred_at >= :since
              AND event_type IN ('post.liked', 'comment.created', 'post.reacted')
              AND payload->>'post_id' IS NOT NULL
            GROUP BY payload->>'post_id'
            ORDER BY (likes + comments + reactions) DESC
            LIMIT 20
        """), {"since": since})
        rows = result.fetchall()

    return {
        "days": days,
        "top_posts": [
            {
                "post_id": r[0],
                "likes": r[1],
                "comments": r[2],
                "reactions": r[3],
                "total_engagement": r[1] + r[2] + r[3],
            }
            for r in rows
        ],
    }
