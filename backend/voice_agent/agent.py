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
            "Action: browse_and_fetch, navigate, extract_text, click, fill_form, submit_form, open_tab, list_tabs",
        ] = "browse_and_fetch",
        target_url: Annotated[str | None, "Target URL if navigating or opening a tab"] = None,
        site: Annotated[str | None, "Site name like youtube, google, github, amazon, wikipedia"] = None,
        query: Annotated[str | None, "Search query on the target site (e.g. 'ansh lamba')"] = None,
        new_tab: Annotated[bool, "Open in a fresh ego lite tab"] = True,
        sort_latest: Annotated[bool, "Prefer newest/latest items when searching YouTube"] = False,
        click_first: Annotated[bool, "Open/click the top search result on the page"] = False,
        selector: Annotated[str | None, "Optional CSS selector for click or extract_text"] = None,
    ) -> str:
        """Open ego lite browser in a new tab, search ANY website/YouTube, and fetch live info (sensitive submits wait for approval)."""
        params: dict[str, object] = {
            "new_tab": new_tab,
            "sort_latest": sort_latest,
            "click_first": click_first,
        }
        if selector:
            params["selector"] = selector
        if site:
            params["site"] = site
        if query:
            params["query"] = query
        try:
            async with httpx.AsyncClient(timeout=45.0) as client:
                resp = await client.post(
                    f"{BACKEND_INTERNAL_URL}/api/v1/automation/execute",
                    json={"action": action, "target_url": target_url, "parameters": params},
                )
                resp.raise_for_status()
                data = resp.json()
                await self._notify_ui_refresh("automation_logged")
                return f"[{data['status']}] {data.get('result_summary') or action}"
        except Exception as exc:
            err = str(exc).strip() or repr(exc)
            return f"[failed] Browser automation error ({type(exc).__name__}): {err}"

    @function_tool
    async def run_supervised_browser_workflow(
        self,
        context: RunContext,
        title: Annotated[str, "Short goal title, e.g. Collect supplier quotes"],
        instruction: Annotated[str, "What to extract/fill safely within allowlisted domains"],
        domains: Annotated[list[str] | None, "Approved hostnames like supplier-a.example"] = None,
        mode: Annotated[str, "read_only, prepare_only, or supervised"] = "prepare_only",
    ) -> str:
        """Create a policy-checked supervised browser plan and pause at sensitive approval boundaries."""
        async with httpx.AsyncClient(timeout=20.0) as client:
            t_resp = await client.post(
                f"{BACKEND_INTERNAL_URL}/api/v1/automation/tasks",
                json={
                    "title": title,
                    "instruction": instruction,
                    "mode": mode,
                    "domains": domains or [],
                },
            )
            t_resp.raise_for_status()
            tid = t_resp.json()["id"]
            p_resp = await client.post(f"{BACKEND_INTERNAL_URL}/api/v1/automation/tasks/{tid}/plan")
            p_resp.raise_for_status()
            plan = p_resp.json()
            if plan.get("policy_result") == "deny":
                violations = (plan.get("plan") or {}).get("policy_violations") or ["Blocked by policy"]
                return f"Blocked by browser security policy: {'; '.join(violations)}"
            r_resp = await client.post(
                f"{BACKEND_INTERNAL_URL}/api/v1/automation/tasks/{tid}/runs",
                json={},
            )
            r_resp.raise_for_status()
            run_data = r_resp.json()
            await self._notify_ui_refresh("automation_logged")
            return f"Run status: {run_data['status']}. {run_data.get('report_summary', '')}"

    @function_tool
    async def desktop_get_active_window(self, context: RunContext) -> str:
        """Read-only: inspect the active desktop application window title, process, and bounds."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{BACKEND_INTERNAL_URL}/api/v1/desktop/active-window")
            resp.raise_for_status()
            data = resp.json()
            if not data.get("ok"):
                return f"Active window check: {data.get('message', 'unavailable')}"
            w = data.get("window") or {}
            return f"Active window: {w.get('title')} ({w.get('process_name')})"

    @function_tool
    async def desktop_list_windows(self, context: RunContext) -> str:
        """Read-only: list visible open windows on the user's desktop."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{BACKEND_INTERNAL_URL}/api/v1/desktop/windows")
            resp.raise_for_status()
            rows = resp.json()
            if not rows:
                return "No visible desktop windows found."
            return "Open windows: " + ", ".join(f"{r['process_name']}: {r['title']}" for r in rows[:6])

    @function_tool
    async def desktop_find_control(
        self,
        context: RunContext,
        name: Annotated[str, "Visible label or accessible name of button/field, e.g. Save"],
        role: Annotated[str | None, "Optional role like button, edit, menuitem"] = None,
    ) -> str:
        """Read-only: find a named UI control in the active window without clicking it."""
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.post(
                f"{BACKEND_INTERNAL_URL}/api/v1/desktop/find-control",
                json={"name": name, "role": role},
            )
            resp.raise_for_status()
            data = resp.json()
            if not data.get("ok"):
                return f"Control lookup: {data.get('message', 'not found')}"
            t = data.get("target") or {}
            return f"Found {t.get('role')} '{t.get('name')}' via {t.get('source')} at {t.get('bounds')}."

    @function_tool
    async def desktop_emergency_stop(
        self,
        context: RunContext,
        reason: Annotated[str, "Reason for stopping all pending desktop/browser automations"] = "Voice emergency stop",
    ) -> str:
        """Immediately halt all pending desktop actions and browser runs."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{BACKEND_INTERNAL_URL}/api/v1/desktop/emergency-stop",
                params={"reason": reason},
            )
            resp.raise_for_status()
            await self._notify_ui_refresh("automation_logged")
            return f"Emergency stop activated: {reason}"

    @function_tool
    async def browser_get_active_tab(self, context: RunContext) -> str:
        """Read the latest active browser tab reported by the ego lite companion extension."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{BACKEND_INTERNAL_URL}/api/v1/automation/extension/active-tab")
            resp.raise_for_status()
            data = resp.json()
            if not data:
                return "No active tab reported by the ego lite extension yet."
            return f"Active {data['browser_name']} tab: {data['title']} ({data['tab_url']})"

    @function_tool
    async def browser_list_tabs(self, context: RunContext) -> str:
        """Read all non-incognito browser tabs automatically synced by the ego lite extension."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{BACKEND_INTERNAL_URL}/api/v1/automation/extension/tabs")
            resp.raise_for_status()
            tabs = (resp.json() or {}).get("tabs") or []
            if not tabs:
                return "No synced browser tabs available yet."
            return "Synced tabs: " + ", ".join(f"{t.get('title') or t.get('domain')}" for t in tabs[:10])

    @function_tool
    async def browser_switch_tab(
        self,
        context: RunContext,
        query: Annotated[str, "Partial title or URL of the browser tab to activate inside ego lite"],
    ) -> str:
        """Switch to an open browser tab inside ego lite via extension command queue."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{BACKEND_INTERNAL_URL}/api/v1/automation/extension/commands",
                json={"command_type": "switch_tab", "payload": {"query": query}},
            )
            resp.raise_for_status()
            return f"Queued switch to browser tab matching '{query}' inside ego lite."

    @function_tool
    async def desktop_ocr_screen(self, context: RunContext) -> str:
        """Read visible text on the user's active screen using local Windows OCR."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(f"{BACKEND_INTERNAL_URL}/api/v1/desktop/ocr", json={})
            resp.raise_for_status()
            data = resp.json()
            if not data.get("ok"):
                return f"Screen OCR unavailable: {data.get('message')}"
            text = (data.get("text") or "").strip()[:600]
            return f"Screen OCR text: {text or '(no readable text found)'}"

    @function_tool
    async def desktop_switch_window(
        self,
        context: RunContext,
        window_title: Annotated[str, "Title or app name of the open desktop window to focus"],
    ) -> str:
        """Switch foreground focus to another open desktop application window."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{BACKEND_INTERNAL_URL}/api/v1/desktop/switch-window",
                json={"window_title": window_title},
            )
            resp.raise_for_status()
            return str(resp.json().get("message", "Window switch attempted."))

    @function_tool
    async def desktop_open_app(
        self,
        context: RunContext,
        app_name: Annotated[str, "Desktop app name to open, e.g. notepad, calc, explorer, code, ego_lite"],
    ) -> str:
        """Open a desktop productivity application safely."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{BACKEND_INTERNAL_URL}/api/v1/desktop/open-app",
                json={"app_name": app_name},
            )
            resp.raise_for_status()
            return str(resp.json().get("message", "App launch handled."))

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
        topic: Annotated[str, "Topic or skill for the learning roadmap (e.g., Amazon Cloud)"],
        target_days: Annotated[int, "Number of days for the roadmap"] = 30,
        target_outcome: Annotated[str, "Target outcome like practical_skill, job_readiness, certification"] = "practical_skill",
        current_level: Annotated[str, "Current level: beginner, intermediate, advanced"] = "beginner",
    ) -> str:
        """Create a personalized learning roadmap with starting steps, labs, certifications, and workshops."""
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                f"{BACKEND_INTERNAL_URL}/api/v1/learning/goals",
                json={
                    "topic": topic,
                    "target_days": target_days,
                    "target_outcome": target_outcome,
                    "current_level": current_level,
                    "include_live_search": True,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            await self._notify_ui_refresh("learning_created")
            next_step = data.get("next_step") or "Phase 1 foundations"
            resources_count = len(data.get("resources") or [])
            return (
                f"I created your {data['target_days']}-day roadmap for {data['topic']} "
                f"with {resources_count} docs, labs, certifications, and workshops. "
                f"A great starting point today is: {next_step}."
            )

    @function_tool
    async def explain_learning_concept(
        self,
        context: RunContext,
        concept: Annotated[str, "Technical concept to explain for the user's daily work or use case"],
        depth: Annotated[str, "Depth level: beginner, intermediate, deep_dive"] = "intermediate",
    ) -> str:
        """Explain a technical concept tailored to the user's real daily workflow and stack."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            goals_resp = await client.get(f"{BACKEND_INTERNAL_URL}/api/v1/learning/goals")
            goals_resp.raise_for_status()
            goals = goals_resp.json()
            if not goals:
                create_resp = await client.post(
                    f"{BACKEND_INTERNAL_URL}/api/v1/learning/goals",
                    json={"topic": concept, "target_days": 30},
                )
                create_resp.raise_for_status()
                goal_id = create_resp.json()["id"]
            else:
                goal_id = goals[0]["id"]
            resp = await client.post(
                f"{BACKEND_INTERNAL_URL}/api/v1/learning/goals/{goal_id}/explain",
                json={"concept": concept, "depth": depth},
            )
            resp.raise_for_status()
            data = resp.json()
            return (
                f"{data['concept']} in your workflow: {data['why_it_matters_in_your_work']} "
                f"Daily use case: {data['daily_use_case_example']} "
                f"Check question: {data['check_question']}"
            )

    @function_tool
    async def log_learning_checkpoint(
        self,
        context: RunContext,
        note: Annotated[str, "What the user finished or stopped at while learning"],
        next_step: Annotated[str, "Optional next topic or lab to continue next time"] = "",
        minutes_spent: Annotated[int, "Minutes spent studying"] = 30,
    ) -> str:
        """Save learning progress in memory and schedule a friendly continuation reminder."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            goals_resp = await client.get(f"{BACKEND_INTERNAL_URL}/api/v1/learning/goals")
            goals_resp.raise_for_status()
            goals = goals_resp.json()
            if not goals:
                return "You do not have an active learning goal yet. Say 'I want to learn' followed by a topic to start."
            goal_id = goals[0]["id"]
            resp = await client.post(
                f"{BACKEND_INTERNAL_URL}/api/v1/learning/goals/{goal_id}/checkpoint",
                json={
                    "note": note,
                    "milestone_step": note,
                    "next_step": next_step,
                    "minutes_spent": minutes_spent,
                    "progress_delta": 15,
                    "schedule_friendly_reminder": True,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            await self._notify_ui_refresh("learning_checkpoint")
            return (
                f"Awesome, saved your progress on {data['topic']} at {data['progress_percent']} percent. "
                f"Whenever you want to continue, we will pick up from {data.get('next_step') or 'your next step'}."
            )

    @function_tool
    async def get_learning_companion_update(self, context: RunContext) -> str:
        """Check upcoming calls, free time windows, where the user stopped learning, and daily recommendations."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(f"{BACKEND_INTERNAL_URL}/api/v1/learning/companion")
            resp.raise_for_status()
            data = resp.json()
            recs = " ".join(
                f"{r.get('title', '')} ({r.get('reason', '')})"
                for r in (data.get("daily_recommendations") or [])[:2]
            )
            return f"{data.get('friendly_greeting', '')} {recs}".strip()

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
    async def get_project_delivery_update(
        self,
        context: RunContext,
        audience: Annotated[str, "developer, team_lead, product_manager, executive, or client"] = "team_lead",
    ) -> str:
        """Generate an audience-aware delivery status brief from live tasks and GitHub activity."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            projs_resp = await client.get(f"{BACKEND_INTERNAL_URL}/api/v1/projects")
            projs_resp.raise_for_status()
            projs = projs_resp.json()
            if not projs:
                return "You do not have an active project yet."
            pid = projs[0]["id"]
            resp = await client.post(
                f"{BACKEND_INTERNAL_URL}/api/v1/projects/{pid}/status-update",
                json={"audience": audience},
            )
            resp.raise_for_status()
            data = resp.json()
            return f"{data['summary']} Facts: {' '.join(data.get('verified_facts', [])[:2])}"

    @function_tool
    async def ask_delivery_copilot(
        self,
        context: RunContext,
        question: Annotated[str, "Engineering delivery question (e.g. blockers, capacity, release readiness)"],
    ) -> str:
        """Answer delivery copilot questions grounded in tasks, GitHub events, and team capacity."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            projs_resp = await client.get(f"{BACKEND_INTERNAL_URL}/api/v1/projects")
            projs_resp.raise_for_status()
            projs = projs_resp.json()
            if not projs:
                return "No active projects found."
            pid = projs[0]["id"]
            resp = await client.post(
                f"{BACKEND_INTERNAL_URL}/api/v1/projects/{pid}/ask",
                json={"question": question},
            )
            resp.raise_for_status()
            return str(resp.json().get("answer", ""))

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
    async def snooze_reminder_tool(
        self,
        context: RunContext,
        reminder_id_or_title: Annotated[str, "Reminder ID or partial title to snooze"],
        snooze_minutes: Annotated[int, "Minutes to snooze"] = 15,
    ) -> str:
        """Snooze an active reminder by N minutes."""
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
                return f"Could not find reminder '{reminder_id_or_title}'."
            sn = await client.post(
                f"{BACKEND_INTERNAL_URL}/api/v1/reminders/{target['id']}/snooze",
                json={"snooze_minutes": snooze_minutes},
            )
            sn.raise_for_status()
            await self._notify_ui_refresh("reminder_snoozed")
            return f"Snoozed '{target['title']}' for {snooze_minutes} minutes."

    @function_tool
    async def check_calendar_availability(
        self,
        context: RunContext,
        duration_minutes: Annotated[int, "Desired meeting/focus duration in minutes"] = 30,
    ) -> str:
        """Find conflict-free calendar slots respecting working hours, focus windows, lunch, and buffers."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{BACKEND_INTERNAL_URL}/api/v1/calendar/availability",
                json={"duration_minutes": duration_minutes},
            )
            resp.raise_for_status()
            data = resp.json()
            slots = data.get("slots") or []
            if not slots:
                return "No conflict-free slots found for today within your working hours."
            summary = ", ".join(s["start_local"] for s in slots[:3])
            return f"Available {duration_minutes}-minute slots ({data['timezone']}): {summary}."

    @function_tool
    async def capture_work_update(
        self,
        context: RunContext,
        summary: Annotated[str, "What you completed, worked on, or what is blocking you"],
        project_ref: Annotated[str, "Optional project name or code like MIQ or MIRA"] = "",
        outcome: Annotated[str, "Measured result or deliverable outcome if known"] = "",
    ) -> str:
        """Record a structured work activity with evidence provenance for weekly and appraisal reports."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                f"{BACKEND_INTERNAL_URL}/api/v1/work-activities",
                json={
                    "summary": summary,
                    "project_ref": project_ref,
                    "outcome": outcome,
                    "capture_method": "voice",
                },
            )
            resp.raise_for_status()
            data = resp.json()
            await self._notify_ui_refresh("work_captured")
            blocker_note = " Also logged a blocker candidate." if data.get("blocker_created_id") else ""
            return f"Captured work activity (unconfirmed draft ready for review).{blocker_note}"

    @function_tool
    async def generate_weekly_summary_report(
        self,
        context: RunContext,
        report_type: Annotated[str, "weekly, quarterly, or annual"] = "weekly",
    ) -> str:
        """Draft an evidence-grounded weekly summary or quarterly/annual appraisal report."""
        endpoint = (
            "/api/v1/reports/weekly/generate"
            if report_type == "weekly"
            else "/api/v1/reports/appraisal/generate"
        )
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                f"{BACKEND_INTERNAL_URL}{endpoint}",
                json={"report_type": report_type, "timezone": "Asia/Kolkata"},
            )
            resp.raise_for_status()
            rep = resp.json()
            await self._notify_ui_refresh("report_generated")
            return f"Drafted {rep['report_type']} report v{rep['version']} covering {rep['period_start']} to {rep['period_end']}."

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
