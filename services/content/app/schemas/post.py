"""Content service Pydantic schemas."""
from pydantic import BaseModel, Field
from typing import Optional, Any
from datetime import datetime
from ..models.post import PostType


class PostCreate(BaseModel):
    post_type: PostType = PostType.text
    body: Optional[str] = Field(None, max_length=5000)
    media_urls: Optional[list[str]] = None
    metadata_: Optional[dict[str, Any]] = Field(None, alias="metadata")
    tags: Optional[list[str]] = None
    visibility: str = Field("public", pattern="^(public|followers|only_me)$")

    class Config:
        populate_by_name = True


class PostUpdate(BaseModel):
    body: Optional[str] = Field(None, max_length=5000)
    tags: Optional[list[str]] = None
    visibility: Optional[str] = Field(None, pattern="^(public|followers|only_me)$")


class PostResponse(BaseModel):
    id: str
    author_id: str
    post_type: PostType
    body: Optional[str]
    media_urls: Optional[list[str]]
    tags: Optional[list[str]]
    visibility: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ReactionCreate(BaseModel):
    emoji: str = Field(..., max_length=10)


class ReactionResponse(BaseModel):
    id: str
    post_id: str
    user_id: str
    emoji: str
    created_at: datetime

    class Config:
        from_attributes = True
