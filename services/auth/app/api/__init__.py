"""Auth API routes."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..database import get_db
from ..models.user import User
from ..schemas.auth import RegisterRequest, LoginRequest, TokenResponse, RefreshRequest, UserResponse
from ..services.cognito import register_user, login_user, refresh_tokens, delete_user
from ..config import Settings

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../shared"))
from auth import make_auth_dependency, CurrentUser
from event_publisher import EventPublisher

settings = Settings()
router = APIRouter(prefix="/auth", tags=["auth"])
get_current_user = make_auth_dependency(
    settings.cognito_user_pool_id, settings.aws_region, settings.cognito_client_id
)
publisher = EventPublisher(settings, "auth")


@router.post("/register", response_model=UserResponse, status_code=201)
async def register(body: RegisterRequest, db: AsyncSession = Depends(get_db)):
    result = await register_user(
        body.email, body.password, body.username, body.given_name, body.family_name
    )
    user = User(
        cognito_sub=result["cognito_sub"],
        email=body.email,
        username=body.username,
        auth_provider="cognito",
    )
    db.add(user)
    await db.flush()
    return user


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest):
    tokens = await login_user(body.email, body.password)
    return TokenResponse(**tokens)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(body: RefreshRequest):
    tokens = await refresh_tokens(body.refresh_token)
    return TokenResponse(**tokens)


@router.post("/logout", status_code=204)
async def logout(current_user: CurrentUser = Depends(get_current_user)):
    # Cognito access tokens can't be server-side revoked without tracking;
    # client must discard tokens. Refresh token revocation via AdminUserGlobalSignOut.
    return None


@router.delete("/account", status_code=204)
async def delete_account(
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.cognito_sub == current_user.sub))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    await delete_user(current_user.sub)

    # Soft delete in DB + publish GDPR erasure event
    from datetime import datetime, timezone
    user.deleted_at = datetime.now(timezone.utc)
    user.is_active = False
    await db.flush()

    publisher.publish(
        settings.erasure_queue_url,
        "account.deleted",
        {"user_id": user.id, "cognito_sub": current_user.sub, "email": user.email},
    )
    return None


@router.get("/me", response_model=UserResponse)
async def me(
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.cognito_sub == current_user.sub))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user
