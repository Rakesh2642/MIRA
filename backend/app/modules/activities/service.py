from collections import defaultdict
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.core import Activity


async def log_activity(
    db: AsyncSession,
    user_id: str,
    title: str,
    category: str = "general",
    duration_minutes: int = 0,
    notes: str | None = None,
) -> Activity:
    activity = Activity(
        user_id=user_id,
        title=title,
        category=category,
        duration_minutes=duration_minutes,
        notes=notes,
    )
    db.add(activity)
    await db.commit()
    await db.refresh(activity)
    return activity


async def list_activities(
    db: AsyncSession,
    user_id: str,
    limit: int = 50,
    today_only: bool = False,
) -> list[Activity]:
    stmt = select(Activity).where(Activity.user_id == user_id)
    if today_only:
        start_of_day = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
        stmt = stmt.where(Activity.created_at >= start_of_day)
    stmt = stmt.order_by(Activity.created_at.desc()).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_activity_summary(
    db: AsyncSession,
    user_id: str,
    days: int = 7,
) -> dict[str, object]:
    cutoff = datetime.now(UTC) - timedelta(days=days)
    stmt = (
        select(Activity)
        .where(Activity.user_id == user_id, Activity.created_at >= cutoff)
        .order_by(Activity.created_at.desc())
    )
    res = await db.execute(stmt)
    items = list(res.scalars().all())

    by_category: dict[str, int] = defaultdict(int)
    total_minutes = 0
    for item in items:
        by_category[item.category] += item.duration_minutes
        total_minutes += item.duration_minutes

    return {
        "days": days,
        "total_activities": len(items),
        "total_minutes": total_minutes,
        "by_category": dict(by_category),
    }
