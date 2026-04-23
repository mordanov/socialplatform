"""
Nightly analytics aggregation Lambda.
Triggered by EventBridge: cron(0 1 * * ? *)  — 01:00 UTC daily.

Reads raw events from analytics.events for yesterday,
aggregates into analytics.daily_metrics.
"""
import os
import json
import asyncio
import logging
import uuid
from datetime import datetime, timezone, timedelta, date

import asyncpg

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

DATABASE_URL = os.environ["DATABASE_URL"].replace("postgresql+asyncpg://", "postgresql://")


async def aggregate_day(target_date: date):
    conn = await asyncpg.connect(DATABASE_URL)

    try:
        logger.info(f"Aggregating analytics for {target_date}")
        since = datetime.combine(target_date, datetime.min.time()).replace(tzinfo=timezone.utc)
        until = since + timedelta(days=1)

        # DAU: distinct users who performed any action
        dau = await conn.fetchval(
            """
            SELECT COUNT(DISTINCT payload->>'user_id')
            FROM analytics.events
            WHERE occurred_at >= $1 AND occurred_at < $2
              AND payload->>'user_id' IS NOT NULL
            """,
            since, until,
        )

        new_users = await conn.fetchval(
            """
            SELECT COUNT(*) FROM analytics.events
            WHERE event_type = 'user.registered'
              AND occurred_at >= $1 AND occurred_at < $2
            """,
            since, until,
        )

        posts = await conn.fetchval(
            """
            SELECT COUNT(*) FROM analytics.events
            WHERE event_type = 'post.created'
              AND occurred_at >= $1 AND occurred_at < $2
            """,
            since, until,
        )

        likes = await conn.fetchval(
            """
            SELECT COUNT(*) FROM analytics.events
            WHERE event_type = 'post.liked'
              AND occurred_at >= $1 AND occurred_at < $2
            """,
            since, until,
        )

        comments = await conn.fetchval(
            """
            SELECT COUNT(*) FROM analytics.events
            WHERE event_type = 'comment.created'
              AND occurred_at >= $1 AND occurred_at < $2
            """,
            since, until,
        )

        new_follows = await conn.fetchval(
            """
            SELECT COUNT(*) FROM analytics.events
            WHERE event_type = 'user.followed'
              AND occurred_at >= $1 AND occurred_at < $2
            """,
            since, until,
        )

        # Upsert daily_metrics row
        await conn.execute(
            """
            INSERT INTO analytics.daily_metrics
                (id, date, dau, new_users, posts, likes, comments, new_follows)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            ON CONFLICT (date) DO UPDATE SET
                dau = EXCLUDED.dau,
                new_users = EXCLUDED.new_users,
                posts = EXCLUDED.posts,
                likes = EXCLUDED.likes,
                comments = EXCLUDED.comments,
                new_follows = EXCLUDED.new_follows
            """,
            str(uuid.uuid4()),
            target_date,
            dau or 0,
            new_users or 0,
            posts or 0,
            likes or 0,
            comments or 0,
            new_follows or 0,
        )

        logger.info(
            f"Aggregated {target_date}: DAU={dau} new_users={new_users} "
            f"posts={posts} likes={likes} comments={comments} follows={new_follows}"
        )

    finally:
        await conn.close()


def handler(event, context):
    """Lambda entry point."""
    # Default to yesterday; can be overridden by event payload
    target = event.get("date")
    if target:
        target_date = date.fromisoformat(target)
    else:
        target_date = (datetime.now(timezone.utc) - timedelta(days=1)).date()

    logger.info(f"Nightly aggregation Lambda invoked for {target_date}")
    asyncio.run(aggregate_day(target_date))
    return {"statusCode": 200, "body": json.dumps(f"Aggregated {target_date}")}
