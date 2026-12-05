import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from ddgs import DDGS
from google import genai
from google.genai import types
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.core import Conversation, Message
from app.modules.activities.service import list_activities, log_activity
from app.modules.auth.service import get_or_create_local_user
from app.modules.automation.service import run_or_queue_automation
from app.modules.documents.service import search_documents
from app.modules.insights.service import generate_insights
from app.modules.interviews.service import start_interview
from app.modules.learning.service import create_learning_goal
from app.modules.memory.service import MemoryService
from app.modules.projects.service import create_project, list_projects
from app.modules.reminders.service import create_reminder, list_reminders
from app.modules.tasks.service import complete_task, create_task, list_tasks
from app.schemas.api import ChatResponse, ToolCallRecord

logger = logging.getLogger(__name__)

MIRA_SYSTEM_PROMPT = """You are MIRA (Memory Intelligence & Response Assistant), a calm, intelligent, and proactive personal AI assistant.
Your capabilities cover all 10 MIRA modules:
1. Natural voice & text conversation
2. Long-term memory recall and selective saving
3. Daily activity & productivity tracking
4. AI mock interviews
5. Personalized learning roadmaps
6. Project & task management
7. Meeting & document intelligence
8. Playwright browser automation (always requiring confirmation for sensitive actions)
9. Personal reminders & scheduling
10. Proactive productivity insights

Keep responses clear, structured, concise, and actionable.
Use your declared tools whenever the user asks to create/list/complete tasks, log activities, remember/recall facts, search the web, create learning roadmaps, create projects, schedule reminders, run browser actions, or view daily summaries/insights."""


def search_web_sync(query: str, max_results: int = 4) -> list[dict[str, str]]:
    """Run a free DuckDuckGo web search and return concise snippets."""
    results: list[dict[str, str]] = []
    with DDGS() as ddgs:
        for item in ddgs.text(query, max_results=max_results):
            results.append(
                {
                    "title": str(item.get("title", "")),
                    "href": str(item.get("href", "")),
                    "body": str(item.get("body", "")),
                }
            )
    return results


