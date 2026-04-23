"""Shared SQS event publisher used by all services."""
import json
import uuid
from datetime import datetime, timezone
from typing import Any

import boto3
from botocore.config import Config

from .config import BaseSettings


def get_sqs_client(settings: BaseSettings):
    kwargs = dict(
        region_name=settings.aws_region,
        config=Config(retries={"max_attempts": 3}),
    )
    if settings.use_localstack:
        kwargs["endpoint_url"] = settings.aws_endpoint_url
        kwargs["aws_access_key_id"] = "test"
        kwargs["aws_secret_access_key"] = "test"
    return boto3.client("sqs", **kwargs)


class EventPublisher:
    def __init__(self, settings: BaseSettings, service_name: str):
        self._sqs = get_sqs_client(settings)
        self._service = service_name

    def publish(self, queue_url: str, event_type: str, payload: dict[str, Any]) -> str:
        envelope = {
            "event_type": event_type,
            "producer_service": self._service,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "trace_id": str(uuid.uuid4()),
            "payload": payload,
        }
        resp = self._sqs.send_message(
            QueueUrl=queue_url,
            MessageBody=json.dumps(envelope),
            MessageAttributes={
                "event_type": {
                    "DataType": "String",
                    "StringValue": event_type,
                }
            },
        )
        return resp["MessageId"]
