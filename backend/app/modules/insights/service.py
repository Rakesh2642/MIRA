from google import genai
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.modules.activities.service import get_activity_summary
from app.modules.interviews.service import list_interviews
from app.modules.learning.service import list_learning_goals
from app.modules.projects.service import list_projects
from app.modules.reminders.service import list_reminders
from app.modules.tasks.service import list_tasks


async def generate_insights(db: AsyncSession, user_id: str) -> dict[str, object]:
    tasks = await list_tasks(db, user_id, limit=50)
    pending_tasks = [t for t in tasks if t.status == "pending"]
    completed_tasks = [t for t in tasks if t.status == "completed"]
    activity_summary = await get_activity_summary(db, user_id, days=7)
    learning_goals = await list_learning_goals(db, user_id)
    projects = await list_projects(db, user_id)
    interviews = await list_interviews(db, user_id, limit=10)
    reminders = await list_reminders(db, user_id)

    avg_learning = (
        round(sum(g.progress_percent for g in learning_goals) / len(learning_goals), 1)
        if learning_goals
        else 0.0
    )
    scored_interviews = [i.overall_score for i in interviews if i.overall_score is not None]
    avg_interview = (
        round(sum(scored_interviews) / len(scored_interviews), 1) if scored_interviews else None
    )
    upcoming_reminders = [r for r in reminders if r.status in {"scheduled", "triggered"}]

    recommendations: list[str] = []
    if pending_tasks:
        high_pri = [t.title for t in pending_tasks if t.priority == "high"]
        if high_pri:
            recommendations.append(f"Prioritize high-priority task: '{high_pri[0]}'.")
        else:
            recommendations.append(
                f"You have {len(pending_tasks)} pending task(s); focus on completing '{pending_tasks[0].title}'."
            )
    else:
        recommendations.append("All tasks are clear—great time to log a learning session or plan next milestones.")

    if learning_goals and avg_learning < 100:
        recommendations.append(
            f"Average learning goal progress is {avg_learning}%. Schedule 30 minutes today to advance '{learning_goals[0].topic}'."
        )
    if upcoming_reminders:
        recommendations.append(
            f"You have {len(upcoming_reminders)} active reminder(s), next up: '{upcoming_reminders[0].title}'."
        )

    settings = get_settings()
    ai_narrative = ""
    if settings.gemini_configured:
        try:
            client = genai.Client(api_key=settings.GEMINI_API_KEY)
            prompt = (
                "Write a 2-sentence encouraging, crisp personal productivity insight based on these metrics: "
                f"pending_tasks={len(pending_tasks)}, completed_tasks={len(completed_tasks)}, "
                f"weekly_minutes={activity_summary['total_minutes']}, "
                f"active_projects={len(projects)}, avg_learning_progress={avg_learning}%."
            )
            resp = await client.aio.models.generate_content(
                model=settings.GEMINI_TEXT_MODEL,
                contents=prompt,
            )
            ai_narrative = (resp.text or "").strip()
        except Exception:
            ai_narrative = ""

    if not ai_narrative:
        ai_narrative = (
            f"This week you logged {activity_summary['total_minutes']} minute(s) across "
            f"{activity_summary['total_activities']} activity session(s), completed {len(completed_tasks)} task(s), "
            f"and maintained {len(projects)} active project(s)."
        )

    return {
        "pending_tasks": len(pending_tasks),
        "completed_tasks": len(completed_tasks),
        "weekly_activity_minutes": activity_summary["total_minutes"],
        "weekly_activities_count": activity_summary["total_activities"],
        "activity_by_category": activity_summary["by_category"],
        "active_projects": len(projects),
        "learning_goals_count": len(learning_goals),
        "avg_learning_progress": avg_learning,
        "avg_interview_score": avg_interview,
        "upcoming_reminders": len(upcoming_reminders),
        "narrative": ai_narrative,
        "recommendations": recommendations,
    }
