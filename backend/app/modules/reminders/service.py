from __future__ import annotations

import logging
import re
from datetime import UTC, datetime, timedelta, tzinfo
from pathlib import Path
from zoneinfo import ZoneInfo

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import AsyncSessionLocal
from app.models.core import Reminder

logger = logging.getLogger(__name__)
scheduler = AsyncIOScheduler()

TIME_IN_RE = re.compile(
    r"\bin\s+(\d+(?:\.\d+)?)\s*(minutes?|mins?|m|hours?|hrs?|h)\b", re.IGNORECASE
)
CLOCK_RE = re.compile(
    r"\b(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?|am|pm)?\b", re.IGNORECASE
)


def resolve_user_timezone(tz_name: str | None = None) -> tzinfo:
    """Resolve configured timezone (supports IANA names like Asia/Kolkata, 'IST', or 'local')."""
    raw = (tz_name or get_settings().MIRA_TIMEZONE or "Asia/Kolkata").strip()
    if raw.upper() == "IST":
        raw = "Asia/Kolkata"
    if raw.lower() in {"", "local", "system"}:
        return datetime.now().astimezone().tzinfo or UTC
    try:
        return ZoneInfo(raw)
    except Exception:
        if Path("/etc/localtime").exists():
            return datetime.now().astimezone().tzinfo or UTC
        return datetime.now().astimezone().tzinfo or UTC


def parse_due_time(
    *,
    due_at: datetime | None = None,
    due_text: str | None = None,
    in_minutes: int | None = None,
    in_hours: float | None = None,
    tz_name: str | None = None,
) -> datetime:
    """Parse flexible due time ('3:00 p.m.', '15:00', 'in 10 minutes', ISO) into UTC datetime."""
    if due_at is not None:
        if due_at.tzinfo is None:
            return due_at.replace(tzinfo=resolve_user_timezone(tz_name)).astimezone(UTC)
        return due_at.astimezone(UTC)

    now_utc = datetime.now(UTC)
    if in_minutes is not None:
        return now_utc + timedelta(minutes=max(0, in_minutes))

    if due_text:
        text = due_text.strip()
        # Try ISO datetime string first
        try:
            iso_dt = datetime.fromisoformat(text)
            if iso_dt.tzinfo is None:
                iso_dt = iso_dt.replace(tzinfo=resolve_user_timezone(tz_name))
            return iso_dt.astimezone(UTC)
        except ValueError:
            pass

        rel = TIME_IN_RE.search(text)
        if rel:
            qty = float(rel.group(1))
            unit = rel.group(2).lower()
            if unit.startswith("m"):
                return now_utc + timedelta(minutes=qty)
            return now_utc + timedelta(hours=qty)

        # Match clock times such as '3:00 p.m.', '15:05', '3pm', '10:30 am'
        for m in CLOCK_RE.finditer(text):
            hr = int(m.group(1))
            mins = int(m.group(2) or 0)
            meridiem = (m.group(3) or "").lower().replace(".", "")
            has_colon = m.group(2) is not None
            if not meridiem and not has_colon:
                continue  # avoid mistaking bare numbers like '2' in title for a clock hour
            if hr > 23 or mins > 59:
                continue
            if meridiem == "pm" and hr < 12:
                hr += 12
            elif meridiem == "am" and hr == 12:
                hr = 0

            user_tz = resolve_user_timezone(tz_name)
            local_now = datetime.now(user_tz)
            candidate = local_now.replace(hour=hr, minute=mins, second=0, microsecond=0)
            if "tomorrow" in text.lower():
                candidate += timedelta(days=1)
            elif candidate < local_now - timedelta(minutes=2):
                # If requested clock time already passed by >2m today, roll to tomorrow
                candidate += timedelta(days=1)
            return candidate.astimezone(UTC)

    if in_hours is not None:
        return now_utc + timedelta(hours=max(0.0, float(in_hours)))
    return now_utc + timedelta(minutes=15)


async def _promote_due_reminders(db: AsyncSession, user_id: str | None = None) -> int:
    now = datetime.now(UTC)
    stmt = select(Reminder).where(Reminder.status == "scheduled", Reminder.due_at <= now)
    if user_id is not None:
        stmt = stmt.where(Reminder.user_id == user_id)
    due_items = list((await db.execute(stmt)).scalars().all())
    triggered_count = 0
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


async def check_due_reminders() -> int:
    """APScheduler job that checks for due reminders and promotes them to 'triggered'."""
    async with AsyncSessionLocal() as db:
        return await _promote_due_reminders(db)


def start_scheduler() -> None:
    if not scheduler.running:
        scheduler.add_job(
            check_due_reminders,
            "interval",
            seconds=10,
            id="mira_due_reminders",
            replace_existing=True,
        )
        scheduler.start()


def shutdown_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)


def scheduler_status() -> dict[str, object]:
    job = scheduler.get_job("mira_due_reminders") if scheduler.running else None
    return {
        "running": scheduler.running,
        "job_registered": job is not None,
        "interval_seconds": 10,
        "timezone": str(resolve_user_timezone()),
    }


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


async def list_reminders(
    db: AsyncSession, user_id: str, active_only: bool = False
) -> list[Reminder]:
    await _promote_due_reminders(db, user_id=user_id)
    stmt = select(Reminder).where(Reminder.user_id == user_id)
    if active_only:
        stmt = stmt.where(Reminder.status != "completed")
    stmt = stmt.order_by(Reminder.due_at.asc())
    return list((await db.execute(stmt)).scalars().all())


async def list_due_reminders(db: AsyncSession, user_id: str) -> list[Reminder]:
    """Promote any newly due scheduled reminders and return unacknowledged 'triggered' items."""
    await _promote_due_reminders(db, user_id=user_id)
    stmt = (
        select(Reminder)
        .where(Reminder.user_id == user_id, Reminder.status == "triggered")
        .order_by(Reminder.due_at.asc())
    )
    return list((await db.execute(stmt)).scalars().all())


async def complete_reminder(
    db: AsyncSession, user_id: str, reminder_id: str
) -> Reminder | None:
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


async def delete_reminder(
    db: AsyncSession, user_id: str, reminder_id_or_title: str
) -> bool:
    """Hard-delete a reminder by exact ID or matching title substring."""
    stmt = select(Reminder).where(Reminder.user_id == user_id)
    items = list((await db.execute(stmt)).scalars().all())
    needle = reminder_id_or_title.strip().lower()
    target = next(
        (r for r in items if r.id == reminder_id_or_title or needle in r.title.lower()),
        None,
    )
    if target is None:
        return False
    await db.delete(target)
    await db.commit()
    return True
