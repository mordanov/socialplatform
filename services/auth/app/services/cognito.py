"""Cognito integration service."""
import boto3
from botocore.exceptions import ClientError
from fastapi import HTTPException, status

from ..config import Settings

settings = Settings()


def _cognito_client():
    kwargs = dict(region_name=settings.aws_region)
    if settings.use_localstack:
        kwargs["endpoint_url"] = settings.cognito_endpoint_url
        kwargs["aws_access_key_id"] = "test"
        kwargs["aws_secret_access_key"] = "test"
    return boto3.client("cognito-idp", **kwargs)


async def register_user(email: str, password: str, username: str, given_name: str, family_name: str) -> dict:
    cognito = _cognito_client()
    try:
        resp = cognito.sign_up(
            ClientId=settings.cognito_client_id,
            Username=email,
            Password=password,
            UserAttributes=[
                {"Name": "email", "Value": email},
                {"Name": "given_name", "Value": given_name},
                {"Name": "family_name", "Value": family_name},
                {"Name": "preferred_username", "Value": username},
            ],
        )
        return {"cognito_sub": resp["UserSub"]}
    except ClientError as e:
        code = e.response["Error"]["Code"]
        if code == "UsernameExistsException":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


async def login_user(email: str, password: str) -> dict:
    cognito = _cognito_client()
    try:
        resp = cognito.initiate_auth(
            AuthFlow="USER_PASSWORD_AUTH",
            AuthParameters={"USERNAME": email, "PASSWORD": password},
            ClientId=settings.cognito_client_id,
        )
        result = resp["AuthenticationResult"]
        return {
            "access_token": result["AccessToken"],
            "id_token": result.get("IdToken", ""),
            "refresh_token": result.get("RefreshToken", ""),
            "expires_in": result.get("ExpiresIn", 3600),
        }
    except ClientError as e:
        code = e.response["Error"]["Code"]
        if code in ("NotAuthorizedException", "UserNotFoundException"):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


async def refresh_tokens(refresh_token: str) -> dict:
    cognito = _cognito_client()
    try:
        resp = cognito.initiate_auth(
            AuthFlow="REFRESH_TOKEN_AUTH",
            AuthParameters={"REFRESH_TOKEN": refresh_token},
            ClientId=settings.cognito_client_id,
        )
        result = resp["AuthenticationResult"]
        return {
            "access_token": result["AccessToken"],
            "id_token": result["IdToken"],
            "refresh_token": refresh_token,
            "expires_in": result["ExpiresIn"],
        }
    except ClientError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")


async def delete_user(cognito_sub: str):
    cognito = _cognito_client()
    cognito.admin_delete_user(
        UserPoolId=settings.cognito_user_pool_id,
        Username=cognito_sub,
    )
