"""Initial migration — analytics schema, events, daily_metrics, centrality_scores.

Revision ID: 0001_initial
Revises:
Create Date: 2024-01-01 00:00:00
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create analytics schema
    op.execute("CREATE SCHEMA IF NOT EXISTS analytics")

    op.create_table(
        "events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("producer_service", sa.String(50), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        schema="analytics",
    )
    op.create_index(
        "ix_analytics_events_event_type",
        "events",
        ["event_type"],
        schema="analytics",
    )
    op.create_index(
        "ix_analytics_events_occurred_at",
        "events",
        ["occurred_at"],
        schema="analytics",
    )

    op.create_table(
        "daily_metrics",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("date", sa.Date(), nullable=False, unique=True),
        sa.Column("dau", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("new_users", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("posts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("likes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("comments", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("new_follows", sa.Integer(), nullable=False, server_default="0"),
        schema="analytics",
    )
    op.create_index(
        "ix_analytics_daily_metrics_date",
        "daily_metrics",
        ["date"],
        schema="analytics",
    )

    op.create_table(
        "centrality_scores",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), nullable=False),
        sa.Column("degree_centrality", sa.Float(), nullable=False, server_default="0"),
        sa.Column("betweenness_approx", sa.Float(), nullable=False, server_default="0"),
        sa.Column(
            "computed_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        schema="analytics",
    )
    op.create_index(
        "ix_analytics_centrality_user_id",
        "centrality_scores",
        ["user_id"],
        schema="analytics",
    )


def downgrade() -> None:
    op.drop_index("ix_analytics_centrality_user_id", table_name="centrality_scores", schema="analytics")
    op.drop_table("centrality_scores", schema="analytics")
    op.drop_index("ix_analytics_daily_metrics_date", table_name="daily_metrics", schema="analytics")
    op.drop_table("daily_metrics", schema="analytics")
    op.drop_index("ix_analytics_events_occurred_at", table_name="events", schema="analytics")
    op.drop_index("ix_analytics_events_event_type", table_name="events", schema="analytics")
    op.drop_table("events", schema="analytics")
    op.execute("DROP SCHEMA IF EXISTS analytics CASCADE")
