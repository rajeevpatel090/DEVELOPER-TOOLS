"""Server-side plan quotas (Free vs Pro). Demo shop project and runs never count."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models import ChaosRun, Project, User
from backend.errors import AppError

PLAN_LIMITS: dict[str, dict[str, int]] = {
    "free": {"max_projects": 1, "max_runs_per_month": 20},
    "pro": {"max_projects": 10, "max_runs_per_month": 500},
}


def limits_for_plan(plan: str) -> dict[str, int]:
    return PLAN_LIMITS.get(plan.lower(), PLAN_LIMITS["free"])


def start_of_current_month_utc() -> datetime:
    now = datetime.now(UTC)
    return datetime(now.year, now.month, 1, tzinfo=UTC)


async def get_usage_summary(db: AsyncSession, user: User) -> dict[str, object]:
    limits = limits_for_plan(user.plan)
    projects_used = int(
        await db.scalar(
            select(func.count(Project.id)).where(
                Project.user_id == user.id,
                Project.is_demo.is_(False),
            )
        )
        or 0
    )
    month_start = start_of_current_month_utc()
    runs_used = int(
        await db.scalar(
            select(func.count(ChaosRun.id))
            .join(Project, ChaosRun.project_id == Project.id)
            .where(
                ChaosRun.user_id == user.id,
                Project.is_demo.is_(False),
                ChaosRun.created_at >= month_start,
            )
        )
        or 0
    )
    return {
        "plan": user.plan,
        "projects_used": projects_used,
        "projects_limit": limits["max_projects"],
        "runs_used_this_month": runs_used,
        "runs_limit_per_month": limits["max_runs_per_month"],
    }


async def enforce_project_quota(db: AsyncSession, user: User) -> None:
    limits = limits_for_plan(user.plan)
    used = int(
        await db.scalar(
            select(func.count(Project.id)).where(
                Project.user_id == user.id,
                Project.is_demo.is_(False),
            )
        )
        or 0
    )
    if used >= limits["max_projects"]:
        raise AppError(
            code="project_quota_exceeded",
            message=(
                f"Your {user.plan.title()} plan allows {limits['max_projects']} project(s). "
                "Upgrade to Pro for up to 10 projects."
            ),
            status_code=403,
        )


async def enforce_run_quota(db: AsyncSession, user: User, project: Project) -> None:
    if project.is_demo:
        # Demo project runs never count toward monthly limits.
        return
    limits = limits_for_plan(user.plan)
    month_start = start_of_current_month_utc()
    used = int(
        await db.scalar(
            select(func.count(ChaosRun.id))
            .join(Project, ChaosRun.project_id == Project.id)
            .where(
                ChaosRun.user_id == user.id,
                Project.is_demo.is_(False),
                ChaosRun.created_at >= month_start,
            )
        )
        or 0
    )
    if used >= limits["max_runs_per_month"]:
        raise AppError(
            code="run_quota_exceeded",
            message=(
                f"Monthly quota reached ({limits['max_runs_per_month']} runs on "
                f"{user.plan.title()}). Demo shop runs remain unlimited."
            ),
            status_code=403,
        )
