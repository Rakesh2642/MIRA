"""AI Scheduling Copilot, RFC 5545 RRULE engine, business-day follow-ups & approval gateway."""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.core import (
    CalendarEventProposal,
    FollowupRule,
    NotificationDelivery,
    PlanBlock,
    Reminder,
    ReminderOccurrence,
    SchedulingAuditEvent,
    SchedulingPreference,
)
from app.modules.reminders.service import parse_due_time, resolve_user_timezone

_DAY_TOKEN_MAP = {
    "monday": "MO",
    "mon": "MO",
    "tuesday": "TU",
    "tue": "TU",
    "wednesday": "WE",
    "wed": "WE",
    "thursday": "TH",
    "thu": "TH",
    "friday": "FR",
    "fri": "FR",
    "saturday": "SA",
    "sat": "SA",
    "sunday": "SU",
    "sun": "SU",
}
_RRULE_WEEKDAY_IDX = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}
_AUTO_REPLY_RE = re.compile(
    r"(?i)\b(out of office|auto[- ]?reply|automatic reply|ooo\b|on leave|vacation|mailer-daemon|undeliverable|delivery has failed)\b"
)


def _safe_json(raw: str | None, default: object) -> object:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def _compute_action_hash(kind: str, entity_id: str, payload: dict[str, object]) -> str:
    canonical = json.dumps(
        {"kind": kind, "id": entity_id, "payload": payload},
        sort_keys=True,
        separators=(",", ":"),
    )
    return f"sha256:{hashlib.sha256(canonical.encode('utf-8')).hexdigest()}"


async def _audit(
    db: AsyncSession,
    *,
    user_id: str,
    actor: str = "system",
    action: str,
    entity_type: str,
    entity_id: str,
    before: dict[str, object] | None = None,
    after: dict[str, object] | None = None,
) -> None:
    db.add(
        SchedulingAuditEvent(
            user_id=user_id,
            actor=actor,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            before_json=json.dumps(before or {}),
            after_json=json.dumps(after or {}),
            correlation_id=uuid.uuid4().hex[:12],
        )
    )


async def get_or_create_scheduling_preference(
    db: AsyncSession, user_id: str
) -> SchedulingPreference:
    pref = (
        await db.execute(
            select(SchedulingPreference).where(SchedulingPreference.user_id == user_id)
        )
    ).scalar_one_or_none()
    if pref is not None:
        return pref
    pref = SchedulingPreference(user_id=user_id, timezone="Asia/Kolkata")
    db.add(pref)
    await db.commit()
    await db.refresh(pref)
    return pref


async def update_scheduling_preference(
    db: AsyncSession, user_id: str, updates: dict[str, object]
) -> SchedulingPreference:
    pref = await get_or_create_scheduling_preference(db, user_id)
    before = {"timezone": pref.timezone, "global_paused": pref.global_paused}
    for key in (
        "timezone",
        "work_start",
        "work_end",
        "weekends_available",
        "quiet_hours_start",
        "quiet_hours_end",
        "no_meetings_before",
        "max_meetings_per_day",
        "meeting_buffer_minutes",
        "allow_auto_calendar_writes",
        "global_paused",
    ):
        if key in updates and updates[key] is not None:
            setattr(pref, key, updates[key])
    for json_key, attr in (
        ("lunch_window", "lunch_window_json"),
        ("focus_blocks", "focus_blocks_json"),
        ("holidays", "holidays_json"),
    ):
        if json_key in updates and updates[json_key] is not None:
            setattr(pref, attr, json.dumps(updates[json_key]))
    pref.updated_at = datetime.now(UTC)
    await _audit(
        db,
        user_id=user_id,
        actor="user",
        action="preferences_updated",
        entity_type="scheduling_preference",
        entity_id=pref.id,
        before=before,
        after={"timezone": pref.timezone, "global_paused": pref.global_paused},
    )
    await db.commit()
    await db.refresh(pref)
    return pref


