import json
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.core import ActivityEvent, DailyPlan, FocusSession, PlanBlock, Task
from app.modules.productivity.capture import emit_activity_event


def compute_priority_score(
    task: Task,
    blocked_ids: set[str],
    now: datetime | None = None,
) -> tuple[float, str]:
    """Explainable priority formula (Blueprint Section 6.2)."""
    now_dt = now or datetime.now(UTC)
    imp_norm = max(1, min(5, task.importance)) / 5.0
    urg_norm = max(1, min(5, task.urgency)) / 5.0

    deadline_pressure = 0.2
    if task.deadline_at is not None:
        dl = task.deadline_at if task.deadline_at.tzinfo else task.deadline_at.replace(tzinfo=UTC)
        hours_left = (dl - now_dt).total_seconds() / 3600.0
        if hours_left <= 0:
            deadline_pressure = 1.0
        elif hours_left <= 24:
            deadline_pressure = 0.9
        elif hours_left <= 72:
            deadline_pressure = 0.65
        else:
            deadline_pressure = 0.35

    goal_alignment = 0.8 if task.project_id else 0.4
    dependency_impact = 0.9 if task.id in blocked_ids else 0.4
    effort_fit = 0.9 if task.remaining_minutes <= 45 else (0.6 if task.remaining_minutes <= 90 else 0.35)

    score = (
        0.25 * imp_norm
        + 0.20 * urg_norm
        + 0.20 * deadline_pressure
        + 0.15 * goal_alignment
        + 0.10 * dependency_impact
        + 0.10 * effort_fit
    )
    if task.deadline_at and task.is_hard_deadline and deadline_pressure >= 0.9:
        score += 0.15

    reasons = [
        f"importance={task.importance}/5",
        f"urgency={task.urgency}/5",
        f"{task.remaining_minutes}m effort",
    ]
    if task.deadline_at is not None:
        reasons.append("hard deadline" if task.is_hard_deadline else "deadline")
    return (round(score, 4), ", ".join(reasons))


def _overlaps(a_start: datetime, a_end: datetime, busy: list[tuple[datetime, datetime]]) -> bool:
    for b_start, b_end in busy:
        if a_start < b_end and a_end > b_start:
            return True
    return False


