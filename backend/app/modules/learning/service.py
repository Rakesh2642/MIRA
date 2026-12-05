import logging

from google import genai
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.models.core import LearningGoal, LearningProgress

logger = logging.getLogger(__name__)


async def _generate_roadmap_markdown(topic: str, target_days: int) -> str:
    settings = get_settings()
    if settings.gemini_configured:
        try:
            client = genai.Client(api_key=settings.GEMINI_API_KEY)
            prompt = (
                f"Create a concise, structured {target_days}-day learning roadmap for '{topic}' "
                "grouped by weekly milestones with daily focus and practice exercises."
            )
            resp = await client.aio.models.generate_content(
                model=settings.GEMINI_TEXT_MODEL,
                contents=prompt,
            )
            if resp.text:
                return resp.text.strip()
        except Exception as exc:
            logger.warning("Gemini roadmap generation failed, using fallback: %s", exc)

    phase_days = max(1, target_days // 4)
    return (
        f"# {target_days}-Day {topic} Learning Roadmap\n\n"
        f"- **Phase 1 (Days 1–{phase_days})**: Core fundamentals, terminology, and mental models of {topic}.\n"
        f"- **Phase 2 (Days {phase_days + 1}–{phase_days * 2})**: Hands-on exercises, architecture patterns, and tooling.\n"
        f"- **Phase 3 (Days {phase_days * 2 + 1}–{phase_days * 3})**: Real-world mini-project and debugging drills.\n"
        f"- **Phase 4 (Days {phase_days * 3 + 1}–{target_days})**: Mock interview review, optimization, and spaced repetition."
    )


async def create_learning_goal(
    db: AsyncSession,
    user_id: str,
    topic: str,
    target_days: int = 30,
) -> LearningGoal:
    roadmap = await _generate_roadmap_markdown(topic.strip(), target_days)
    goal = LearningGoal(
        user_id=user_id,
        topic=topic.strip(),
        target_days=target_days,
        roadmap_markdown=roadmap,
        progress_percent=0,
        status="active",
    )
    db.add(goal)
    await db.commit()
    return await get_learning_goal(db, user_id, goal.id)  # type: ignore[return-value]


async def get_learning_goal(db: AsyncSession, user_id: str, goal_id: str) -> LearningGoal | None:
    stmt = (
        select(LearningGoal)
        .where(LearningGoal.id == goal_id, LearningGoal.user_id == user_id)
        .options(selectinload(LearningGoal.progress_entries))
        .execution_options(populate_existing=True)
    )
    res = await db.execute(stmt)
    return res.scalar_one_or_none()


async def list_learning_goals(db: AsyncSession, user_id: str) -> list[LearningGoal]:
    stmt = (
        select(LearningGoal)
        .where(LearningGoal.user_id == user_id)
        .options(selectinload(LearningGoal.progress_entries))
        .order_by(LearningGoal.created_at.desc())
    )
    res = await db.execute(stmt)
    return list(res.scalars().all())


async def log_learning_progress(
    db: AsyncSession,
    user_id: str,
    goal_id: str,
    note: str,
    minutes_spent: int = 30,
    progress_delta: int = 10,
) -> LearningGoal | None:
    goal = await get_learning_goal(db, user_id, goal_id)
    if goal is None:
        return None
    entry = LearningProgress(
        goal_id=goal.id,
        note=note.strip(),
        minutes_spent=minutes_spent,
        progress_delta=progress_delta,
    )
    db.add(entry)
    goal.progress_percent = min(100, goal.progress_percent + max(0, progress_delta))
    if goal.progress_percent >= 100:
        goal.status = "completed"
    await db.commit()
    return await get_learning_goal(db, user_id, goal.id)