def expand_rrule_next_utc(
    current_due_utc: datetime,
    *,
    rrule: str,
    tz_iana: str = "Asia/Kolkata",
) -> datetime:
    """Advance a recurring reminder preserving local wall-clock time across DST changes (RFC 5545)."""
    try:
        tz = ZoneInfo(tz_iana)
    except Exception:
        tz = resolve_user_timezone(tz_iana)

    local_cur = (
        current_due_utc.replace(tzinfo=UTC) if current_due_utc.tzinfo is None else current_due_utc
    ).astimezone(tz)
    wall_time = local_cur.timetz().replace(tzinfo=None)

    rule = rrule.upper().strip()
    if "FREQ=DAILY" in rule:
        nxt_date = local_cur.date() + timedelta(days=1)
        return datetime.combine(nxt_date, wall_time, tzinfo=tz).astimezone(UTC)

    byday_match = re.search(r"BYDAY=([A-Z,]+)", rule)
    if byday_match:
        allowed_days = {
            _RRULE_WEEKDAY_IDX[d.strip()]
            for d in byday_match.group(1).split(",")
            if d.strip() in _RRULE_WEEKDAY_IDX
        }
        if allowed_days:
            for offset in range(1, 8):
                cand_date = local_cur.date() + timedelta(days=offset)
                if cand_date.weekday() in allowed_days:
                    return datetime.combine(cand_date, wall_time, tzinfo=tz).astimezone(UTC)

    # Default weekly recurrence preserving local wall clock
    nxt_date = local_cur.date() + timedelta(days=7)
    return datetime.combine(nxt_date, wall_time, tzinfo=tz).astimezone(UTC)


def add_business_days(
    start_utc: datetime,
    business_days: int,
    *,
    weekends_available: bool = False,
    holidays: list[str] | None = None,
    tz_iana: str = "Asia/Kolkata",
) -> datetime:
    """Compute due instant after N business days respecting weekends & user-configured holidays."""
    try:
        tz = ZoneInfo(tz_iana)
    except Exception:
        tz = resolve_user_timezone(tz_iana)

    holiday_dates = set(holidays or [])
    cur = (start_utc.replace(tzinfo=UTC) if start_utc.tzinfo is None else start_utc).astimezone(tz)
    remaining = max(0, business_days)
    while remaining > 0:
        cur += timedelta(days=1)
        is_weekend = (not weekends_available) and cur.weekday() >= 5
        is_holiday = cur.date().isoformat() in holiday_dates
        if not is_weekend and not is_holiday:
            remaining -= 1
    return cur.astimezone(UTC)


def compute_deadline_urgency(due_at: datetime, now_utc: datetime | None = None) -> dict[str, object]:
    """Classify Section 3.3 deadline escalation ladder."""
    now = now_utc or datetime.now(UTC)
    target = due_at.replace(tzinfo=UTC) if due_at.tzinfo is None else due_at
    delta_hours = (target - now).total_seconds() / 3600.0
    if delta_hours < 0:
        return {"tier": "Overdue", "action": "Offer recovery plan; no silent manager alert"}
    if delta_hours <= 2:
        return {"tier": "Critical", "action": "High-priority push reminder"}
    if delta_hours <= 24:
        return {"tier": "Urgent", "action": "Push reminder and revised daily plan check"}
    if delta_hours <= 48:
        return {"tier": "Important", "action": "Highlight incomplete work & free slot"}
    return {"tier": "Informational", "action": "Show due date and effort estimate"}


