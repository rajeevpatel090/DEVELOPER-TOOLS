"""Add share_token and share_enabled columns to runs for Milestone 4.

Revision ID: 0004_share_links
Revises: 0003_chaos_and_demo_shop
Create Date: 2026-12-27
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004_share_links"
down_revision: str | None = "0003_chaos_and_demo_shop"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("runs", sa.Column("share_token", sa.String(length=64), nullable=True))
    op.add_column(
        "runs",
        sa.Column("share_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_index("ix_runs_share_token", "runs", ["share_token"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_runs_share_token", table_name="runs")
    op.drop_column("runs", "share_enabled")
    op.drop_column("runs", "share_token")
