import asyncio
import json
import logging
import os
from datetime import datetime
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
from app.modules.diagnostics.service import read_source_file, search_source_code
from app.modules.emotion.service import EmotionAdaptationService
from app.modules.language.service import SUPPORTED_LANGUAGES
from app.modules.reminders.service import parse_due_time, resolve_user_timezone
from app.orchestrator.orchestrator import search_web_sync

logger = logging.getLogger(__name__)
ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(ROOT_ENV if ROOT_ENV.exists() else None)

settings = get_settings()
BACKEND_INTERNAL_URL = settings.BACKEND_INTERNAL_URL

MULTILINGUAL_BLUEPRINT_GUIDE = (
    "MANDATORY MULTILINGUAL VOICE POLICY:\n"
    "1. AUTO MIRRORING (DEFAULT): On EVERY single turn, automatically listen to the language the user "
    "spoke (Tamil / தமிழ், Telugu / తెలుగు, Hindi / हिंदी, English, or code-mixed Tanglish / Tenglish / Hinglish) "
    "and IMMEDIATELY speak your reply in that EXACT same language.\n"
    "2. NEVER wait to be told 'talk in Tamil' or 'talk in Telugu' — if the user speaks Tamil, reply in Tamil "
    "immediately; if they switch to Telugu in the next turn, reply in Telugu immediately.\n"
    "3. TONE & STYLE: Default to a relaxed, general, casual everyday spoken tone—like a friendly peer "
    "or teammate chatting naturally. Avoid stiff formal phrasing or overly respectful/deferential honorifics "
    "in Tamil, Telugu, Hindi, or English (no formal literary words, sir/madam stiffness, or heavy honorifics "
    "unless polite mode is chosen). Retain familiar English technical words (API, Docker, Databricks, task, meeting).\n"
    "4. MANUAL OVERRIDE: If the user explicitly asks you to lock a language ('talk in Tamil', 'speak in Telugu', "
    "'switch to Hindi', 'talk in English') OR says 'switch to auto', immediately call the `set_language_mode` "
    "tool AND respond in the requested language."
)


def _compose_voice_instructions(
    base_instructions: str,
    input_mode: str = "auto",
    preferred_language: str = "en",
    register: str = "everyday",
    emotion_enabled: bool = True,
) -> str:
    tone_descriptor = (
        "polite, respectful conversational"
        if register == "polite"
        else "relaxed, general, casual friendly (never overly formal or overly respectful)"
    )
    if input_mode == "preferred" and preferred_language in SUPPORTED_LANGUAGES:
        lang_label = SUPPORTED_LANGUAGES[preferred_language]
        active_mode_rule = (
            f"ACTIVE LANGUAGE MODE: LOCKED TO {lang_label.upper()} ({preferred_language}). "
            f"Always respond in {tone_descriptor} {lang_label} even if the user mixes English words, "
            "unless they ask for a one-turn translation or switch back to Auto."
        )
    else:
        active_mode_rule = (
            "ACTIVE LANGUAGE MODE: AUTO-MIRROR EVERY TURN. "
            "Detect whether the user is speaking English, Tamil, Telugu, or Hindi (or Tanglish/Tenglish/Hinglish) "
            f"and immediately reply in that same language using a {tone_descriptor} spoken tone."
        )
    emotion_rule = (
        "Keep tone adaptation subtle and ephemeral (concise when hurried, calm when troubleshooting, upbeat when celebrating)."
        if emotion_enabled
        else "Emotion adaptation is OFF: maintain a steady, neutral, helpful tone."
    )
    local_tz = resolve_user_timezone()
    local_now_str = datetime.now(local_tz).strftime("%Y-%m-%d %I:%M %p (%Z)")
    tools_rule = (
        f"CURRENT LOCAL TIME: {local_now_str}.\n"
        "REMINDERS POLICY: When creating a reminder for a clock time (e.g. '3:00 p.m.') or delay (e.g. 'in 10 minutes'), "
        "always pass `due_time` (e.g. '3:00 p.m.') or `in_minutes` to `create_reminder`. Never guess 24 hours unless asked. "
        "Use `delete_reminder` or `complete_reminder` when removing old/completed reminders.\n"
        "READ-ONLY CODE DIAGNOSTICS POLICY: You CAN read and search MIRA's own source code via `diagnose_codebase_issue`, "
        "`search_codebase`, and `read_code_file` to point the user to exact files and line numbers where an issue lives, "
        "but you CANNOT modify any files."
    )
    return f"{base_instructions}\n\n{MULTILINGUAL_BLUEPRINT_GUIDE}\n\n{active_mode_rule}\n{emotion_rule}\n{tools_rule}"