async def interpret_schedule_request(
    db: AsyncSession,
    user_id: str,
    *,
    message: str,
    timezone_name: str | None = None,
) -> dict[str, object]:
    """Convert natural language into a validated typed scheduling proposal with NO side effects (Section 7.3 & 8)."""
    pref = await get_or_create_scheduling_preference(db, user_id)
    tz_iana = timezone_name or pref.timezone or "Asia/Kolkata"
    low = message.lower().strip()
    warnings: list[str] = []

    days_found: list[str] = []
    for token, code in _DAY_TOKEN_MAP.items():
        if re.search(rf"\b{token}\b", low) and code not in days_found:
            days_found.append(code)

    due_utc = parse_due_time(due_text=message, tz_name=tz_iana)
    try:
        tz_obj = ZoneInfo(tz_iana)
    except Exception:
        tz_obj = resolve_user_timezone(tz_iana)
    local_dt = due_utc.astimezone(tz_obj)

    rrule = ""
    recurrence = "once"
    if "every day" in low or "daily" in low:
        rrule = "FREQ=DAILY"
        recurrence = "daily"
    elif "weekday" in low:
        rrule = "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR"
        recurrence = "custom"
    elif days_found:
        rrule = f"FREQ=WEEKLY;BYDAY={','.join(days_found)}"
        recurrence = "custom"
    elif "every week" in low or "weekly" in low:
        rrule = "FREQ=WEEKLY"
        recurrence = "weekly"

    intent = "create_reminder"
    approval_required = False
    if "follow up" in low or "no response" in low or "if they do not confirm" in low:
        intent = "create_followup"
        approval_required = True
        warnings.append("External follow-up messages remain draft-only until human approval.")
    elif any(k in low for k in ("availability", "free slot", "free/busy", "when am i free")):
        intent = "find_availability"
    elif any(k in low for k in ("schedule meeting", "invite ", "calendar event", "book call")):
        intent = "create_event_proposal"
        approval_required = True
        warnings.append("External calendar invitations require explicit user approval.")
    elif rrule:
        intent = "create_recurring_reminder"

    cleaned_title = re.sub(
        r"(?i)^(remind me to|remind me|schedule|set a reminder to)\s+", "", message.strip()
    )
    needs_clarification = len(cleaned_title) < 3
    return {
        "proposal_id": str(uuid.uuid4()),
        "intent": intent,
        "needs_clarification": needs_clarification,
        "summary": message.strip(),
        "action": {
            "title": cleaned_title[:200] or "Scheduled Reminder",
            "due_at_utc": due_utc.isoformat(),
            "local_time": local_dt.strftime("%H:%M:%S"),
            "start_date": local_dt.date().isoformat(),
            "timezone": tz_iana,
            "recurrence": recurrence,
            "rrule": rrule,
            "skip_if_conflict": True,
        },
        "approval_required": approval_required,
        "warnings": warnings,
    }


async def snooze_reminder(
    db: AsyncSession, user_id: str, reminder_id: str, *, snooze_minutes: int = 15
) -> Reminder | None:
    item = (
        await db.execute(
            select(Reminder).where(Reminder.id == reminder_id, Reminder.user_id == user_id)
        )
    ).scalar_one_or_none()
    if item is None:
        return None
    before_due = item.due_at.isoformat()
    new_due = datetime.now(UTC) + timedelta(minutes=max(1, snooze_minutes))
    item.due_at = new_due
    item.snoozed_until = new_due
    item.status = "scheduled"
    item.suppress_reason = ""
    db.add(
        ReminderOccurrence(
            reminder_id=item.id,
            user_id=user_id,
            occurrence_key=f"snooze:{item.id}:{new_due.strftime('%Y%m%d%H%M%S')}",
            fire_at_utc=new_due,
            status="scheduled",
            snoozed_until=new_due,
        )
    )
    await _audit(
        db,
        user_id=user_id,
        actor="user",
        action="reminder_snoozed",
        entity_type="reminder",
        entity_id=item.id,
        before={"due_at": before_due},
        after={"due_at": new_due.isoformat(), "snooze_minutes": snooze_minutes},
    )
    await db.commit()
    await db.refresh(item)
    return item


async def update_reminder_fields(
    db: AsyncSession,
    user_id: str,
    reminder_id: str,
    *,
    title: str | None = None,
    due_at: datetime | None = None,
    recurrence: str | None = None,
    rrule: str | None = None,
    priority: str | None = None,
) -> Reminder | None:
    item = (
        await db.execute(
            select(Reminder).where(Reminder.id == reminder_id, Reminder.user_id == user_id)
        )
    ).scalar_one_or_none()
    if item is None:
        return None
    before = {"title": item.title, "due_at": item.due_at.isoformat(), "status": item.status}
    if title is not None and title.strip():
        item.title = title.strip()
    if due_at is not None:
        item.due_at = due_at.replace(tzinfo=UTC) if due_at.tzinfo is None else due_at.astimezone(UTC)
        item.status = "scheduled"
    if recurrence is not None:
        item.recurrence = recurrence
    if rrule is not None:
        item.rrule = rrule
    if priority is not None:
        item.priority = priority
    await _audit(
        db,
        user_id=user_id,
        actor="user",
        action="reminder_updated",
        entity_type="reminder",
        entity_id=item.id,
        before=before,
        after={"title": item.title, "due_at": item.due_at.isoformat()},
    )
    await db.commit()
    await db.refresh(item)
    return item


