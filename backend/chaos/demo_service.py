"""Demo shop helper: provisioning a ready demo project for every new user."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models import DemoShopConfig, Project
from backend.security import (
    encrypt_secret,
    generate_verification_token,
    mask_secret,
)


def demo_namespace_for_user(user_id: str) -> str:
    return f"demo-user-{user_id}"


async def ensure_demo_project_for_user(db: AsyncSession, user_id: str) -> Project:
    """Create a ready-to-run built-in Demo Shop project and config for a user."""
    existing_cfg = await db.scalar(
        select(DemoShopConfig).where(DemoShopConfig.user_id == user_id)
    )
    if existing_cfg is None:
        db.add(DemoShopConfig(user_id=user_id, mode="buggy"))

    existing_proj = await db.scalar(
        select(Project).where(Project.user_id == user_id, Project.is_demo.is_(True))
    )
    if existing_proj is not None:
        await db.commit()
        return existing_proj

    import secrets

    demo_secret = f"whsec_demo_{secrets.token_hex(16)}"
    demo_token = f"chk_demo_{secrets.token_hex(12)}"
    project = Project(
        user_id=user_id,
        name="Demo shop",
        webhook_url="/demo-shop/webhook",
        check_url="/demo-shop/check",
        check_token_encrypted=encrypt_secret(demo_token),
        check_token_preview=mask_secret(demo_token),
        webhook_secret_encrypted=encrypt_secret(demo_secret),
        webhook_secret_preview=mask_secret(demo_secret),
        domain="demo-shop.internal",
        verification_token=generate_verification_token(),
        is_domain_verified=True,
        verified_at=datetime.now(UTC),
        is_demo=True,
    )
    db.add(project)
    await db.commit()
    await db.refresh(project)
    return project
