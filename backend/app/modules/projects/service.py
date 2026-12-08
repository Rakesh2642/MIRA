import json

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.core import MemoryRecord, Project, ProjectMilestone, Task


async def create_project(
    db: AsyncSession,
    user_id: str,
    name: str,
    description: str | None = None,
    objectives: str | None = None,
    tech_notes: str | None = None,
    github_repo: str | None = None,
    business_outcome: str | None = None,
    sprint_name: str = "Sprint 1",
    start_date: str | None = None,
    deadline: str | None = None,
    budget_notes: str = "",
    epics: list[str] | None = None,
) -> Project:
    project = Project(
        user_id=user_id,
        name=name.strip(),
        description=description,
        objectives=objectives,
        tech_notes=tech_notes,
        github_repo=github_repo,
        business_outcome=business_outcome,
        sprint_name=sprint_name,
        start_date=start_date,
        deadline=deadline,
        budget_notes=budget_notes,
        epics_json=json.dumps(epics or []),
    )
    db.add(project)
    await db.commit()
    return await get_project(db, user_id, project.id)  # type: ignore[return-value]


async def get_project(db: AsyncSession, user_id: str, project_id: str) -> Project | None:
    stmt = (
        select(Project)
        .where(Project.id == project_id, Project.user_id == user_id)
        .options(selectinload(Project.milestones))
        .execution_options(populate_existing=True)
    )
    res = await db.execute(stmt)
    return res.scalar_one_or_none()


async def list_projects(db: AsyncSession, user_id: str) -> list[Project]:
    stmt = (
        select(Project)
        .where(Project.user_id == user_id)
        .options(selectinload(Project.milestones))
        .order_by(Project.created_at.desc())
    )
    res = await db.execute(stmt)
    return list(res.scalars().all())


async def add_milestone(
    db: AsyncSession,
    user_id: str,
    project_id: str,
    title: str,
) -> Project | None:
    project = await get_project(db, user_id, project_id)
    if project is None:
        return None
    db.add(ProjectMilestone(project_id=project.id, title=title.strip()))
    await db.commit()
    return await get_project(db, user_id, project.id)


async def toggle_milestone(
    db: AsyncSession,
    user_id: str,
    project_id: str,
    milestone_id: str,
) -> Project | None:
    project = await get_project(db, user_id, project_id)
    if project is None:
        return None
    milestone = next((m for m in project.milestones if m.id == milestone_id), None)
    if milestone is None:
        return None
    milestone.status = "completed" if milestone.status != "completed" else "pending"
    await db.commit()
    return await get_project(db, user_id, project.id)


async def get_project_state(
    db: AsyncSession, user_id: str, project_id: str
) -> dict[str, object] | None:
    """Build canonical project state projection from milestones, tasks, and decisions (Section 13.3)."""
    project = await get_project(db, user_id, project_id)
    if project is None:
        return None

    tasks = list(
        (
            await db.execute(
                select(Task)
                .where(Task.user_id == user_id, Task.project_id == project.id)
                .order_by(Task.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    decisions = list(
        (
            await db.execute(
                select(MemoryRecord)
                .where(
                    MemoryRecord.user_id == user_id,
                    MemoryRecord.status == "active",
                    MemoryRecord.memory_type == "decision",
                )
                .order_by(MemoryRecord.updated_at.desc())
                .limit(10)
            )
        )
        .scalars()
        .all()
    )

    completed_ms = [m.title for m in project.milestones if m.status == "completed"]
    pending_ms = [m.title for m in project.milestones if m.status != "completed"]
    pending_tasks = [
        {"id": t.id, "title": t.title, "status": t.status, "priority": t.priority}
        for t in tasks
        if t.status in {"proposed", "pending", "open", "in_progress"}
    ]
    blocked_tasks = [
        {"id": t.id, "title": t.title, "priority": t.priority}
        for t in tasks
        if t.status == "blocked"
    ]
    completed_tasks_count = sum(1 for t in tasks if t.status == "completed")

    next_action = (
        pending_tasks[0]["title"]
        if pending_tasks
        else (pending_ms[0] if pending_ms else "All milestones completed")
    )
    phase = "blocked" if blocked_tasks else ("completed" if not pending_ms and completed_ms else project.status)

    return {
        "project_id": project.id,
        "name": project.name,
        "goal": project.objectives or project.description or project.name,
        "current_phase": phase,
        "completed_milestones": completed_ms,
        "pending_milestones": pending_ms,
        "pending_tasks": pending_tasks,
        "blocked_tasks": blocked_tasks,
        "completed_tasks_count": completed_tasks_count,
        "key_decisions": [d.content for d in decisions if project.name.lower() in d.content.lower()][:5],
        "next_action": next_action,
        "last_updated_at": project.created_at,
    }