async def create_followup_rule(
    db: AsyncSession,
    user_id: str,
    *,
    title: str,
    trigger_type: str = "no_email_response",
    recipient: str = "",
    provider_ref: str = "",
    wait_business_days: int = 3,
    draft_message: str = "",
) -> FollowupRule:
    pref = await get_or_create_scheduling_preference(db, user_id)
    holidays: list[str] = list(_safe_json(pref.holidays_json, []))  # type: ignore[arg-type]
    deadline_utc = add_business_days(
        datetime.now(UTC),
        wait_business_days,
        weekends_available=pref.weekends_available,
        holidays=holidays,
        tz_iana=pref.timezone,
    )
    rule_id = str(uuid.uuid4())
    final_draft = (
        draft_message.strip()
        or f"Hi {recipient or 'there'}, following up gently on '{title}'. Let me know if you need any details!"
    )
    ahash = _compute_action_hash(
        "followup",
        rule_id,
        {"recipient": recipient, "draft_message": final_draft},
    )
    rule = FollowupRule(
        id=rule_id,
        user_id=user_id,
        title=title.strip(),
        trigger_type=trigger_type,
        recipient=recipient.strip(),
        provider_ref=provider_ref.strip(),
        wait_business_days=max(1, wait_business_days),
        deadline_at=deadline_utc,
        draft_message=final_draft,
        action_hash=ahash,
        status="waiting",
    )
    db.add(rule)
    await _audit(
        db,
        user_id=user_id,
        actor="user",
        action="followup_created",
        entity_type="followup_rule",
        entity_id=rule.id,
        after={"deadline_at": deadline_utc.isoformat(), "business_days": wait_business_days},
    )
    await db.commit()
    await db.refresh(rule)
    return rule


async def evaluate_followup_rule(
    db: AsyncSession,
    user_id: str,
    rule_id: str,
    *,
    incoming_reply_text: str = "",
    force_deadline_elapsed: bool = False,
) -> FollowupRule | None:
    """Evaluate email/invite response state cleanly (never treats OOO/bounce as a real reply)."""
    rule = (
        await db.execute(
            select(FollowupRule).where(FollowupRule.id == rule_id, FollowupRule.user_id == user_id)
        )
    ).scalar_one_or_none()
    if rule is None:
        return None
    txt = incoming_reply_text.strip()
    if txt:
        if _AUTO_REPLY_RE.search(txt):
            rule.auto_reply_detected = True
            rule.condition_json = json.dumps({"last_ignored_auto_reply": txt[:200]})
            # Do NOT close rule on out-of-office or bounce!
            if force_deadline_elapsed:
                rule.status = "approval_pending"
        else:
            rule.status = "reply_detected"
            rule.condition_json = json.dumps({"reply_excerpt": txt[:200]})
    else:
        dl = rule.deadline_at.replace(tzinfo=UTC) if rule.deadline_at.tzinfo is None else rule.deadline_at
        if force_deadline_elapsed or datetime.now(UTC) >= dl:
            rule.status = "approval_pending"

    await _audit(
        db,
        user_id=user_id,
        actor="system",
        action="followup_evaluated",
        entity_type="followup_rule",
        entity_id=rule.id,
        after={"status": rule.status, "auto_reply_detected": rule.auto_reply_detected},
    )
    await db.commit()
    await db.refresh(rule)
    return rule