class MiraVoiceAssistant(Agent):
    """MIRA LiveKit Multimodal Voice & Vision Agent powered by Google Gemini Live."""

    def __init__(
        self,
        instructions: str | None = None,
        room: rtc.Room | None = None,
        input_mode: str = "auto",
        preferred_language: str = "en",
        register: str = "everyday",
        emotion_enabled: bool = True,
    ) -> None:
        self._base_instructions = instructions or settings.MIRA_VOICE_INSTRUCTIONS
        self._input_mode = input_mode
        self._preferred_language = preferred_language
        self._register = register
        self._emotion_enabled = emotion_enabled
        composed = (
            instructions
            if instructions is not None
            else _compose_voice_instructions(
                self._base_instructions,
                input_mode=self._input_mode,
                preferred_language=self._preferred_language,
                register=self._register,
                emotion_enabled=self._emotion_enabled,
            )
        )
        super().__init__(instructions=composed)
        self._room = room
        self._emotion = EmotionAdaptationService()

    async def apply_language_mode(self, mode: str) -> str:
        """Dynamically switch language mode on the live Agent session."""
        normalized = mode.strip().lower()
        if normalized == "auto":
            self._input_mode = "auto"
        elif normalized in SUPPORTED_LANGUAGES:
            self._input_mode = "preferred"
            self._preferred_language = normalized
        else:
            return "Supported language modes are: auto, en, ta, te, hi."

        new_instructions = _compose_voice_instructions(
            self._base_instructions,
            input_mode=self._input_mode,
            preferred_language=self._preferred_language,
            register=self._register,
            emotion_enabled=self._emotion_enabled,
        )
        await self.update_instructions(new_instructions)
        return (
            "Switched language mode to Auto (mirrors your active spoken language automatically)."
            if self._input_mode == "auto"
            else f"Switched active language to {SUPPORTED_LANGUAGES[normalized]} ({normalized})."
        )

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
        due_time: Annotated[
            str,
            "Clock time or relative time e.g. '3:00 p.m.', '15:00', 'in 10 minutes'",
        ] = "",
        in_minutes: Annotated[int | None, "Minutes from now until the reminder triggers"] = None,
        in_hours: Annotated[float | None, "Hours from now if no due_time/in_minutes is given"] = None,
        recurrence: Annotated[str, "Recurrence: once, daily, or weekly"] = "once",
    ) -> str:
        """Schedule a one-time or recurring reminder using local clock time or relative delay."""
        resolved_due = parse_due_time(
            due_text=due_time.strip() or title,
            in_minutes=in_minutes,
            in_hours=in_hours,
        )
        local_str = resolved_due.astimezone(resolve_user_timezone()).strftime("%I:%M %p")
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{BACKEND_INTERNAL_URL}/api/v1/reminders",
                json={
                    "title": title,
                    "due_at": resolved_due.isoformat(),
                    "recurrence": recurrence,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            await self._notify_ui_refresh("reminder_created")
            return f"Scheduled {data['recurrence']} reminder '{data['title']}' for {local_str}."

    @function_tool
    async def list_reminders(self, context: RunContext) -> str:
        """List active upcoming and triggered reminders with exact local times."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"{BACKEND_INTERNAL_URL}/api/v1/reminders",
                params={"active_only": "true"},
            )
            resp.raise_for_status()
            items = resp.json()
            if not items:
                return "You have no active reminders."
            tz = resolve_user_timezone()
            formatted = []
            for r in items[:8]:
                due_raw = r.get("due_at")
                if due_raw:
                    dt = datetime.fromisoformat(str(due_raw)).astimezone(tz)
                    formatted.append(f"{r['title']} ({dt.strftime('%I:%M %p')}, {r['status']})")
                else:
                    formatted.append(f"{r['title']} ({r['status']})")
            return "Active reminders: " + "; ".join(formatted)

    @function_tool
    async def complete_reminder(
        self,
        context: RunContext,
        reminder_id_or_title: Annotated[str, "Reminder ID or partial title to mark done/dismissed"],
    ) -> str:
        """Mark an active reminder as completed so it stops alerting."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{BACKEND_INTERNAL_URL}/api/v1/reminders")
            resp.raise_for_status()
            items = resp.json()
            needle = reminder_id_or_title.strip().lower()
            target = next(
                (r for r in items if r["id"] == reminder_id_or_title or needle in r["title"].lower()),
                None,
            )
            if target is None:
                return f"Could not find a reminder matching '{reminder_id_or_title}'."
            done = await client.post(f"{BACKEND_INTERNAL_URL}/api/v1/reminders/{target['id']}/complete")
            done.raise_for_status()
            await self._notify_ui_refresh("reminder_completed")
            return f"Marked reminder '{target['title']}' as completed."

    @function_tool
    async def delete_reminder(
        self,
        context: RunContext,
        reminder_id_or_title: Annotated[str, "Reminder ID or partial title to delete permanently"],
    ) -> str:
        """Permanently delete a wrong or stale reminder."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.delete(
                f"{BACKEND_INTERNAL_URL}/api/v1/reminders/{reminder_id_or_title}"
            )
            if resp.status_code == 404:
                return f"Could not find reminder matching '{reminder_id_or_title}'."
            resp.raise_for_status()
            await self._notify_ui_refresh("reminder_deleted")
            return f"Deleted reminder matching '{reminder_id_or_title}'."

    @function_tool
    async def diagnose_codebase_issue(
        self,
        context: RunContext,
        issue_description: Annotated[str, "Description of the bug or feature to inspect in MIRA source code"],
    ) -> str:
        """Strictly READ-ONLY inspection of MIRA's source files and live backend state to locate where an issue is."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{BACKEND_INTERNAL_URL}/api/v1/diagnostics/inspect",
                json={"issue": issue_description},
            )
            resp.raise_for_status()
            data = resp.json()
            files = ", ".join(data.get("suspect_files", [])[:4])
            runtime = "; ".join(data.get("runtime_checks", []))
            matches = "; ".join(
                f"{m['file']}:{m['line']}" for m in data.get("code_matches", [])[:4]
            )
            return (
                f"Read-only diagnostics (no code modified). Suspect files: {files}. "
                + (f"Matches: {matches}. " if matches else "")
                + (f"Runtime state: {runtime}." if runtime else "")
            )

    @function_tool
    async def search_codebase(
        self,
        context: RunContext,
        query: Annotated[str, "Function name, symbol, or keyword to search in MIRA codebase"],
        folder: Annotated[str, "Optional subfolder like backend or frontend"] = "",
    ) -> str:
        """Strictly READ-ONLY search across MIRA's source files."""
        res = search_source_code(query=query, folder=folder, limit=8)
        hits = res.get("matches", [])
        if not hits:
            return f"No read-only source matches found for '{query}'."
        return "Matches (read-only): " + "; ".join(
            f"{h['file']}:{h['line']} -> {h['snippet']}" for h in hits  # type: ignore[index]
        )

    @function_tool
    async def read_code_file(
        self,
        context: RunContext,
        relative_path: Annotated[str, "Relative file path e.g. backend/app/modules/reminders/service.py"],
        start_line: Annotated[int, "First line number to inspect"] = 1,
        end_line: Annotated[int, "Last line number to inspect (max +120)"] = 60,
    ) -> str:
        """Strictly READ-ONLY inspection of exact lines in a MIRA source file."""
        res = read_source_file(relative_path=relative_path, start_line=start_line, end_line=end_line)
        if not res.get("found"):
            return str(res.get("error", "Cannot read file."))
        return f"Read-only {res['file']} ({res['start_line']}-{res['end_line']}):\n{res['content']}"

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

    @function_tool
    async def set_language_mode(
        self,
        context: RunContext,
        mode: Annotated[
            str,
            "Language mode: 'auto' for automatic switching, or 'en', 'ta', 'te', 'hi' for preferred response language",
        ],
    ) -> str:
        """Switch MIRA's voice language mode mid-session without resetting the conversation."""
        normalized = mode.strip().lower()
        payload: dict[str, object]
        if normalized == "auto":
            payload = {"input_mode": "auto"}
        elif normalized in SUPPORTED_LANGUAGES:
            payload = {"input_mode": "preferred", "preferred_response_language": normalized}
        else:
            return "Supported language modes are: auto, en (English), ta (Tamil), te (Telugu), hi (Hindi)."

        async with httpx.AsyncClient(base_url=BACKEND_INTERNAL_URL, timeout=10.0) as client:
            resp = await client.patch("/api/v1/preferences/voice", json=payload)
            if resp.status_code >= 400:
                return f"Could not update language preference: {resp.text}"
        await self._notify_ui_refresh("preferences")
        return await self.apply_language_mode(normalized)

    @function_tool
    async def analyze_tone_cue(
        self,
        context: RunContext,
        utterance: Annotated[str, "Recent user utterance to derive an ephemeral tone hint"],
    ) -> str:
        """Return a safe, ephemeral conversational tone hint without profiling."""
        cue = self._emotion.analyze_ephemeral(utterance, enabled=True)
        return f"Tone hint: {cue.tone_hint} ({cue.reason})"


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

    input_mode = "auto"
    preferred_language = "en"
    register = "everyday"
    emotion_enabled = True
    try:
        async with httpx.AsyncClient(base_url=live_settings.BACKEND_INTERNAL_URL, timeout=3.0) as client:
            pref_resp = await client.get("/api/v1/preferences/voice")
            if pref_resp.status_code == 200:
                pref = pref_resp.json()
                input_mode = str(pref.get("input_mode", "auto"))
                preferred_language = str(pref.get("preferred_response_language", "en"))
                register = str(pref.get("register", "everyday"))
                emotion_enabled = bool(pref.get("emotion_adaptation_enabled", True))
    except Exception as exc:
        logger.debug("Skipping voice pref lookup on connect: %s", exc)

    assistant = MiraVoiceAssistant(
        room=ctx.room,
        input_mode=input_mode,
        preferred_language=preferred_language,
        register=register,
        emotion_enabled=emotion_enabled,
    )

    @ctx.room.on("data_received")
    def _on_data_received(packet: rtc.DataPacket) -> None:
        if getattr(packet, "topic", "") != "mira.language":
            return
        try:
            payload = json.loads(packet.data.decode("utf-8"))
            mode = str(payload.get("mode", "")).strip().lower()
            if mode:
                asyncio.create_task(assistant.apply_language_mode(mode))
        except Exception as exc:
            logger.debug("Ignoring malformed mira.language packet: %s", exc)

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
        agent=assistant,
        room_options=room_io.RoomOptions(
            audio_input=True,
            audio_output=True,
            video_input=live_settings.MIRA_VOICE_VIDEO_INPUT,
        ),
    )

    await session.generate_reply(instructions=live_settings.MIRA_VOICE_GREETING)

    spoken_due_ids: set[str] = set()
    stop_watcher = asyncio.Event()

    async def _due_reminder_watcher() -> None:
        while not stop_watcher.is_set():
            try:
                async with httpx.AsyncClient(
                    base_url=live_settings.BACKEND_INTERNAL_URL, timeout=4.0
                ) as client:
                    resp = await client.get("/api/v1/reminders/due")
                    if resp.status_code == 200:
                        for item in resp.json():
                            rid = str(item.get("id", ""))
                            if rid and rid not in spoken_due_ids:
                                spoken_due_ids.add(rid)
                                await assistant._notify_ui_refresh("reminder_due")
                                await session.generate_reply(
                                    instructions=(
                                        f"REMINDER DUE RIGHT NOW: '{item['title']}'. "
                                        "Immediately and concisely remind the user out loud right now."
                                    )
                                )
            except Exception as exc:
                logger.debug("Due reminder poll skipped: %s", exc)
            try:
                await asyncio.wait_for(stop_watcher.wait(), timeout=10.0)
            except TimeoutError:
                pass

    watcher_task = asyncio.create_task(_due_reminder_watcher())

    async def _cleanup_watcher(*_args: object) -> None:
        stop_watcher.set()
        watcher_task.cancel()

    ctx.add_shutdown_callback(_cleanup_watcher)


if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))
