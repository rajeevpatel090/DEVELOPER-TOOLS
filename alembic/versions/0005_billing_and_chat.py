"""Add Stripe billing fields, billing_processed_events, and chat_messages for M5.

Revision ID: 0005_billing_and_chat
Revises: 0004_share_links
Create Date: 2026-12-27
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005_billing_and_chat"
down_revision: str | None = "0004_share_links"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("stripe_customer_id", sa.String(length=128), nullable=True))
    op.add_column(
        "users", sa.Column("stripe_subscription_id", sa.String(length=128), nullable=True)
    )
    op.add_column(
        "users",
        sa.Column(
            "last_billing_event_created", sa.Integer(), nullable=False, server_default="0"
        ),
    )
    op.create_index("ix_users_stripe_customer_id", "users", ["stripe_customer_id"])

    op.create_table(
        "billing_processed_events",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("event_id", sa.String(length=128), nullable=False),
        sa.Column("event_type", sa.String(length=100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("event_id", name="uq_billing_processed_event_id"),
    )
    op.create_index(
        "ix_billing_processed_created_at", "billing_processed_events", ["created_at"]
    )

    op.create_table(
        "chat_messages",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("run_id", sa.String(length=36), nullable=True),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_chat_messages_user_id", "chat_messages", ["user_id"])
    op.create_index("ix_chat_messages_user_created", "chat_messages", ["user_id", "created_at"])


def downgrade() -> None:
    op.drop_table("chat_messages")
    op.drop_table("billing_processed_events")
    op.drop_index("ix_users_stripe_customer_id", table_name="users")
    op.drop_column("users", "last_billing_event_created")
    op.drop_column("users", "stripe_subscription_id")
    op.drop_column("users", "stripe_customer_id")