async def find_availability_slots(
    db: AsyncSession,
    user_id: str,
    *,
    target_date_str: str | None = None,
    duration_minutes: int = 30,
) -> dict[str, object]:
    """Deterministic greedy slot finder respecting working hours, focus windows, lunch & conflicts (Section 8.3)."""
    pref = await get_or_create_scheduling_preference(db, user_id)
    try:
        tz = ZoneInfo(pref.timezone)
    except Exception:
        tz = resolve_user_timezone(pref.timezone)

    target_day = (
        date.fromisoformat(target_date_str)
        if target_date_str
        else datetime.now(tz).date()
    )
    start_str = pref.no_meetings_before or pref.work_start or "10:00"
    end_str = pref.work_end or "18:00"
    sh, sm = (int(x) for x in start_str.split(":"))
    eh, em = (int(x) for x in end_str.split(":"))

    day_start = datetime.combine(target_day, time(sh, sm), tzinfo=tz)
    day_end = datetime.combine(target_day, time(eh, em), tzinfo=tz)

    busy_windows: list[tuple[datetime, datetime, str]] = []
    lunch: dict[str, str] = dict(_safe_json(pref.lunch_window_json, {}))  # type: ignore[arg-type]
    if lunch.get("start") and lunch.get("end"):
        lh1, lm1 = (int(x) for x in lunch["start"].split(":"))
        lh2, lm2 = (int(x) for x in lunch["end"].split(":"))
        busy_windows.append(
            (
                datetime.combine(target_day, time(lh1, lm1), tzinfo=tz),
                datetime.combine(target_day, time(lh2, lm2), tzinfo=tz),
                "Lunch window",
            )
        )

    focus_list: list[dict[str, str]] = list(_safe_json(pref.focus_blocks_json, []))  # type: ignore[arg-type]
    for fb in focus_list:
        if fb.get("start") and fb.get("end"):
            fh1, fm1 = (int(x) for x in fb["start"].split(":"))
            fh2, fm2 = (int(x) for x in fb["end"].split(":"))
            busy_windows.append(
                (
                    datetime.combine(target_day, time(fh1, fm1), tzinfo=tz),
                    datetime.combine(target_day, time(fh2, fm2), tzinfo=tz),
                    "Protected focus block",
                )
            )

    proposals = list(
        (
            await db.execute(
                select(CalendarEventProposal).where(
                    CalendarEventProposal.user_id == user_id,
                    CalendarEventProposal.status.in_(["pending_approval", "approved"]),
                )
            )
        )
        .scalars()
        .all()
    )
    buf = timedelta(minutes=pref.meeting_buffer_minutes)
    for pr in proposals:
        ps = (pr.starts_at_utc.replace(tzinfo=UTC) if pr.starts_at_utc.tzinfo is None else pr.starts_at_utc).astimezone(tz)
        pe = (pr.ends_at_utc.replace(tzinfo=UTC) if pr.ends_at_utc.tzinfo is None else pr.ends_at_utc).astimezone(tz)
        if ps.date() == target_day:
            busy_windows.append((ps - buf, pe + buf, pr.title))

    blocks = list(
        (
            await db.execute(select(PlanBlock).where(PlanBlock.locked.is_(True)))
        )
        .scalars()
        .all()
    )
    for blk in blocks[:10]:
        bs = (blk.start_at.replace(tzinfo=UTC) if blk.start_at.tzinfo is None else blk.start_at).astimezone(tz)
        be = (blk.end_at.replace(tzinfo=UTC) if blk.end_at.tzinfo is None else blk.end_at).astimezone(tz)
        if bs.date() == target_day:
            busy_windows.append((bs, be, blk.title))

    step = timedelta(minutes=max(15, duration_minutes))
    candidate_slots: list[dict[str, str]] = []
    cursor = day_start
    while cursor + step <= day_end and len(candidate_slots) < 6:
        slot_end = cursor + step
        conflict = next((b for b in busy_windows if cursor < b[1] and slot_end > b[0]), None)
        if conflict is None:
            candidate_slots.append(
                {
                    "start_local": cursor.strftime("%Y-%m-%d %H:%M"),
                    "end_local": slot_end.strftime("%Y-%m-%d %H:%M"),
                    "start_utc": cursor.astimezone(UTC).isoformat(),
                    "end_utc": slot_end.astimezone(UTC).isoformat(),
                    "timezone": pref.timezone,
                    "rationale": f"Respects working hours ({start_str}-{end_str}), lunch, focus blocks, and {pref.meeting_buffer_minutes}m buffer.",
                }
            )
            cursor = slot_end + buf
        else:
            cursor = max(cursor + timedelta(minutes=15), conflict[1])

    return {
        "date": target_day.isoformat(),
        "timezone": pref.timezone,
        "duration_minutes": duration_minutes,
        "slots": candidate_slots,
    }


