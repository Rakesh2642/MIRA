from __future__ import annotations

import json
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
from app.models.core import (
    NotificationDelivery,
    Reminder,
    ReminderOccurrence,
    SchedulingPreference,
    Task,
)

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
    from app.modules.reminders.copilot import expand_rrule_next_utc

    now = datetime.now(UTC)
    stmt = select(Reminder).where(Reminder.status == "scheduled", Reminder.due_at <= now)
    if user_id is not None:
        stmt = stmt.where(Reminder.user_id == user_id)
    due_items = list((await db.execute(stmt)).scalars().all())
    if not due_items:
        return 0

    user_ids = {item.user_id for item in due_items}
    pref_rows = list(
        (
            await db.execute(
                select(SchedulingPreference).where(SchedulingPreference.user_id.in_(user_ids))
            )
        )
        .scalars()
        .all()
    )
    prefs_by_user = {p.user_id: p for p in pref_rows}

    triggered_count = 0
    for item in due_items:
        pref = prefs_by_user.get(item.user_id)
        if pref and pref.global_paused:
            item.suppress_reason = "Paused by user global automation toggle"
            continue

        # Spec Section 3.2: Re-read linked task completion before dispatching notification!
        if item.related_task_id:
            linked_task = (
                await db.execute(select(Task).where(Task.id == item.related_task_id))
            ).scalar_one_or_none()
            if linked_task is not None and linked_task.status == "completed":
                item.status = "suppressed"
                item.suppress_reason = f"Linked task '{linked_task.title}' already completed"
                continue

        # Record durable occurrence & idempotent delivery rows (Section 6.2 & 10.1)
        occ_key = f"{item.id}:{item.due_at.strftime('%Y%m%d%H%M%S')}"
        occ = (
            await db.execute(
                select(ReminderOccurrence).where(
                    ReminderOccurrence.reminder_id == item.id,
                    ReminderOccurrence.occurrence_key == occ_key,
                )
            )
        ).scalar_one_or_none()
        if occ is None:
            occ = ReminderOccurrence(
                reminder_id=item.id,
                user_id=item.user_id,
                occurrence_key=occ_key,
                fire_at_utc=item.due_at,
                status="sent",
            )
            db.add(occ)
            await db.flush()

        channels = ["IN_APP"]
        try:
            parsed_ch = json.loads(item.channels_json or '["IN_APP"]')
            if isinstance(parsed_ch, list) and parsed_ch:
                channels = [str(c) for c in parsed_ch]
        except json.JSONDecodeError:
            pass

        for ch in channels:
            idem_key = f"{occ.id}:{ch}"
            existing_del = (
                await db.execute(
                    select(NotificationDelivery).where(
                        NotificationDelivery.idempotency_key == idem_key
                    )
                )
            ).scalar_one_or_none()
            if existing_del is None:
                db.add(
                    NotificationDelivery(
                        occurrence_id=occ.id,
                        user_id=item.user_id,
                        channel=ch,
                        idempotency_key=idem_key,
                        provider_message_id=f"mira-{occ.id[:8]}-{ch.lower()}",
                        status="sent",
                        sent_at=now,
                    )
                )

        if item.rrule:
            item.due_at = expand_rrule_next_utc(
                item.due_at,
                rrule=item.rrule,
                tz_iana=item.timezone_iana or "Asia/Kolkata",
            )
        elif item.recurrence == "daily":
            item.due_at = expand_rrule_next_utc(
                item.due_at,
                rrule="FREQ=DAILY",
                tz_iana=item.timezone_iana or "Asia/Kolkata",
            )
        elif item.recurrence == "weekly":
            item.due_at = expand_rrule_next_utc(
                item.due_at,
                rrule="FREQ=WEEKLY",
                tz_iana=item.timezone_iana or "Asia/Kolkata",
            )
        else:
            item.status = "triggered"
            if item.escalation_enabled and item.escalation_count < item.max_escalations:
                item.escalation_count += 1
        triggered_count += 1
        logger.info("Triggered MIRA reminder: %s (%s)", item.title, item.id)
    if triggered_count or any(i.status == "suppressed" for i in due_items):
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
    *,
    reminder_type: str = "time",
    timezone_iana: str = "Asia/Kolkata",
    rrule: str = "",
    priority: str = "medium",
    related_task_id: str | None = None,
    related_event_id: str | None = None,
    channels: list[str] | None = None,
    escalation_enabled: bool = False,
) -> Reminder:
    utc_due = due_at.replace(tzinfo=UTC) if due_at.tzinfo is None else due_at.astimezone(UTC)
    tz = resolve_user_timezone(timezone_iana)
    wall = utc_due.astimezone(tz).strftime("%H:%M:%S")
    reminder = Reminder(
        user_id=user_id,
        title=title.strip(),
        reminder_type=reminder_type,
        due_at=utc_due,
        timezone_iana=timezone_iana,
        local_wall_time=wall,
        recurrence=recurrence,
        rrule=rrule.strip().upper(),
        priority=priority,
        related_task_id=related_task_id,
        related_event_id=related_event_id,
        channels_json=json.dumps(channels or ["IN_APP", "PUSH"]),
        escalation_enabled=escalation_enabled,
        status="scheduled",
    )
    db.add(reminder)
    await db.flush()
    db.add(
        ReminderOccurrence(
            reminder_id=reminder.id,
            user_id=user_id,
            occurrence_key=f"{reminder.id}:{utc_due.strftime('%Y%m%d%H%M%S')}",
            fire_at_utc=utc_due,
            status="scheduled",
        )
    )
    await db.commit()
    await db.refresh(reminder)
    return reminder


async def list_reminders(
    db: AsyncSession, user_id: str, active_only: bool = False
) -> list[Reminder]:
    await _promote_due_reminders(db, user_id=user_id)
    stmt = select(Reminder).where(Reminder.user_id == user_id)
    if active_only:
        stmt = stmt.where(Reminder.status.notin_(["completed", "cancelled", "suppressed"]))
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
    now = datetime.now(UTC)
    reminder.status = "completed"
    occ_rows = list(
        (
            await db.execute(
                select(ReminderOccurrence).where(
                    ReminderOccurrence.reminder_id == reminder.id,
                    ReminderOccurrence.status == "scheduled",
                )
            )
        )
        .scalars()
        .all()
    )
    for occ in occ_rows:
        occ.status = "completed"
        occ.completed_at = now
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
