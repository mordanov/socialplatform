"""
GDPR Erasure Lambda.
Triggered by SQS erasure-queue on account.deleted events.

Deletes all user data from:
  - DynamoDB: likes, newsfeed, notifications tables
  - S3: all objects under uploads/{user_id}/
  - Aurora: cascade delete handled by FK constraints in the service DBs,
            but this Lambda handles the async cross-service cleanup.
"""
import os
import json
import logging
import boto3

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

AWS_REGION = os.environ.get("AWS_REGION", "eu-west-1")
LIKES_TABLE = os.environ.get("LIKES_TABLE", "")
NEWSFEED_TABLE = os.environ.get("NEWSFEED_TABLE", "")
NOTIFICATIONS_TABLE = os.environ.get("NOTIFICATIONS_TABLE", "")
S3_BUCKET_MEDIA = os.environ.get("S3_BUCKET_MEDIA", "")

USE_LOCALSTACK = os.environ.get("USE_LOCALSTACK", "false").lower() == "true"
ENDPOINT = os.environ.get("AWS_ENDPOINT_URL", "http://localhost:4566") if USE_LOCALSTACK else None


def _client(service):
    kwargs = dict(region_name=AWS_REGION)
    if ENDPOINT:
        kwargs["endpoint_url"] = ENDPOINT
    return boto3.client(service, **kwargs)


def delete_dynamodb_items(table_name: str, pk_name: str, pk_value: str, sk_name: str | None = None):
    """Delete all items for a user from a DynamoDB table."""
    ddb = _client("dynamodb")

    # Query all items for this user
    resp = ddb.query(
        TableName=table_name,
        KeyConditionExpression=f"{pk_name} = :uid",
        ExpressionAttributeValues={":uid": {"S": pk_value}},
        ProjectionExpression=pk_name + (f", {sk_name}" if sk_name else ""),
    )

    items = resp.get("Items", [])
    logger.info(f"Deleting {len(items)} items from {table_name} for user {pk_value[:8]}…")

    for item in items:
        key = {pk_name: item[pk_name]}
        if sk_name and sk_name in item:
            key[sk_name] = item[sk_name]
        ddb.delete_item(TableName=table_name, Key=key)


def delete_s3_objects(user_id: str):
    """Delete all S3 media objects for a user."""
    if not S3_BUCKET_MEDIA:
        return
    s3 = _client("s3")
    prefix = f"uploads/{user_id}/"

    paginator = s3.get_paginator("list_objects_v2")
    pages = paginator.paginate(Bucket=S3_BUCKET_MEDIA, Prefix=prefix)

    deleted = 0
    for page in pages:
        objects = page.get("Contents", [])
        if objects:
            s3.delete_objects(
                Bucket=S3_BUCKET_MEDIA,
                Delete={"Objects": [{"Key": o["Key"]} for o in objects]},
            )
            deleted += len(objects)

    logger.info(f"Deleted {deleted} S3 objects for user {user_id[:8]}…")


def process_erasure(user_id: str, email: str):
    logger.info(f"Processing GDPR erasure for user {user_id[:8]}… email={email}")

    # DynamoDB: likes (GSI lookup by user_id)
    if LIKES_TABLE:
        ddb = _client("dynamodb")
        resp = ddb.query(
            TableName=LIKES_TABLE,
            IndexName="user-likes-index",
            KeyConditionExpression="user_id = :uid",
            ExpressionAttributeValues={":uid": {"S": user_id}},
        )
        for item in resp.get("Items", []):
            ddb.delete_item(
                TableName=LIKES_TABLE,
                Key={"post_id": item["post_id"], "user_id": item["user_id"]},
            )
        logger.info(f"Deleted {len(resp.get('Items', []))} like records")

    # DynamoDB: newsfeed
    if NEWSFEED_TABLE:
        delete_dynamodb_items(NEWSFEED_TABLE, "user_id", user_id, "created_at")

    # DynamoDB: notifications
    if NOTIFICATIONS_TABLE:
        delete_dynamodb_items(NOTIFICATIONS_TABLE, "user_id", user_id, "created_at")

    # S3 media
    delete_s3_objects(user_id)

    logger.info(f"GDPR erasure complete for user {user_id[:8]}…")


def handler(event, context):
    """Lambda entry point — processes SQS batch."""
    for record in event.get("Records", []):
        try:
            body = json.loads(record["body"])
            payload = body.get("payload", {})
            user_id = payload.get("user_id")
            email = payload.get("email", "")

            if not user_id:
                logger.warning(f"No user_id in erasure event: {body}")
                continue

            process_erasure(user_id, email)

        except Exception as e:
            logger.error(f"Erasure failed for record: {e}", exc_info=True)
            # Re-raise to trigger SQS retry / DLQ routing
            raise

    return {"batchItemFailures": []}
