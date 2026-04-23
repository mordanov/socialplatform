"""Comment Service — threaded comments on posts."""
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
from sqlalchemy import String, Text, DateTime, ForeignKey, select, and_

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
publisher = EventPublisher(settings, "comment")
engine = create_async_engine(settings.database_url)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


def utcnow():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Comment(Base):
    __tablename__ = "comments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    post_id: Mapped[str] = mapped_column(String(36), index=True)
    author_id: Mapped[str] = mapped_column(String(36), index=True)
    parent_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)  # thread support
    body: Mapped[str] = mapped_column(Text)
    is_deleted: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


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


app = FastAPI(title="Comment Service", lifespan=lifespan,
              docs_url="/docs" if settings.environment != "prod" else None)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/health")
async def health():
    return {"status": "ok", "service": "comment"}


class CommentCreate(BaseModel):
    body: str = Field(..., min_length=1, max_length=2000)
    parent_id: Optional[str] = None


class CommentOut(BaseModel):
    id: str
    post_id: str
    author_id: str
    parent_id: Optional[str]
    body: str
    created_at: datetime

    class Config:
        from_attributes = True


@app.get("/api/v1/posts/{post_id}/comments", response_model=list[CommentOut])
async def list_comments(
    post_id: str,
    page: int = QParam(1, ge=1),
    _: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    offset = (page - 1) * 50
    result = await db.execute(
        select(Comment)
        .where(and_(Comment.post_id == post_id, Comment.is_deleted == False))
        .order_by(Comment.created_at.asc())
        .offset(offset)
        .limit(50)
    )
    return result.scalars().all()


@app.post("/api/v1/posts/{post_id}/comments", response_model=CommentOut, status_code=201)
async def create_comment(
    post_id: str,
    body: CommentCreate,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    comment = Comment(
        post_id=post_id,
        author_id=current_user.sub,
        parent_id=body.parent_id,
        body=body.body,
    )
    db.add(comment)
    await db.flush()
    await db.refresh(comment)

    publisher.publish(settings.notification_queue_url, "comment.created", {
        "post_id": post_id,
        "comment_id": comment.id,
        "author_id": current_user.sub,
    })
    publisher.publish(settings.analytics_queue_url, "comment.created", {
        "post_id": post_id,
        "user_id": current_user.sub,
    })
    return comment


@app.patch("/api/v1/comments/{comment_id}", response_model=CommentOut)
async def update_comment(
    comment_id: str,
    body: CommentCreate,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Comment).where(and_(Comment.id == comment_id, Comment.is_deleted == False))
    )
    comment = result.scalar_one_or_none()
    if not comment:
        raise HTTPException(status_code=404, detail="Comment not found")
    if comment.author_id != current_user.sub:
        raise HTTPException(status_code=403, detail="Not your comment")
    comment.body = body.body
    await db.flush()
    return comment


@app.delete("/api/v1/comments/{comment_id}", status_code=204)
async def delete_comment(
    comment_id: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Comment).where(and_(Comment.id == comment_id, Comment.is_deleted == False))
    )
    comment = result.scalar_one_or_none()
    if not comment:
        raise HTTPException(status_code=404, detail="Comment not found")
    if comment.author_id != current_user.sub:
        raise HTTPException(status_code=403, detail="Not your comment")
    comment.is_deleted = True
    return None
