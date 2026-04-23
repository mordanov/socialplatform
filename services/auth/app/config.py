from pydantic import Field
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../shared"))
from config import BaseSettings


class Settings(BaseSettings):
    database_url: str = Field(..., env="DATABASE_URL")
    cognito_user_pool_id: str = Field(..., env="COGNITO_USER_POOL_ID")
    cognito_client_id: str = Field(..., env="COGNITO_CLIENT_ID")
    cognito_client_secret: str = Field("", env="COGNITO_CLIENT_SECRET")
    cognito_endpoint_url: str = Field("http://localhost:9229", env="COGNITO_ENDPOINT_URL")
    jwt_algorithm: str = "RS256"