async def generate_daily_plan(
    db: AsyncSession,
    user_id: str,
    plan_date: str | None = None,
    work_start_hour: int = 9,
    work_end_hour: int = 18,
    scope: str | None = None,
    busy_windows: list[tuple[datetime, datetime]] | None = None,
) -> DailyPlan:
    """Constraint-based deterministic daily scheduler preserving locked blocks (Section 6.3 & 6.4)."""
    now = datetime.now(UTC)
    target_date = plan_date or now.strftime("%Y-%m-%d")
    day_base = datetime.strptime(target_date, "%Y-%m-%d").replace(tzinfo=UTC)
    day_start = day_base.replace(hour=work_start_hour, minute=0, second=0, microsecond=0)
    day_end = day_base.replace(hour=work_end_hour, minute=0, second=0, microsecond=0)

    # Check latest existing plan to preserve locked blocks & increment version
    prior = (
        await db.execute(
            select(DailyPlan)
            .where(DailyPlan.user_id == user_id, DailyPlan.plan_date == target_date)
            .options(selectinload(DailyPlan.blocks))
            .order_by(DailyPlan.version.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    locked_blocks = [b for b in (prior.blocks if prior else []) if b.locked]
    next_version = (prior.version + 1) if prior else 1

    occupied: list[tuple[datetime, datetime]] = list(busy_windows or [])
    locked_task_ids: set[str] = set()
    for lb in locked_blocks:
        s = lb.start_at if lb.start_at.tzinfo else lb.start_at.replace(tzinfo=UTC)
        e = lb.end_at if lb.end_at.tzinfo else lb.end_at.replace(tzinfo=UTC)
        occupied.append((s, e))
        if lb.task_id:
            locked_task_ids.add(lb.task_id)

    task_stmt = select(Task).where(
        Task.user_id == user_id,
        Task.status.in_(("pending", "open", "in_progress")),
    )
    if scope:
        norm = scope.upper()
        if norm == "WORK":
            task_stmt = task_stmt.where(Task.scope.in_(("WORK", "SHARED")))
        else:
            task_stmt = task_stmt.where(Task.scope == norm)
    eligible_tasks = list((await db.execute(task_stmt)).scalars().all())

    all_tasks = {
        t.id: t
        for t in (await db.execute(select(Task).where(Task.user_id == user_id))).scalars().all()
    }
    blocked_ids = {t.depends_on_task_id for t in eligible_tasks if t.depends_on_task_id}
    scored = []
    unscheduled: list[dict[str, str]] = []

    for task in eligible_tasks:
        if task.id in locked_task_ids:
            continue
        if task.depends_on_task_id:
            dep = all_tasks.get(task.depends_on_task_id)
            if dep is not None and dep.status != "completed":
                unscheduled.append(
                    {"task_id": task.id, "title": task.title, "reason": f"Waiting on dependency: {dep.title}"}
                )
                continue
        score, why = compute_priority_score(task, blocked_ids=blocked_ids, now=now)
        scored.append((score, why, task))

    scored.sort(key=lambda item: item[0], reverse=True)

    plan = DailyPlan(
        user_id=user_id,
        plan_date=target_date,
        version=next_version,
        state="draft",
        work_start_hour=work_start_hour,
        work_end_hour=work_end_hour,
    )
    db.add(plan)
    await db.flush()

    created_blocks: list[PlanBlock] = []
    # Re-create preserved locked blocks on new plan version
    for lb in locked_blocks:
        copy_block = PlanBlock(
            plan_id=plan.id,
            user_id=user_id,
            task_id=lb.task_id,
            title=lb.title,
            scope=lb.scope,
            start_at=lb.start_at,
            end_at=lb.end_at,
            locked=True,
            status=lb.status,
            score_explanation=lb.score_explanation or "User-locked block preserved",
        )
        db.add(copy_block)
        created_blocks.append(copy_block)

    cursor = day_start
    for score, why, task in scored:
        dur = max(15, min(240, task.remaining_minutes or task.estimated_minutes or 30))
        placed = False
        probe = cursor
        while probe + timedelta(minutes=dur) <= day_end:
            candidate_end = probe + timedelta(minutes=dur)
            if not _overlaps(probe, candidate_end, occupied):
                block = PlanBlock(
                    plan_id=plan.id,
                    user_id=user_id,
                    task_id=task.id,
                    title=task.title,
                    scope=task.scope,
                    start_at=probe,
                    end_at=candidate_end,
                    locked=task.flexibility == "locked",
                    status="scheduled",
                    score_explanation=f"score={score:.2f} ({why})",
                )
                db.add(block)
                created_blocks.append(block)
                occupied.append((probe, candidate_end))
                cursor = candidate_end + timedelta(minutes=5)  # 5-min buffer
                placed = True
                break
            probe += timedelta(minutes=15)

        if not placed:
            unscheduled.append(
                {
                    "task_id": task.id,
                    "title": task.title,
                    "reason": "No capacity in today's working hours; suggested tomorrow.",
                }
            )

    plan.unscheduled_json = json.dumps(unscheduled)
    plan.rationale_summary = (
        f"Scheduled {len(created_blocks)} block(s) across {work_start_hour:02d}:00–{work_end_hour:02d}:00 UTC; "
        f"{len(unscheduled)} task(s) deferred."
    )
    await db.commit()
    return await get_plan_by_id(db, user_id, plan.id)  # type: ignore[return-value]


async def get_plan_by_id(db: AsyncSession, user_id: str, plan_id: str) -> DailyPlan | None:
    return (
        await db.execute(
            select(DailyPlan)
            .where(DailyPlan.id == plan_id, DailyPlan.user_id == user_id)
            .options(selectinload(DailyPlan.blocks))
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()


async def get_today_plan(db: AsyncSession, user_id: str, plan_date: str | None = None) -> DailyPlan | None:
    target_date = plan_date or datetime.now(UTC).strftime("%Y-%m-%d")
    return (
        await db.execute(
            select(DailyPlan)
            .where(DailyPlan.user_id == user_id, DailyPlan.plan_date == target_date)
            .options(selectinload(DailyPlan.blocks))
            .order_by(DailyPlan.version.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


async def accept_plan(db: AsyncSession, user_id: str, plan_id: str) -> DailyPlan | None:
    plan = await get_plan_by_id(db, user_id, plan_id)
    if plan is None:
        return None
    plan.state = "accepted"
    await emit_activity_event(
        db,
        user_id=user_id,
        event_type="plan.revised",
        entity_type="plan",
        entity_id=plan.id,
        outcome="accepted",
    )
    await db.commit()
    return await get_plan_by_id(db, user_id, plan.id)


async def toggle_block_lock(
    db: AsyncSession, user_id: str, block_id: str, locked: bool
) -> PlanBlock | None:
    block = (
        await db.execute(
            select(PlanBlock).where(PlanBlock.id == block_id, PlanBlock.user_id == user_id)
        )
    ).scalar_one_or_none()
    if block is None:
        return None
    block.locked = locked
    await db.commit()
    await db.refresh(block)
    return block


async def detect_missed_blocks(db: AsyncSession, user_id: str) -> list[dict[str, object]]:
    """Surface elapsed scheduled blocks lacking completion confirmation (Section 5.2)."""
    now = datetime.now(UTC)
    plan = await get_today_plan(db, user_id)
    if plan is None:
        return []
    tasks = {
        t.id: t
        for t in (await db.execute(select(Task).where(Task.user_id == user_id))).scalars().all()
    }
    missed: list[dict[str, object]] = []
    for blk in plan.blocks:
        end_at = blk.end_at if blk.end_at.tzinfo else blk.end_at.replace(tzinfo=UTC)
        task = tasks.get(blk.task_id) if blk.task_id else None
        if end_at < now and blk.status == "scheduled" and (task is None or task.status != "completed"):
            missed.append(
                {
                    "block_id": blk.id,
                    "task_id": blk.task_id,
                    "title": blk.title,
                    "ended_at": end_at.isoformat(),
                    "prompt": f"'{blk.title}' block ended without an update. Is it finished, still in progress, or should I reschedule it?",
                }
            )
    return missed


async def start_focus_session(
    db: AsyncSession,
    user_id: str,
    title: str,
    task_id: str | None = None,
    scope: str = "UNCLASSIFIED",
) -> FocusSession:
    session = FocusSession(
        user_id=user_id,
        task_id=task_id,
        title=title.strip() or "Focus Session",
        scope=scope,
        status="running",
    )
    db.add(session)
    await db.flush()
    await emit_activity_event(
        db,
        user_id=user_id,
        event_type="task.started",
        entity_type="focus_session",
        entity_id=session.id,
        scope=scope,
        metadata={"title": session.title, "task_id": task_id},
    )
    await db.commit()
    await db.refresh(session)
    return session


async def stop_focus_session(
    db: AsyncSession,
    user_id: str,
    session_id: str,
    pause_only: bool = False,
) -> FocusSession | None:
    session = (
        await db.execute(
            select(FocusSession).where(
                FocusSession.id == session_id, FocusSession.user_id == user_id
            )
        )
    ).scalar_one_or_none()
    if session is None:
        return None
    now = datetime.now(UTC)
    started = session.started_at if session.started_at.tzinfo else session.started_at.replace(tzinfo=UTC)
    elapsed = max(0, int((now - started).total_seconds()))
    session.accumulated_seconds += elapsed
    session.ended_at = now
    session.status = "paused" if pause_only else "stopped"
    await emit_activity_event(
        db,
        user_id=user_id,
        event_type="task.paused" if pause_only else "task.stopped",
        entity_type="focus_session",
        entity_id=session.id,
        scope=session.scope,
        duration_seconds=session.accumulated_seconds,
        outcome=session.status,
    )
    await db.commit()
    await db.refresh(session)
    return session


async def list_activity_events(
    db: AsyncSession,
    user_id: str,
    scope: str | None = None,
    limit: int = 40,
) -> list[ActivityEvent]:
    stmt = select(ActivityEvent).where(ActivityEvent.user_id == user_id)
    if scope:
        norm = scope.upper()
        if norm == "WORK":
            stmt = stmt.where(ActivityEvent.scope.in_(("WORK", "SHARED")))
        else:
            stmt = stmt.where(ActivityEvent.scope == norm)
    stmt = stmt.order_by(ActivityEvent.occurred_at.desc()).limit(limit)
    return list((await db.execute(stmt)).scalars().all())


async def build_daily_report(
    db: AsyncSession,
    user_id: str,
    report_date: str | None = None,
    scope: str | None = None,
) -> dict[str, object]:
    """Evidence-based Daily Report respecting strict Work/Personal isolation (Section 17.1)."""
    now = datetime.now(UTC)
    target_date = report_date or now.strftime("%Y-%m-%d")

    task_stmt = select(Task).where(Task.user_id == user_id)
    focus_stmt = select(FocusSession).where(FocusSession.user_id == user_id)
    if scope:
        norm = scope.upper()
        if norm == "WORK":
            task_stmt = task_stmt.where(Task.scope.in_(("WORK", "SHARED")))
            focus_stmt = focus_stmt.where(FocusSession.scope.in_(("WORK", "SHARED")))
        else:
            task_stmt = task_stmt.where(Task.scope == norm)
            focus_stmt = focus_stmt.where(FocusSession.scope == norm)

    tasks = list((await db.execute(task_stmt)).scalars().all())
    focus_sessions = list((await db.execute(focus_stmt)).scalars().all())
    plan = await get_today_plan(db, user_id, plan_date=target_date)

    completed = [t for t in tasks if t.status == "completed"]
    open_tasks = [t for t in tasks if t.status in {"pending", "open", "in_progress"}]
    blocked = [t for t in tasks if t.status == "blocked"]
    overdue = [
        t
        for t in open_tasks
        if t.deadline_at is not None
        and (t.deadline_at if t.deadline_at.tzinfo else t.deadline_at.replace(tzinfo=UTC)) < now
    ]

    scheduled_minutes = 0
    if plan:
        for blk in plan.blocks:
            if scope:
                norm = scope.upper()
                if norm == "WORK" and blk.scope not in {"WORK", "SHARED"}:
                    continue
                if norm != "WORK" and blk.scope != norm:
                    continue
            s = blk.start_at if blk.start_at.tzinfo else blk.start_at.replace(tzinfo=UTC)
            e = blk.end_at if blk.end_at.tzinfo else blk.end_at.replace(tzinfo=UTC)
            scheduled_minutes += max(0, int((e - s).total_seconds() // 60))

    tracked_focus_minutes = sum(fs.accumulated_seconds for fs in focus_sessions) // 60
    return {
        "date": target_date,
        "scope_filter": scope.upper() if scope else "ALL",
        "completed_count": len(completed),
        "open_count": len(open_tasks),
        "blocked_count": len(blocked),
        "overdue_count": len(overdue),
        "scheduled_minutes": scheduled_minutes,
        "tracked_focus_minutes": tracked_focus_minutes,
        "completed_titles": [t.title for t in completed[:10]],
        "open_titles": [t.title for t in open_tasks[:10]],
        "blocked_titles": [t.title for t in blocked[:10]],
    }
