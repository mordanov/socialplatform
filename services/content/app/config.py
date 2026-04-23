import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../shared"))
from config import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    database_url: str = Field(..., env="DATABASE_URL")
    cognito_user_pool_id: str = Field(..., env="COGNITO_USER_POOL_ID")
    cognito_client_id: str = Field(..., env="COGNITO_CLIENT_ID")
    s3_bucket_media: str = Field("socialplatform-dev-media-000000000000", env="S3_BUCKET_MEDIA")
    cdn_domain: str = Field("localhost:4566", env="CDN_DOMAIN")
    notification_queue_url: str = Field("", env="NOTIFICATION_QUEUE_URL")
