import logging
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated

import httpx
from dotenv import load_dotenv
from google.genai import types
from livekit import rtc
from livekit.agents import (
    Agent,
    AgentSession,
    JobContext,
    RunContext,
    WorkerOptions,
    cli,
    function_tool,
    room_io,
)
from livekit.plugins import google

from app.core.config import get_settings
from app.orchestrator.orchestrator import search_web_sync

logger = logging.getLogger(__name__)
ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(ROOT_ENV if ROOT_ENV.exists() else None)

settings = get_settings()
BACKEND_INTERNAL_URL = settings.BACKEND_INTERNAL_URL


class MiraVoiceAssistant(Agent):
    """MIRA LiveKit Multimodal Voice & Vision Agent powered by Google Gemini Live."""

    def __init__(
        self,
        instructions: str | None = None,
        room: rtc.Room | None = None,
    ) -> None:
        super().__init__(instructions=instructions or settings.MIRA_VOICE_INSTRUCTIONS)
        self._room = room

    async def _notify_ui_refresh(self, event_name: str) -> None:
        if self._room is None:
            return
        try:
            await self._room.local_participant.publish_data(
                event_name,
                reliable=True,
                topic="mira.refresh",
            )
        except Exception as exc:
            logger.debug("Skipping UI refresh data publish (%s): %s", event_name, exc)

    @function_tool
    async def create_task(
        self,
        context: RunContext,
        title: Annotated[str, "Short title of the task to create"],
        priority: Annotated[str, "Priority: low, medium, or high"] = "medium",
    ) -> str:
        """Create a new task in MIRA."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{BACKEND_INTERNAL_URL}/api/v1/tasks",
                json={"title": title, "priority": priority},
            )
            resp.raise_for_status()
            data = resp.json()
            await self._notify_ui_refresh("task_created")
            return f"Created task '{data['title']}' with {data['priority']} priority."

    @function_tool
    async def list_pending_tasks(self, context: RunContext) -> str:
        """List the user's pending tasks."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"{BACKEND_INTERNAL_URL}/api/v1/tasks",
                params={"status": "pending"},
            )
            resp.raise_for_status()
            tasks = resp.json()
            if not tasks:
                return "You have no pending tasks right now."
            titles = ", ".join(t["title"] for t in tasks[:5])
            return f"You have {len(tasks)} pending task(s): {titles}."

    @function_tool
    async def complete_task(
        self,
        context: RunContext,
        task_title_or_id: Annotated[str, "Exact task ID or partial title of the task to mark complete"],
    ) -> str:
        """Mark a pending task as completed by ID or matching title."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            tasks_resp = await client.get(
                f"{BACKEND_INTERNAL_URL}/api/v1/tasks",
                params={"status": "pending"},
            )
            tasks_resp.raise_for_status()
            tasks = tasks_resp.json()
            target = next(
                (
                    t
                    for t in tasks
                    if t["id"] == task_title_or_id
                    or task_title_or_id.lower() in t["title"].lower()
                ),
                None,
            )
            if target is None:
                return f"Could not find a pending task matching '{task_title_or_id}'."
            resp = await client.post(f"{BACKEND_INTERNAL_URL}/api/v1/tasks/{target['id']}/complete")
            resp.raise_for_status()
            await self._notify_ui_refresh("task_completed")
            return f"Marked task '{target['title']}' as completed."

    @function_tool
    async def log_activity(
        self,
        context: RunContext,
        title: Annotated[str, "Activity or study session description"],
        category: Annotated[str, "Category like coding, learning, meeting, general"] = "general",
        duration_minutes: Annotated[int, "Duration in minutes"] = 30,
    ) -> str:
        """Log a daily activity in MIRA."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{BACKEND_INTERNAL_URL}/api/v1/activities",
                json={
                    "title": title,
                    "category": category,
                    "duration_minutes": duration_minutes,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            await self._notify_ui_refresh("activity_logged")
            return f"Logged activity '{data['title']}' ({data['duration_minutes']} minutes)."

    @function_tool
    async def save_memory(
        self,
        context: RunContext,
        content: Annotated[str, "Important fact or preference to remember long-term"],
        category: Annotated[str, "Category: general, preference, project, learning"] = "general",
    ) -> str:
        """Save an important memory into MIRA."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{BACKEND_INTERNAL_URL}/api/v1/memories",
                json={"content": content, "category": category},
            )
            resp.raise_for_status()
            await self._notify_ui_refresh("memory_saved")
            return f"Saved to memory: {content}"

    @function_tool
    async def search_memory(
        self,
        context: RunContext,
        query: Annotated[str, "Topic or question to recall from memory"],
    ) -> str:
        """Search saved long-term memories in MIRA."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"{BACKEND_INTERNAL_URL}/api/v1/memories/search",
                params={"q": query},
            )
            resp.raise_for_status()
            hits = resp.json()
            if not hits:
                return "No matching memories found."
            return "; ".join(item["content"] for item in hits[:3])

    @function_tool
    async def search_web(
        self,
        context: RunContext,
        query: Annotated[str, "Web search query for up-to-date information"],
    ) -> str:
        """Search the live internet for current facts."""
        try:
            results = search_web_sync(query, max_results=3)
            if not results:
                return "No web results found."
            return " | ".join(f"{r['title']}: {r['body']}" for r in results)
        except Exception as exc:
            return f"Web search error: {exc}"

    @function_tool
    async def browser_control(
        self,
        context: RunContext,
        action: Annotated[
            str,
            "Action: navigate, extract_text, click, fill_form, submit_form, open_tab, list_tabs",
        ],
        target_url: Annotated[str | None, "Target URL if navigating or opening a tab"] = None,
        selector: Annotated[str | None, "Optional CSS selector for click or extract_text"] = None,
    ) -> str:
        """Trigger MIRA Playwright browser automation (sensitive actions wait for user confirmation)."""
        params = {"selector": selector} if selector else {}
        async with httpx.AsyncClient(timeout=25.0) as client:
            resp = await client.post(
                f"{BACKEND_INTERNAL_URL}/api/v1/automation/execute",
                json={"action": action, "target_url": target_url, "parameters": params},
            )
            resp.raise_for_status()
            data = resp.json()
            await self._notify_ui_refresh("automation_logged")
            return f"[{data['status']}] {data.get('result_summary') or action}"

    @function_tool
    async def get_daily_summary(self, context: RunContext) -> str:
        """Get MIRA's daily summary, pending tasks, weekly activity, and proactive recommendations."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{BACKEND_INTERNAL_URL}/api/v1/insights")
            resp.raise_for_status()
            data = resp.json()
            recs = "; ".join(data.get("recommendations", [])[:2])
            return (
                f"{data['narrative']} "
                f"Pending tasks: {data['pending_tasks']}. "
                f"Upcoming reminders: {data['upcoming_reminders']}. "
                f"Top recommendations: {recs}"
            )

    @function_tool
    async def create_learning_roadmap(
        self,
        context: RunContext,
        topic: Annotated[str, "Topic or skill for the learning roadmap"],
        target_days: Annotated[int, "Number of days for the roadmap"] = 30,
    ) -> str:
        """Create a structured learning goal and roadmap."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                f"{BACKEND_INTERNAL_URL}/api/v1/learning/goals",
                json={"topic": topic, "target_days": target_days},
            )
            resp.raise_for_status()
            data = resp.json()
            await self._notify_ui_refresh("learning_created")
            return f"Created a {data['target_days']}-day learning roadmap for '{data['topic']}'."

    @function_tool
    async def create_project(
        self,
        context: RunContext,
        name: Annotated[str, "Name of the project"],
        description: Annotated[str | None, "Optional project description"] = None,
    ) -> str:
        """Create a new project in MIRA."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{BACKEND_INTERNAL_URL}/api/v1/projects",
                json={"name": name, "description": description},
            )
            resp.raise_for_status()
            data = resp.json()
            await self._notify_ui_refresh("project_created")
            return f"Created project '{data['name']}'."

    @function_tool
    async def list_projects(self, context: RunContext) -> str:
        """List the user's active projects."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{BACKEND_INTERNAL_URL}/api/v1/projects")
            resp.raise_for_status()
            projects = resp.json()
            if not projects:
                return "You have no active projects yet."
            return "Projects: " + ", ".join(p["name"] for p in projects[:5])

    @function_tool
    async def create_reminder(
        self,
        context: RunContext,
        title: Annotated[str, "Reminder title"],
        in_hours: Annotated[int, "Hours from now until the reminder triggers"] = 24,
        recurrence: Annotated[str, "Recurrence: once, daily, or weekly"] = "once",
    ) -> str:
        """Schedule a one-time or recurring reminder."""
        due_at = (datetime.now(UTC) + timedelta(hours=in_hours)).isoformat()
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{BACKEND_INTERNAL_URL}/api/v1/reminders",
                json={"title": title, "due_at": due_at, "recurrence": recurrence},
            )
            resp.raise_for_status()
            data = resp.json()
            await self._notify_ui_refresh("reminder_created")
            return f"Scheduled {data['recurrence']} reminder '{data['title']}' in {in_hours} hour(s)."

    @function_tool
    async def list_reminders(self, context: RunContext) -> str:
        """List upcoming reminders."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{BACKEND_INTERNAL_URL}/api/v1/reminders")
            resp.raise_for_status()
            items = [r for r in resp.json() if r["status"] != "completed"]
            if not items:
                return "You have no upcoming reminders."
            return "Upcoming reminders: " + ", ".join(r["title"] for r in items[:5])

    @function_tool
    async def start_mock_interview(
        self,
        context: RunContext,
        topic: Annotated[str, "Interview topic e.g. Databricks, Python, System Design"],
        difficulty: Annotated[str, "Difficulty: beginner, intermediate, or advanced"] = "intermediate",
        num_questions: Annotated[int, "Number of questions (1-10)"] = 3,
    ) -> str:
        """Start a technical mock interview session and return the first question."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                f"{BACKEND_INTERNAL_URL}/api/v1/interviews",
                json={"topic": topic, "difficulty": difficulty, "num_questions": num_questions},
            )
            resp.raise_for_status()
            data = resp.json()
            first_q = data["questions"][0]["question_text"] if data.get("questions") else ""
            await self._notify_ui_refresh("interview_started")
            return (
                f"Started a {difficulty} mock interview on {topic} with {len(data['questions'])} questions. "
                f"Question 1: {first_q}"
            )

    @function_tool
    async def search_documents(
        self,
        context: RunContext,
        query: Annotated[str, "Search keywords to find inside uploaded PDF, Word, or text documents"],
    ) -> str:
        """Search uploaded documents in MIRA."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"{BACKEND_INTERNAL_URL}/api/v1/documents/search",
                params={"q": query},
            )
            resp.raise_for_status()
            docs = resp.json()
            if not docs:
                return f"No uploaded documents matched '{query}'."
            return " | ".join(f"{d['filename']}: {d.get('summary') or ''}" for d in docs[:3])


async def entrypoint(ctx: JobContext) -> None:
    await ctx.connect()
    get_settings.cache_clear()
    live_settings = get_settings()

    configured_model = live_settings.GEMINI_LIVE_MODEL.strip()
    if not configured_model or configured_model == "gemini-2.0-flash-live-001":
        model_name = "gemini-3.1-flash-live-preview"
    else:
        model_name = configured_model

    gemini_api_key = live_settings.GEMINI_API_KEY or os.getenv("GOOGLE_API_KEY") or ""
    voice_name = live_settings.MIRA_VOICE_NAME.strip() or "Leda"

    session = AgentSession(
        llm=google.realtime.RealtimeModel(
            model=model_name,
            api_key=gemini_api_key or None,
            voice=voice_name,
            temperature=live_settings.MIRA_VOICE_TEMPERATURE,
            input_audio_transcription=types.AudioTranscriptionConfig(),
            output_audio_transcription=types.AudioTranscriptionConfig(),
        )
    )

    await session.start(
        room=ctx.room,
        agent=MiraVoiceAssistant(
            instructions=live_settings.MIRA_VOICE_INSTRUCTIONS,
            room=ctx.room,
        ),
        room_options=room_io.RoomOptions(
            audio_input=True,
            audio_output=True,
            video_input=live_settings.MIRA_VOICE_VIDEO_INPUT,
        ),
    )

    await session.generate_reply(instructions=live_settings.MIRA_VOICE_GREETING)


if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))
