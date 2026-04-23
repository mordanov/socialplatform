"""JWT verification middleware for FastAPI services."""
import httpx
from functools import lru_cache
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt

bearer_scheme = HTTPBearer()


@lru_cache(maxsize=1)
def get_jwks(jwks_uri: str) -> dict:
    resp = httpx.get(jwks_uri, timeout=10)
    resp.raise_for_status()
    return resp.json()


def decode_token(token: str, cognito_pool_id: str, region: str, client_id: str) -> dict:
    jwks_uri = f"https://cognito-idp.{region}.amazonaws.com/{cognito_pool_id}/.well-known/jwks.json"
    jwks = get_jwks(jwks_uri)
    try:
        payload = jwt.decode(
            token,
            jwks,
            algorithms=["RS256"],
            audience=client_id,
        )
        return payload
    except JWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {e}",
        )


class CurrentUser:
    def __init__(self, sub: str, email: str, groups: list[str]):
        self.sub = sub
        self.email = email
        self.groups = groups

    @property
    def is_admin(self) -> bool:
        return "admin" in self.groups


def make_auth_dependency(cognito_pool_id: str, region: str, client_id: str):
    """Factory: returns a FastAPI dependency for the given Cognito pool."""
    def get_current_user(
        creds: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    ) -> CurrentUser:
        payload = decode_token(creds.credentials, cognito_pool_id, region, client_id)
        return CurrentUser(
            sub=payload["sub"],
            email=payload.get("email", ""),
            groups=payload.get("cognito:groups", []),
        )
    return get_current_user
