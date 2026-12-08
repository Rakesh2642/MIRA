from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.core import Task

ALLOWED_TASK_TRANSITIONS: dict[str, set[str]] = {
    "proposed": {"open", "pending", "cancelled"},
    "pending": {"open", "in_progress", "blocked", "ready_for_qa", "completed", "cancelled"},
    "open": {"in_progress", "blocked", "ready_for_qa", "completed", "cancelled"},
    "in_progress": {"open", "blocked", "ready_for_qa", "completed", "cancelled"},
    "blocked": {"open", "in_progress", "ready_for_qa", "completed", "cancelled"},
    "ready_for_qa": {"in_progress", "blocked", "completed"},
    "completed": set(),  # Reopened only when explicit_reopen=True
    "cancelled": set(),
}


async def create_task(
    db: AsyncSession,
    user_id: str,
    title: str,
    description: str | None = None,
    priority: str = "medium",
    project_id: str | None = None,
    status: str = "pending",
    source_message_id: str | None = None,
    scope: str = "UNCLASSIFIED",
    importance: int = 3,
    urgency: int = 3,
    estimated_minutes: int = 30,
    deadline_at: datetime | None = None,
    is_hard_deadline: bool = False,
    depends_on_task_id: str | None = None,
    ticket_key: str = "",
    task_type: str = "task",
    required_skills: list[str] | None = None,
    assignee_name: str = "",
) -> Task:
    import json

    normalized_scope = scope.upper() if scope.upper() in {"WORK", "PERSONAL", "SHARED", "UNCLASSIFIED"} else "UNCLASSIFIED"
    task = Task(
        user_id=user_id,
        project_id=project_id,
        title=title,
        description=description,
        priority=priority,
        status=status if status in ALLOWED_TASK_TRANSITIONS else "pending",
        source_message_id=source_message_id,
        scope=normalized_scope,
        importance=max(1, min(5, importance)),
        urgency=max(1, min(5, urgency)),
        estimated_minutes=max(5, estimated_minutes),
        remaining_minutes=max(5, estimated_minutes),
        deadline_at=deadline_at,
        is_hard_deadline=is_hard_deadline,
        depends_on_task_id=depends_on_task_id,
        ticket_key=ticket_key.strip().upper(),
        task_type=task_type.strip() or "task",
        required_skills_json=json.dumps(required_skills or []),
        assignee_name=assignee_name.strip(),
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    return task


async def list_tasks(
    db: AsyncSession,
    user_id: str,
    status: str | None = None,
    scope: str | None = None,
    limit: int = 50,
) -> list[Task]:
    stmt = select(Task).where(Task.user_id == user_id)
    if status:
        stmt = stmt.where(Task.status == status)
    if scope:
        norm = scope.upper()
        if norm == "WORK":
            stmt = stmt.where(Task.scope.in_(("WORK", "SHARED")))
        else:
            stmt = stmt.where(Task.scope == norm)
    stmt = stmt.order_by(Task.created_at.desc()).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def complete_task(
    db: AsyncSession,
    user_id: str,
    task_id: str,
    completion_evidence: str | None = None,
) -> Task | None:
    stmt = select(Task).where(Task.id == task_id, Task.user_id == user_id)
    result = await db.execute(stmt)
    task = result.scalar_one_or_none()
    if task is None:
        return None
    task.status = "completed"
    task.completed_at = datetime.now(UTC)
    if completion_evidence:
        task.completion_evidence = completion_evidence
    await db.commit()
    await db.refresh(task)
    return task


async def update_task_state(
    db: AsyncSession,
    user_id: str,
    task_id: str,
    new_status: str | None = None,
    priority: str | None = None,
    title: str | None = None,
    description: str | None = None,
    completion_evidence: str | None = None,
    explicit_reopen: bool = False,
) -> Task | None:
    """Apply validated Section 13.1 task lifecycle transitions."""
    stmt = select(Task).where(Task.id == task_id, Task.user_id == user_id)
    task = (await db.execute(stmt)).scalar_one_or_none()
    if task is None:
        return None

    if new_status and new_status != task.status:
        if new_status not in ALLOWED_TASK_TRANSITIONS:
            raise ValueError(f"Unsupported task status: {new_status}")
        if task.status in {"completed", "cancelled"}:
            if not explicit_reopen or new_status != "open":
                raise ValueError(
                    f"Cannot transition from {task.status} to {new_status} without explicit_reopen=True"
                )
        elif new_status not in ALLOWED_TASK_TRANSITIONS.get(task.status, set()):
            raise ValueError(f"Invalid transition from {task.status} to {new_status}")

        task.status = new_status
        if new_status == "completed":
            task.completed_at = datetime.now(UTC)
            if completion_evidence:
                task.completion_evidence = completion_evidence
        elif new_status == "open":
            task.completed_at = None

    if priority:
        task.priority = priority
    if title:
        task.title = title.strip()
    if description is not None:
        task.description = description

    await db.commit()
    await db.refresh(task)
    return task
