"""Analytics database models."""
import uuid
from datetime import datetime, date, timezone
from typing import Optional, Any
from sqlalchemy import String, DateTime, Date, Integer, Float, JSON, text
from sqlalchemy.orm import Mapped, mapped_column
from .database import Base


def utcnow():
    return datetime.now(timezone.utc)


class AnalyticsEvent(Base):
    __tablename__ = "events"
    __table_args__ = {"schema": "analytics"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    event_type: Mapped[str] = mapped_column(String(100), index=True)
    producer_service: Mapped[str] = mapped_column(String(50))
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class DailyMetric(Base):
    __tablename__ = "daily_metrics"
    __table_args__ = {"schema": "analytics"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    date: Mapped[date] = mapped_column(Date, unique=True, index=True)
    dau: Mapped[int] = mapped_column(Integer, default=0)
    new_users: Mapped[int] = mapped_column(Integer, default=0)
    posts: Mapped[int] = mapped_column(Integer, default=0)
    likes: Mapped[int] = mapped_column(Integer, default=0)
    comments: Mapped[int] = mapped_column(Integer, default=0)
    new_follows: Mapped[int] = mapped_column(Integer, default=0)

    def to_dict(self) -> dict:
        return {
            "date": self.date.isoformat(),
            "dau": self.dau,
            "new_users": self.new_users,
            "posts": self.posts,
            "likes": self.likes,
            "comments": self.comments,
            "new_follows": self.new_follows,
        }


class CentralityScore(Base):
    __tablename__ = "centrality_scores"
    __table_args__ = {"schema": "analytics"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), index=True)
    degree_centrality: Mapped[float] = mapped_column(Float, default=0.0)
    betweenness_approx: Mapped[float] = mapped_column(Float, default=0.0)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
