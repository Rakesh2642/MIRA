from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.core import Project, ProjectMilestone


async def create_project(
    db: AsyncSession,
    user_id: str,
    name: str,
    description: str | None = None,
    objectives: str | None = None,
    tech_notes: str | None = None,
    github_repo: str | None = None,
) -> Project:
    project = Project(
        user_id=user_id,
        name=name.strip(),
        description=description,
        objectives=objectives,
        tech_notes=tech_notes,
        github_repo=github_repo,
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