async def create_event_proposal(
    db: AsyncSession,
    user_id: str,
    *,
    title: str,
    starts_at: datetime,
    ends_at: datetime,
    participants: list[str] | None = None,
) -> CalendarEventProposal:
    if ends_at <= starts_at:
        raise ValueError("Event end time must be strictly after start time.")
    pref = await get_or_create_scheduling_preference(db, user_id)
    s_utc = starts_at.replace(tzinfo=UTC) if starts_at.tzinfo is None else starts_at.astimezone(UTC)
    e_utc = ends_at.replace(tzinfo=UTC) if ends_at.tzinfo is None else ends_at.astimezone(UTC)

    existing = list(
        (
            await db.execute(
                select(CalendarEventProposal).where(
                    CalendarEventProposal.user_id == user_id,
                    CalendarEventProposal.status.in_(["pending_approval", "approved"]),
                )
            )
        )
        .scalars()
        .all()
    )
    overlaps = []
    for ex in existing:
        ex_s = ex.starts_at_utc.replace(tzinfo=UTC) if ex.starts_at_utc.tzinfo is None else ex.starts_at_utc
        ex_e = ex.ends_at_utc.replace(tzinfo=UTC) if ex.ends_at_utc.tzinfo is None else ex.ends_at_utc
        if s_utc < ex_e and e_utc > ex_s:
            overlaps.append(ex.title)

    prop_id = str(uuid.uuid4())
    ahash = _compute_action_hash(
        "event_proposal",
        prop_id,
        {"title": title.strip(), "starts_at_utc": s_utc.isoformat(), "participants": participants or []},
    )
    prop = CalendarEventProposal(
        id=prop_id,
        user_id=user_id,
        title=title.strip(),
        starts_at_utc=s_utc,
        ends_at_utc=e_utc,
        timezone=pref.timezone,
        participants_json=json.dumps(participants or []),
        conflict_detected=bool(overlaps),
        conflict_details=(f"Overlaps with: {', '.join(overlaps)}" if overlaps else ""),
        action_hash=ahash,
        status="pending_approval",
    )
    db.add(prop)
    await _audit(
        db,
        user_id=user_id,
        actor="ai_copilot",
        action="event_proposal_created",
        entity_type="calendar_event_proposal",
        entity_id=prop.id,
        after={"conflict_detected": prop.conflict_detected, "status": prop.status},
    )
    await db.commit()
    await db.refresh(prop)
    return prop


