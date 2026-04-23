import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../shared"))
from config import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    database_url: str = Field(..., env="DATABASE_URL")
    cognito_user_pool_id: str = Field(..., env="COGNITO_USER_POOL_ID")
    cognito_client_id: str = Field(..., env="COGNITO_CLIENT_ID")
    analytics_queue_url: str = Field("", env="ANALYTICS_QUEUE_URL")
