from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.core import Task


async def create_task(
    db: AsyncSession,
    user_id: str,
    title: str,
    description: str | None = None,
    priority: str = "medium",
) -> Task:
    task = Task(
        user_id=user_id,
        title=title,
        description=description,
        priority=priority,
        status="pending",
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    return task


async def list_tasks(
    db: AsyncSession,
    user_id: str,
    status: str | None = None,
    limit: int = 20,
) -> list[Task]:
    stmt = select(Task).where(Task.user_id == user_id)
    if status:
        stmt = stmt.where(Task.status == status)
    stmt = stmt.order_by(Task.created_at.desc()).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def complete_task(db: AsyncSession, user_id: str, task_id: str) -> Task | None:
    stmt = select(Task).where(Task.id == task_id, Task.user_id == user_id)
    result = await db.execute(stmt)
    task = result.scalar_one_or_none()
    if task is None:
        return None
    task.status = "completed"
    await db.commit()
    await db.refresh(task)
    return task