async def list_scheduling_approvals(db: AsyncSession, user_id: str) -> list[dict[str, object]]:
    proposals = list(
        (
            await db.execute(
                select(CalendarEventProposal)
                .where(
                    CalendarEventProposal.user_id == user_id,
                    CalendarEventProposal.status == "pending_approval",
                )
                .order_by(CalendarEventProposal.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    followups = list(
        (
            await db.execute(
                select(FollowupRule)
                .where(
                    FollowupRule.user_id == user_id,
                    FollowupRule.status.in_(["approval_pending", "draft_ready"]),
                )
                .order_by(FollowupRule.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    items: list[dict[str, object]] = []
    for p in proposals:
        items.append(
            {
                "id": p.id,
                "kind": "event_proposal",
                "title": p.title,
                "summary": f"Send calendar proposal '{p.title}' ({p.starts_at_utc.isoformat()})",
                "conflict_detected": p.conflict_detected,
                "conflict_details": p.conflict_details,
                "action_hash": p.action_hash,
                "status": p.status,
            }
        )
    for f in followups:
        items.append(
            {
                "id": f.id,
                "kind": "followup",
                "title": f.title,
                "summary": f"Send follow-up to {f.recipient or 'contact'}: {f.draft_message[:120]}",
                "conflict_detected": False,
                "conflict_details": "",
                "action_hash": f.action_hash,
                "status": f.status,
            }
        )
    return items


async def decide_scheduling_approval(
    db: AsyncSession,
    user_id: str,
    *,
    kind: str,
    entity_id: str,
    approved: bool,
    action_hash: str,
) -> dict[str, object]:
    """Approve or reject external calendar proposal or follow-up message bound strictly to action_hash."""
    if kind == "event_proposal":
        row = (
            await db.execute(
                select(CalendarEventProposal).where(
                    CalendarEventProposal.id == entity_id,
                    CalendarEventProposal.user_id == user_id,
                )
            )
        ).scalar_one_or_none()
        if row is None:
            raise KeyError("Event proposal not found")
        if row.status != "pending_approval":
            raise ValueError(f"Proposal already '{row.status}'")
        if action_hash.strip() != row.action_hash:
            raise ValueError("Action hash mismatch; proposal payload changed.")
        row.status = "approved" if approved else "rejected"
        row.decided_at = datetime.now(UTC)
        await _audit(
            db,
            user_id=user_id,
            actor="user",
            action=f"event_proposal_{row.status}",
            entity_type="calendar_event_proposal",
            entity_id=row.id,
            after={"status": row.status},
        )
        await db.commit()
        return {"id": row.id, "kind": kind, "status": row.status}

    if kind == "followup":
        rule = (
            await db.execute(
                select(FollowupRule).where(
                    FollowupRule.id == entity_id,
                    FollowupRule.user_id == user_id,
                )
            )
        ).scalar_one_or_none()
        if rule is None:
            raise KeyError("Follow-up rule not found")
        if rule.status not in {"approval_pending", "draft_ready", "waiting"}:
            raise ValueError(f"Follow-up rule already '{rule.status}'")
        if action_hash.strip() != rule.action_hash:
            raise ValueError("Action hash mismatch; draft payload changed.")
        rule.status = "sent" if approved else "paused"
        await _audit(
            db,
            user_id=user_id,
            actor="user",
            action=f"followup_{rule.status}",
            entity_type="followup_rule",
            entity_id=rule.id,
            after={"status": rule.status},
        )
        await db.commit()
        return {"id": rule.id, "kind": kind, "status": rule.status}

    raise ValueError("Unsupported approval kind")


async def get_scheduling_metrics_and_deliveries(
    db: AsyncSession, user_id: str
) -> dict[str, object]:
    rems = list(
        (await db.execute(select(Reminder).where(Reminder.user_id == user_id))).scalars().all()
    )
    deliveries = list(
        (
            await db.execute(
                select(NotificationDelivery)
                .where(NotificationDelivery.user_id == user_id)
                .order_by(NotificationDelivery.created_at.desc())
                .limit(20)
            )
        )
        .scalars()
        .all()
    )
    audits = list(
        (
            await db.execute(
                select(SchedulingAuditEvent)
                .where(SchedulingAuditEvent.user_id == user_id)
                .order_by(SchedulingAuditEvent.created_at.desc())
                .limit(25)
            )
        )
        .scalars()
        .all()
    )
    return {
        "metrics": {
            "reminders_scheduled": sum(1 for r in rems if r.status == "scheduled"),
            "reminders_triggered": sum(1 for r in rems if r.status == "triggered"),
            "reminders_suppressed": sum(1 for r in rems if r.status == "suppressed"),
            "reminders_completed": sum(1 for r in rems if r.status == "completed"),
            "deliveries_logged": len(deliveries),
            "pending_tasks_linked": sum(1 for r in rems if r.related_task_id),
        },
        "deliveries": [
            {
                "id": d.id,
                "occurrence_id": d.occurrence_id,
                "channel": d.channel,
                "idempotency_key": d.idempotency_key,
                "status": d.status,
                "sent_at": d.sent_at.isoformat() if d.sent_at else None,
            }
            for d in deliveries
        ],
        "audit_events": [
            {
                "id": a.id,
                "actor": a.actor,
                "action": a.action,
                "entity_type": a.entity_type,
                "entity_id": a.entity_id,
                "correlation_id": a.correlation_id,
                "created_at": a.created_at.isoformat(),
            }
            for a in audits
        ],
    }