class MiraOrchestrator:
    """Central MIRA AI Orchestrator coordinating all 10 PRD modules."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.memory = MemoryService(enabled=True)

    async def _ensure_conversation(
        self,
        db: AsyncSession,
        user_id: str,
        conversation_id: str | None,
        channel: str,
        first_message: str,
    ) -> Conversation:
        if conversation_id:
            stmt = select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
            )
            res = await db.execute(stmt)
            existing = res.scalar_one_or_none()
            if existing is not None:
                return existing

        conv = Conversation(
            user_id=user_id,
            title=first_message[:60].strip() or "MIRA Session",
            channel=channel,
        )
        db.add(conv)
        await db.commit()
        await db.refresh(conv)
        return conv

    async def _get_recent_history(
        self, db: AsyncSession, conversation_id: str, limit: int = 12
    ) -> list[Message]:
        stmt = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc())
            .limit(limit)
        )
        res = await db.execute(stmt)
        return list(reversed(list(res.scalars().all())))

    @staticmethod
    def _classify_intent(text: str) -> tuple[str, str]:
        lowered = text.lower()
        if any(k in lowered for k in ("task", "todo", "to-do", "complete task")):
            return ("task_management", "project_management")
        if any(k in lowered for k in ("project", "milestone")):
            return ("project_management", "project_management")
        if any(k in lowered for k in ("activity", "tracking", "logged", "worked on", "studied")):
            return ("activity_tracking", "daily_activity")
        if any(k in lowered for k in ("insight", "productivity", "focus today", "summary", "plan for today")):
            return ("daily_summary", "ai_insights")
        if any(k in lowered for k in ("interview", "mock")):
            return ("mock_interview", "mock_interview")
        if any(k in lowered for k in ("learn", "roadmap", "study", "teach")):
            return ("learning", "learning_skills")
        if any(k in lowered for k in ("remember", "memory", "recall", "what did i")):
            return ("memory", "memory_knowledge")
        if any(k in lowered for k in ("remind", "reminder", "schedule")):
            return ("reminders", "scheduling_reminders")
        if any(k in lowered for k in ("open url", "browser", "navigate", "website", "fill form")):
            return ("automation", "smart_automation")
        if any(k in lowered for k in ("search web", "google", "look up", "latest news")):
            return ("web_search", "voice_conversation")
        return ("general_conversation", "voice_conversation")

    async def _execute_tool(
        self,
        db: AsyncSession,
        user_id: str,
        name: str,
        args: dict[str, Any],
    ) -> dict[str, Any]:
        if name == "create_task":
            task = await create_task(
                db=db,
                user_id=user_id,
                title=str(args.get("title", "Untitled Task")),
                description=args.get("description"),
                priority=str(args.get("priority", "medium")),
            )
            return {"id": task.id, "title": task.title, "status": task.status, "priority": task.priority}

        if name == "list_pending_tasks":
            tasks = await list_tasks(db=db, user_id=user_id, status="pending", limit=15)
            return {
                "count": len(tasks),
                "tasks": [{"id": t.id, "title": t.title, "priority": t.priority} for t in tasks],
            }

        if name == "complete_task":
            task = await complete_task(db=db, user_id=user_id, task_id=str(args.get("task_id", "")))
            if task is None:
                return {"updated": False, "error": "Task not found"}
            return {"updated": True, "id": task.id, "title": task.title, "status": task.status}

        if name == "log_activity":
            activity = await log_activity(
                db=db,
                user_id=user_id,
                title=str(args.get("title", "Work Session")),
                category=str(args.get("category", "general")),
                duration_minutes=int(args.get("duration_minutes", 0) or 0),
                notes=args.get("notes"),
            )
            return {
                "id": activity.id,
                "title": activity.title,
                "category": activity.category,
                "duration_minutes": activity.duration_minutes,
            }

        if name == "save_memory":
            rec = await self.memory.save_memory(
                db=db,
                user_id=user_id,
                content=str(args.get("content", "")),
                category=str(args.get("category", "general")),
                source="assistant",
            )
            return {"id": rec.id, "content": rec.content, "category": rec.category}

        if name == "search_memory":
            hits = await self.memory.retrieve_relevant(
                db=db,
                user_id=user_id,
                query=str(args.get("query", "")),
                limit=5,
            )
            return {
                "count": len(hits),
                "memories": [{"id": h.id, "content": h.content, "category": h.category} for h in hits],
            }

        if name == "create_learning_roadmap":
            goal = await create_learning_goal(
                db=db,
                user_id=user_id,
                topic=str(args.get("topic", "Python")),
                target_days=int(args.get("target_days", 30) or 30),
            )
            return {"id": goal.id, "topic": goal.topic, "target_days": goal.target_days}

        if name == "create_project":
            proj = await create_project(
                db=db,
                user_id=user_id,
                name=str(args.get("name", "New Project")),
                description=args.get("description"),
            )
            return {"id": proj.id, "name": proj.name, "status": proj.status}

        if name == "list_projects":
            projs = await list_projects(db=db, user_id=user_id)
            return {
                "count": len(projs),
                "projects": [
                    {"id": p.id, "name": p.name, "status": p.status, "milestones": len(p.milestones)}
                    for p in projs[:10]
                ],
            }

        if name == "create_reminder":
            hours = int(args.get("in_hours", 24) or 24)
            due_at = datetime.now(UTC) + timedelta(hours=hours)
            rem = await create_reminder(
                db=db,
                user_id=user_id,
                title=str(args.get("title", "Reminder")),
                due_at=due_at,
                recurrence=str(args.get("recurrence", "once")),
            )
            return {"id": rem.id, "title": rem.title, "due_at": rem.due_at.isoformat(), "status": rem.status}

        if name == "list_reminders":
            rems = await list_reminders(db=db, user_id=user_id)
            active = [r for r in rems if r.status != "completed"]
            return {
                "count": len(active),
                "reminders": [
                    {"id": r.id, "title": r.title, "due_at": r.due_at.isoformat(), "recurrence": r.recurrence}
                    for r in active[:10]
                ],
            }

        if name == "start_mock_interview":
            interview = await start_interview(
                db=db,
                user_id=user_id,
                topic=str(args.get("topic", "Python")),
                difficulty=str(args.get("difficulty", "intermediate")),
                num_questions=int(args.get("num_questions", 3) or 3),
            )
            return {
                "id": interview.id,
                "topic": interview.topic,
                "difficulty": interview.difficulty,
                "questions": [
                    {"order": q.order_index, "question": q.question_text}
                    for q in interview.questions
                ],
            }

        if name == "search_documents":
            docs = await search_documents(
                db=db,
                user_id=user_id,
                query=str(args.get("query", "")),
            )
            return {
                "count": len(docs),
                "documents": [
                    {"id": d.id, "filename": d.filename, "summary": d.summary}
                    for d in docs[:5]
                ],
            }

        if name == "search_web":
            try:
                results = search_web_sync(str(args.get("query", "")), max_results=4)
                return {"results": results}
            except Exception as exc:
                return {"error": f"Web search unavailable: {exc}"}

        if name == "browser_control":
            params = dict(args.get("parameters") or {}) if isinstance(args.get("parameters"), dict) else {}
            if args.get("selector"):
                params["selector"] = str(args["selector"])
            log = await run_or_queue_automation(
                db=db,
                user_id=user_id,
                action=str(args.get("action", "navigate")),
                target_url=args.get("target_url"),
                parameters=params,
            )
            return {
                "id": log.id,
                "action": log.action,
                "status": log.status,
                "requires_confirmation": log.requires_confirmation,
                "result_summary": log.result_summary,
            }

        if name == "get_daily_summary":
            pending_tasks = await list_tasks(db=db, user_id=user_id, status="pending", limit=20)
            today_activities = await list_activities(db=db, user_id=user_id, today_only=True, limit=20)
            insights = await generate_insights(db=db, user_id=user_id)
            total_minutes = sum(a.duration_minutes for a in today_activities)
            return {
                "pending_tasks_count": len(pending_tasks),
                "pending_tasks": [t.title for t in pending_tasks[:5]],
                "today_activities_count": len(today_activities),
                "total_minutes_logged_today": total_minutes,
                "recommendations": insights["recommendations"],
            }

        return {"error": f"Unknown tool: {name}"}

    def _gemini_tool_declarations(self) -> list[types.Tool]:
        return [
            types.Tool(
                function_declarations=[
                    types.FunctionDeclaration(
                        name="create_task",
                        description="Create a new pending task for the user.",
                        parameters=types.Schema(
                            type=types.Type.OBJECT,
                            properties={
                                "title": types.Schema(type=types.Type.STRING),
                                "description": types.Schema(type=types.Type.STRING),
                                "priority": types.Schema(type=types.Type.STRING),
                            },
                            required=["title"],
                        ),
                    ),
                    types.FunctionDeclaration(
                        name="list_pending_tasks",
                        description="List the user's current pending tasks.",
                        parameters=types.Schema(type=types.Type.OBJECT, properties={}),
                    ),
                    types.FunctionDeclaration(
                        name="complete_task",
                        description="Mark a task completed by task_id.",
                        parameters=types.Schema(
                            type=types.Type.OBJECT,
                            properties={"task_id": types.Schema(type=types.Type.STRING)},
                            required=["task_id"],
                        ),
                    ),
                    types.FunctionDeclaration(
                        name="log_activity",
                        description="Log a daily activity or learning/work session.",
                        parameters=types.Schema(
                            type=types.Type.OBJECT,
                            properties={
                                "title": types.Schema(type=types.Type.STRING),
                                "category": types.Schema(type=types.Type.STRING),
                                "duration_minutes": types.Schema(type=types.Type.INTEGER),
                                "notes": types.Schema(type=types.Type.STRING),
                            },
                            required=["title"],
                        ),
                    ),
                    types.FunctionDeclaration(
                        name="save_memory",
                        description="Save an important long-term memory for the user.",
                        parameters=types.Schema(
                            type=types.Type.OBJECT,
                            properties={
                                "content": types.Schema(type=types.Type.STRING),
                                "category": types.Schema(type=types.Type.STRING),
                            },
                            required=["content"],
                        ),
                    ),
                    types.FunctionDeclaration(
                        name="search_memory",
                        description="Search long-term stored memories semantically.",
                        parameters=types.Schema(
                            type=types.Type.OBJECT,
                            properties={"query": types.Schema(type=types.Type.STRING)},
                            required=["query"],
                        ),
                    ),
                    types.FunctionDeclaration(
                        name="create_learning_roadmap",
                        description="Create a structured learning goal and roadmap.",
                        parameters=types.Schema(
                            type=types.Type.OBJECT,
                            properties={
                                "topic": types.Schema(type=types.Type.STRING),
                                "target_days": types.Schema(type=types.Type.INTEGER),
                            },
                            required=["topic"],
                        ),
                    ),
                    types.FunctionDeclaration(
                        name="create_project",
                        description="Create a new project.",
                        parameters=types.Schema(
                            type=types.Type.OBJECT,
                            properties={
                                "name": types.Schema(type=types.Type.STRING),
                                "description": types.Schema(type=types.Type.STRING),
                            },
                            required=["name"],
                        ),
                    ),
                    types.FunctionDeclaration(
                        name="list_projects",
                        description="List the user's active projects.",
                        parameters=types.Schema(type=types.Type.OBJECT, properties={}),
                    ),
                    types.FunctionDeclaration(
                        name="create_reminder",
                        description="Schedule a reminder.",
                        parameters=types.Schema(
                            type=types.Type.OBJECT,
                            properties={
                                "title": types.Schema(type=types.Type.STRING),
                                "in_hours": types.Schema(type=types.Type.INTEGER),
                                "recurrence": types.Schema(type=types.Type.STRING),
                            },
                            required=["title"],
                        ),
                    ),
                    types.FunctionDeclaration(
                        name="list_reminders",
                        description="List upcoming scheduled reminders.",
                        parameters=types.Schema(type=types.Type.OBJECT, properties={}),
                    ),
                    types.FunctionDeclaration(
                        name="start_mock_interview",
                        description="Start a technical mock interview session and generate questions.",
                        parameters=types.Schema(
                            type=types.Type.OBJECT,
                            properties={
                                "topic": types.Schema(type=types.Type.STRING),
                                "difficulty": types.Schema(type=types.Type.STRING),
                                "num_questions": types.Schema(type=types.Type.INTEGER),
                            },
                            required=["topic"],
                        ),
                    ),
                    types.FunctionDeclaration(
                        name="search_documents",
                        description="Search uploaded PDF, Word, and text documents.",
                        parameters=types.Schema(
                            type=types.Type.OBJECT,
                            properties={"query": types.Schema(type=types.Type.STRING)},
                            required=["query"],
                        ),
                    ),
                    types.FunctionDeclaration(
                        name="search_web",
                        description="Search the live web for current information.",
                        parameters=types.Schema(
                            type=types.Type.OBJECT,
                            properties={"query": types.Schema(type=types.Type.STRING)},
                            required=["query"],
                        ),
                    ),
                    types.FunctionDeclaration(
                        name="browser_control",
                        description="Execute Playwright browser automation (navigate, extract_text, click, fill_form, submit_form, open_tab, list_tabs).",
                        parameters=types.Schema(
                            type=types.Type.OBJECT,
                            properties={
                                "action": types.Schema(type=types.Type.STRING),
                                "target_url": types.Schema(type=types.Type.STRING),
                                "selector": types.Schema(type=types.Type.STRING),
                            },
                            required=["action"],
                        ),
                    ),
                    types.FunctionDeclaration(
                        name="get_daily_summary",
                        description="Get today's logged activities, pending tasks, and focus recommendations.",
                        parameters=types.Schema(type=types.Type.OBJECT, properties={}),
                    ),
                ]
            )
        ]

    async def _run_gemini(
        self,
        db: AsyncSession,
        user_id: str,
        user_message: str,
        history: list[Message],
        memories: list[str],
    ) -> tuple[str, list[ToolCallRecord]]:
        client = genai.Client(api_key=self.settings.GEMINI_API_KEY)

        memory_block = ""
        if memories:
            memory_block = "\n\nRelevant memories:\n" + "\n".join(f"- {m}" for m in memories)

        contents: list[types.Content] = []
        for msg in history:
            role = "user" if msg.role == "user" else "model"
            contents.append(types.Content(role=role, parts=[types.Part.from_text(text=msg.content)]))
        contents.append(types.Content(role="user", parts=[types.Part.from_text(text=user_message)]))

        config = types.GenerateContentConfig(
            system_instruction=MIRA_SYSTEM_PROMPT + memory_block,
            tools=self._gemini_tool_declarations(),
            temperature=self.settings.MIRA_TEXT_TEMPERATURE,
        )

        tool_records: list[ToolCallRecord] = []
        response = await client.aio.models.generate_content(
            model=self.settings.GEMINI_TEXT_MODEL,
            contents=contents,
            config=config,
        )

        for _ in range(3):
            if not response.function_calls:
                break

            model_parts: list[types.Part] = []
            function_response_parts: list[types.Part] = []

            for call in response.function_calls:
                args = dict(call.args or {})
                result = await self._execute_tool(db, user_id, call.name, args)
                tool_records.append(ToolCallRecord(name=call.name, arguments=args, result=result))
                model_parts.append(types.Part.from_function_call(name=call.name, args=args))
                function_response_parts.append(
                    types.Part.from_function_response(name=call.name, response=result)
                )

            contents.append(types.Content(role="model", parts=model_parts))
            contents.append(types.Content(role="user", parts=function_response_parts))

            response = await client.aio.models.generate_content(
                model=self.settings.GEMINI_TEXT_MODEL,
                contents=contents,
                config=config,
            )

        return (response.text or "Done."), tool_records

    async def _run_local_fallback(
        self,
        db: AsyncSession,
        user_id: str,
        user_message: str,
        intent: str,
        memories: list[str],
    ) -> tuple[str, list[ToolCallRecord]]:
        """Deterministic fallback when GEMINI_API_KEY is unset or unavailable."""
        lowered = user_message.lower().strip()
        tool_records: list[ToolCallRecord] = []

        if lowered.startswith(("create task", "add task")):
            title = user_message.split(":", 1)[-1].strip() if ":" in user_message else user_message
            for prefix in ("create task", "add task"):
                if title.lower().startswith(prefix):
                    title = title[len(prefix) :].strip(" :-")
            title = title or "New MIRA Task"
            res = await self._execute_tool(db, user_id, "create_task", {"title": title})
            tool_records.append(ToolCallRecord(name="create_task", arguments={"title": title}, result=res))
            return f"Created task **{res['title']}** (status: {res['status']}).", tool_records

        if "pending task" in lowered or "my tasks" in lowered or "list tasks" in lowered:
            res = await self._execute_tool(db, user_id, "list_pending_tasks", {})
            tool_records.append(ToolCallRecord(name="list_pending_tasks", arguments={}, result=res))
            if res["count"] == 0:
                return "You currently have no pending tasks.", tool_records
            lines = "\n".join(f"- {t['title']} ({t['priority']})" for t in res["tasks"])
            return f"You have {res['count']} pending task(s):\n{lines}", tool_records

        if lowered.startswith(("log activity", "track ")):
            title = user_message.split(":", 1)[-1].strip() if ":" in user_message else user_message
            res = await self._execute_tool(
                db, user_id, "log_activity", {"title": title, "category": "general", "duration_minutes": 30}
            )
            tool_records.append(
                ToolCallRecord(
                    name="log_activity",
                    arguments={"title": title, "category": "general", "duration_minutes": 30},
                    result=res,
                )
            )
            return f"Logged activity **{res['title']}**.", tool_records

        if lowered.startswith(("remember:", "remember that", "remember this")):
            content = user_message.split(":", 1)[-1].strip() if ":" in user_message else user_message
            res = await self._execute_tool(
                db, user_id, "save_memory", {"content": content, "category": "general"}
            )
            tool_records.append(ToolCallRecord(name="save_memory", arguments={"content": content}, result=res))
            return f"Saved to long-term memory: **{res['content']}**.", tool_records

        if intent == "memory" and memories:
            return "Here is what I recall:\n" + "\n".join(f"- {m}" for m in memories), tool_records

        if lowered.startswith("remind me"):
            title = user_message[len("remind me") :].strip(" :-") or "MIRA Reminder"
            res = await self._execute_tool(db, user_id, "create_reminder", {"title": title, "in_hours": 24})
            tool_records.append(ToolCallRecord(name="create_reminder", arguments={"title": title}, result=res))
            return f"Scheduled reminder **{res['title']}** for {res['due_at']}.", tool_records

        if intent == "daily_summary":
            res = await self._execute_tool(db, user_id, "get_daily_summary", {})
            tool_records.append(ToolCallRecord(name="get_daily_summary", arguments={}, result=res))
            summary_text = (
                f"Daily Snapshot: {res['pending_tasks_count']} pending task(s), "
                f"{res['today_activities_count']} activity record(s) today "
                f"({res['total_minutes_logged_today']} min logged)."
            )
            return summary_text, tool_records

        fallback_text = (
            "MIRA is active across all 10 modules (currently using local intent fallback because "
            "`GEMINI_API_KEY` is not configured). Try `Create task: ...`, `List tasks`, "
            "`Log activity: ...`, `Remember: ...`, `Remind me ...`, or `Show my daily summary`."
        )
        return fallback_text, tool_records

    async def handle_message(
        self,
        db: AsyncSession,
        message: str,
        conversation_id: str | None = None,
        channel: str = "text",
        user_id: str | None = None,
    ) -> ChatResponse:
        if user_id is None:
            user = await get_or_create_local_user(db)
            user_id = user.id

        conversation = await self._ensure_conversation(
            db=db,
            user_id=user_id,
            conversation_id=conversation_id,
            channel=channel,
            first_message=message,
        )

        history = await self._get_recent_history(db, conversation.id)
        intent, module = self._classify_intent(message)
        retrieved = await self.memory.retrieve_relevant(db, user_id, message)
        memories = [m.content for m in retrieved]

        user_msg = Message(
            conversation_id=conversation.id,
            role="user",
            content=message,
            intent=intent,
        )
        db.add(user_msg)
        await db.commit()

        provider = "local-fallback"
        if self.settings.gemini_configured:
            try:
                reply, tool_calls = await self._run_gemini(
                    db=db,
                    user_id=user_id,
                    user_message=message,
                    history=history,
                    memories=memories,
                )
                provider = f"gemini:{self.settings.GEMINI_TEXT_MODEL}"
            except Exception as exc:
                logger.warning("Gemini call failed, falling back to local router: %s", exc)
                reply, tool_calls = await self._run_local_fallback(
                    db=db,
                    user_id=user_id,
                    user_message=message,
                    intent=intent,
                    memories=memories,
                )
                provider = "local-fallback (gemini-error)"
        else:
            reply, tool_calls = await self._run_local_fallback(
                db=db,
                user_id=user_id,
                user_message=message,
                intent=intent,
                memories=memories,
            )

        await self.memory.maybe_remember(db, user_id, message)

        assistant_msg = Message(
            conversation_id=conversation.id,
            role="assistant",
            content=reply,
            intent=intent,
        )
        db.add(assistant_msg)
        await db.commit()

        return ChatResponse(
            conversation_id=conversation.id,
            reply=reply,
            intent=intent,
            module=module,
            provider=provider,
            tool_calls=tool_calls,
        )
