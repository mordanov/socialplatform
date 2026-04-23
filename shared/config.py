"""Base Pydantic settings shared by all services."""
from pydantic_settings import BaseSettings as PydanticBaseSettings
from pydantic import Field


class BaseSettings(PydanticBaseSettings):
    environment: str = Field("dev", env="ENVIRONMENT")
    aws_region: str = Field("eu-west-1", env="AWS_REGION")
    use_localstack: bool = Field(False, env="USE_LOCALSTACK")
    aws_endpoint_url: str = Field("http://localhost:4566", env="AWS_ENDPOINT_URL")
    redis_url: str = Field("redis://localhost:6379", env="REDIS_URL")

    # SQS queue URLs
    newsfeed_queue_url: str = Field("", env="NEWSFEED_QUEUE_URL")
    search_queue_url: str = Field("", env="SEARCH_QUEUE_URL")
    notification_queue_url: str = Field("", env="NOTIFICATION_QUEUE_URL")
    analytics_queue_url: str = Field("", env="ANALYTICS_QUEUE_URL")
    erasure_queue_url: str = Field("", env="ERASURE_QUEUE_URL")

    class Config:
        env_file = ".env.local"
        extra = "allow"
