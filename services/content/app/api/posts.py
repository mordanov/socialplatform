"""Posts API routes."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../shared"))

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from typing import Optional

from ..database import get_db
from ..models.post import Post, Reaction, PostType
from ..config import Settings
from ..schemas.post import PostCreate, PostResponse, PostUpdate, ReactionCreate, ReactionResponse
from auth import make_auth_dependency, CurrentUser
from event_publisher import EventPublisher

settings = Settings()
router = APIRouter(prefix="/posts", tags=["posts"])
get_current_user = make_auth_dependency(
    settings.cognito_user_pool_id, settings.aws_region, settings.cognito_client_id
)
publisher = EventPublisher(settings, "content")


@router.post("", response_model=PostResponse, status_code=201)
async def create_post(
    body: PostCreate,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    post = Post(
        author_id=current_user.sub,
        post_type=body.post_type,
        body=body.body,
        media_urls=body.media_urls,
        metadata_=body.metadata_,
        tags=body.tags,
        visibility=body.visibility,
    )
    db.add(post)
    await db.flush()
    await db.refresh(post)

    # Publish to newsfeed, search, analytics queues
    payload = {
        "post_id": post.id,
        "author_id": post.author_id,
        "post_type": post.post_type.value,
        "body": post.body,
        "tags": post.tags or [],
        "visibility": post.visibility,
        "created_at": post.created_at.isoformat(),
    }
    for queue_url in [settings.newsfeed_queue_url, settings.search_queue_url, settings.analytics_queue_url]:
        if queue_url:
            publisher.publish(queue_url, "post.created", payload)

    return post


@router.get("/{post_id}", response_model=PostResponse)
async def get_post(
    post_id: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Post).where(and_(Post.id == post_id, Post.is_deleted == False))
    )
    post = result.scalar_one_or_none()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    # Visibility check
    if post.visibility == "only_me" and post.author_id != current_user.sub:
        raise HTTPException(status_code=403, detail="Access denied")

    return post


@router.patch("/{post_id}", response_model=PostResponse)
async def update_post(
    post_id: str,
    body: PostUpdate,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Post).where(and_(Post.id == post_id, Post.is_deleted == False))
    )
    post = result.scalar_one_or_none()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    if post.author_id != current_user.sub:
        raise HTTPException(status_code=403, detail="Not your post")

    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(post, field, value)
    await db.flush()

    publisher.publish(settings.search_queue_url, "post.updated", {
        "post_id": post.id, "body": post.body, "tags": post.tags
    })
    return post


@router.delete("/{post_id}", status_code=204)
async def delete_post(
    post_id: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Post).where(and_(Post.id == post_id, Post.is_deleted == False))
    )
    post = result.scalar_one_or_none()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    if post.author_id != current_user.sub:
        raise HTTPException(status_code=403, detail="Not your post")

    post.is_deleted = True
    await db.flush()

    publisher.publish(settings.analytics_queue_url, "post.deleted", {"post_id": post.id})
    return None


@router.get("/{post_id}/reactions", response_model=list[ReactionResponse])
async def get_reactions(
    post_id: str,
    db: AsyncSession = Depends(get_db),
    _: CurrentUser = Depends(get_current_user),
):
    result = await db.execute(select(Reaction).where(Reaction.post_id == post_id))
    return result.scalars().all()


@router.post("/{post_id}/react", response_model=ReactionResponse, status_code=201)
async def react_to_post(
    post_id: str,
    body: ReactionCreate,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Remove existing reaction from same user on same post
    existing = await db.execute(
        select(Reaction).where(
            and_(Reaction.post_id == post_id, Reaction.user_id == current_user.sub)
        )
    )
    existing_reaction = existing.scalar_one_or_none()
    if existing_reaction:
        await db.delete(existing_reaction)

    reaction = Reaction(post_id=post_id, user_id=current_user.sub, emoji=body.emoji)
    db.add(reaction)
    await db.flush()

    publisher.publish(settings.notification_queue_url, "post.reacted", {
        "post_id": post_id,
        "reactor_id": current_user.sub,
        "emoji": body.emoji,
    })
    publisher.publish(settings.analytics_queue_url, "post.reacted", {
        "post_id": post_id, "emoji": body.emoji
    })
    return reaction
