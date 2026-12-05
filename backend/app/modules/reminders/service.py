import logging
from datetime import UTC, datetime, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.models.core import Reminder

logger = logging.getLogger(__name__)
scheduler = AsyncIOScheduler()


async def check_due_reminders() -> int:
    """APScheduler job that checks for due reminders and triggers them."""
    now = datetime.now(UTC)
    triggered_count = 0
    async with AsyncSessionLocal() as db:
        res = await db.execute(
            select(Reminder).where(Reminder.status == "scheduled", Reminder.due_at <= now)
        )
        due_items = list(res.scalars().all())
        for item in due_items:
            if item.recurrence == "daily":
                item.due_at = item.due_at + timedelta(days=1)
            elif item.recurrence == "weekly":
                item.due_at = item.due_at + timedelta(weeks=1)
            else:
                item.status = "triggered"
            triggered_count += 1
            logger.info("Triggered MIRA reminder: %s (%s)", item.title, item.id)
        if triggered_count:
            await db.commit()
    return triggered_count


def start_scheduler() -> None:
    if not scheduler.running:
        scheduler.add_job(
            check_due_reminders,
            "interval",
            seconds=30,
            id="mira_due_reminders",
            replace_existing=True,
        )
        scheduler.start()


def shutdown_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)


async def create_reminder(
    db: AsyncSession,
    user_id: str,
    title: str,
    due_at: datetime,
    recurrence: str = "once",
) -> Reminder:
    reminder = Reminder(
        user_id=user_id,
        title=title.strip(),
        due_at=due_at,
        recurrence=recurrence,
        status="scheduled",
    )
    db.add(reminder)
    await db.commit()
    await db.refresh(reminder)
    return reminder


async def list_reminders(db: AsyncSession, user_id: str) -> list[Reminder]:
    res = await db.execute(
        select(Reminder).where(Reminder.user_id == user_id).order_by(Reminder.due_at.asc())
    )
    return list(res.scalars().all())


async def complete_reminder(db: AsyncSession, user_id: str, reminder_id: str) -> Reminder | None:
    res = await db.execute(
        select(Reminder).where(Reminder.id == reminder_id, Reminder.user_id == user_id)
    )
    reminder = res.scalar_one_or_none()
    if reminder is None:
        return None
    reminder.status = "completed"
    await db.commit()
    await db.refresh(reminder)
    return reminder
