"""Profile Service — user profiles, follow graph, privacy."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../shared"))

import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Optional
from fastapi import FastAPI, Depends, HTTPException, Query as QParam
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import String, Text, DateTime, Boolean, ForeignKey, select, and_, text

from config import BaseSettings
from auth import make_auth_dependency, CurrentUser
from event_publisher import EventPublisher


class Settings(BaseSettings):
    database_url: str = Field(..., env="DATABASE_URL")
    cognito_user_pool_id: str = Field(..., env="COGNITO_USER_POOL_ID")
    cognito_client_id: str = Field(..., env="COGNITO_CLIENT_ID")


settings = Settings()
get_current_user = make_auth_dependency(
    settings.cognito_user_pool_id, settings.aws_region, settings.cognito_client_id
)
publisher = EventPublisher(settings, "profile")
engine = create_async_engine(settings.database_url)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


def utcnow():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Profile(Base):
    __tablename__ = "profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), unique=True, index=True)
    display_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    bio: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    location: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    website: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    work: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    education: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    avatar_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    privacy_posts: Mapped[str] = mapped_column(String(20), default="public")
    privacy_followers: Mapped[str] = mapped_column(String(20), default="public")
    privacy_profile: Mapped[str] = mapped_column(String(20), default="public")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class Follow(Base):
    __tablename__ = "follows"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    follower_id: Mapped[str] = mapped_column(String(36), index=True)
    followee_id: Mapped[str] = mapped_column(String(36), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all, checkfirst=True)
    yield


app = FastAPI(title="Profile Service", lifespan=lifespan,
              docs_url="/docs" if settings.environment != "prod" else None)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/health")
async def health():
    return {"status": "ok", "service": "profile"}


class ProfileUpdate(BaseModel):
    display_name: Optional[str] = Field(None, max_length=100)
    bio: Optional[str] = Field(None, max_length=500)
    location: Optional[str] = Field(None, max_length=100)
    website: Optional[str] = Field(None, max_length=255)
    work: Optional[str] = Field(None, max_length=200)
    education: Optional[str] = Field(None, max_length=200)
    avatar_url: Optional[str] = Field(None, max_length=500)


class PrivacyUpdate(BaseModel):
    privacy_posts: Optional[str] = Field(None, pattern="^(public|followers|only_me)$")
    privacy_followers: Optional[str] = Field(None, pattern="^(public|followers|only_me)$")
    privacy_profile: Optional[str] = Field(None, pattern="^(public|followers|only_me)$")


class ProfileOut(BaseModel):
    id: str
    user_id: str
    display_name: Optional[str]
    bio: Optional[str]
    location: Optional[str]
    website: Optional[str]
    work: Optional[str]
    education: Optional[str]
    avatar_url: Optional[str]

    class Config:
        from_attributes = True


@app.get("/api/v1/profiles/me", response_model=ProfileOut)
async def get_my_profile(
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Profile).where(Profile.user_id == current_user.sub))
    profile = result.scalar_one_or_none()
    if not profile:
        # Auto-create on first access
        profile = Profile(user_id=current_user.sub)
        db.add(profile)
        await db.flush()
    return profile


@app.get("/api/v1/profiles/{user_id}", response_model=ProfileOut)
async def get_profile(
    user_id: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Profile).where(Profile.user_id == user_id))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    if profile.privacy_profile == "only_me" and profile.user_id != current_user.sub:
        raise HTTPException(status_code=403, detail="Profile is private")
    return profile


@app.patch("/api/v1/profiles/me", response_model=ProfileOut)
async def update_profile(
    body: ProfileUpdate,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Profile).where(Profile.user_id == current_user.sub))
    profile = result.scalar_one_or_none()
    if not profile:
        profile = Profile(user_id=current_user.sub)
        db.add(profile)

    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)
    await db.flush()

    publisher.publish(settings.search_queue_url, "user.updated", {
        "user_id": current_user.sub,
        "bio": profile.bio,
        "display_name": profile.display_name,
    })
    return profile


@app.patch("/api/v1/profiles/me/privacy", status_code=204)
async def update_privacy(
    body: PrivacyUpdate,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Profile).where(Profile.user_id == current_user.sub))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)
    return None


@app.post("/api/v1/profiles/{user_id}/follow", status_code=201)
async def follow(
    user_id: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if user_id == current_user.sub:
        raise HTTPException(status_code=400, detail="Cannot follow yourself")
    existing = await db.execute(
        select(Follow).where(and_(Follow.follower_id == current_user.sub, Follow.followee_id == user_id))
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Already following")
    follow = Follow(follower_id=current_user.sub, followee_id=user_id)
    db.add(follow)
    await db.flush()
    publisher.publish(settings.notification_queue_url, "user.followed", {
        "follower_id": current_user.sub, "followee_id": user_id,
    })
    publisher.publish(settings.analytics_queue_url, "user.followed", {
        "follower_id": current_user.sub, "followee_id": user_id,
    })
    return {"following": True}


@app.delete("/api/v1/profiles/{user_id}/follow", status_code=204)
async def unfollow(
    user_id: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Follow).where(and_(Follow.follower_id == current_user.sub, Follow.followee_id == user_id))
    )
    follow = result.scalar_one_or_none()
    if follow:
        await db.delete(follow)
    return None


@app.get("/api/v1/profiles/me/followers")
async def list_followers(
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    page: int = QParam(1, ge=1),
):
    offset = (page - 1) * 20
    result = await db.execute(
        select(Follow).where(Follow.followee_id == current_user.sub).offset(offset).limit(20)
    )
    follows = result.scalars().all()
    return {"followers": [f.follower_id for f in follows], "page": page}


@app.get("/api/v1/profiles/me/following")
async def list_following(
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    page: int = QParam(1, ge=1),
):
    offset = (page - 1) * 20
    result = await db.execute(
        select(Follow).where(Follow.follower_id == current_user.sub).offset(offset).limit(20)
    )
    follows = result.scalars().all()
    return {"following": [f.followee_id for f in follows], "page": page}
