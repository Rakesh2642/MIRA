"""MIRA Free Open-Source MCP Server & Unified Tool Hub (Section 9.4).

Run standalone over stdio:
    cd backend && .venv/Scripts/python.exe -m app.modules.mcp.server
"""

import json

from mcp.server.mcpserver import MCPServer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.modules.activities.service import log_activity
from app.modules.auth.service import get_or_create_local_user
from app.modules.automation.service import run_or_queue_automation
from app.modules.integrations.google_mcp import fetch_calendar_events, fetch_gmail_digest
from app.modules.productivity.capture import (
    create_note,
    list_notes,
    process_capture,
    update_task_scope,
)
from app.modules.productivity.planner import (
    build_daily_report,
    generate_daily_plan,
    get_today_plan,
)
from app.modules.tasks.service import complete_task, create_task, update_task_state

mcp = MCPServer("mira-productivity")

MCP_TOOL_CATALOG: list[dict[str, object]] = [
    {
        "name": "task_create",
        "description": "Create a canonical task with explicit scope (WORK, PERSONAL, SHARED, UNCLASSIFIED).",
        "parameters": ["title", "scope", "priority", "estimated_minutes"],
    },
    {
        "name": "task_update",
        "description": "Update task lifecycle state or scope safely.",
        "parameters": ["task_id", "status", "scope", "priority"],
    },
    {
        "name": "task_complete",
        "description": "Mark a task completed with optional completion evidence.",
        "parameters": ["task_id", "completion_evidence"],
    },
    {
        "name": "note_create",
        "description": "Save a scope-isolated note.",
        "parameters": ["body", "title", "scope"],
    },
    {
        "name": "note_search",
        "description": "Search notes strictly filtered by scope.",
        "parameters": ["query", "scope"],
    },
    {
        "name": "capture_to_inbox",
        "description": "Parse multi-item natural language capture into scoped tasks or notes.",
        "parameters": ["raw_text", "scope"],
    },
    {
        "name": "plan_generate",
        "description": "Run the constraint-based daily planner preserving locked blocks.",
        "parameters": ["work_start_hour", "work_end_hour", "scope"],
    },
    {
        "name": "plan_preview",
        "description": "Preview today's active/draft daily schedule.",
        "parameters": ["plan_date"],
    },
    {
        "name": "activity_log",
        "description": "Record an explicit work or personal activity entry.",
        "parameters": ["title", "category", "duration_minutes"],
    },
    {
        "name": "daily_report",
        "description": "Generate evidence-based daily report filtered by scope.",
        "parameters": ["scope"],
    },
    {
        "name": "calendar_availability",
        "description": "Fetch events from connected personal Google Calendar or .ics feed.",
        "parameters": [],
    },
    {
        "name": "gmail_inbox_digest",
        "description": "Fetch read-only digest from connected personal Gmail account.",
        "parameters": ["max_results"],
    },
    {
        "name": "browser_action",
        "description": "Open, navigate, extract text, or click inside the configured ego lite browser.",
        "parameters": ["action", "target_url", "selector"],
    },
]


def list_mira_mcp_tools() -> list[dict[str, object]]:
    return MCP_TOOL_CATALOG


async def dispatch_mcp_tool(
    db: AsyncSession,
    user_id: str,
    tool_name: str,
    arguments: dict[str, object] | None = None,
) -> dict[str, object]:
    """Policy-checked backend dispatcher shared by FastMCP and REST MCP Hub."""
    args = arguments or {}

    if tool_name == "task_create":
        task = await create_task(
            db,
            user_id=user_id,
            title=str(args.get("title", "New Task")),
            scope=str(args.get("scope", "UNCLASSIFIED")),
            priority=str(args.get("priority", "medium")),
            estimated_minutes=int(args.get("estimated_minutes", 30)),  # type: ignore[arg-type]
        )
        return {"id": task.id, "title": task.title, "scope": task.scope, "status": task.status}

    if tool_name == "task_update":
        tid = str(args.get("task_id", ""))
        if args.get("scope"):
            await update_task_scope(db, user_id, tid, str(args["scope"]))
        updated = await update_task_state(
            db,
            user_id,
            tid,
            new_status=str(args["status"]) if args.get("status") else None,
            priority=str(args["priority"]) if args.get("priority") else None,
        )
        if updated is None:
            return {"error": "Task not found"}
        return {"id": updated.id, "title": updated.title, "scope": updated.scope, "status": updated.status}

    if tool_name == "task_complete":
        done = await complete_task(
            db,
            user_id,
            str(args.get("task_id", "")),
            completion_evidence=str(args["completion_evidence"]) if args.get("completion_evidence") else None,
        )
        if done is None:
            return {"error": "Task not found"}
        return {"id": done.id, "status": done.status}

    if tool_name == "note_create":
        note = await create_note(
            db,
            user_id=user_id,
            body=str(args.get("body", "")),
            title=str(args.get("title", "")),
            scope=str(args.get("scope", "UNCLASSIFIED")),
        )
        return {"id": note.id, "title": note.title, "scope": note.scope}

    if tool_name == "note_search":
        notes = await list_notes(
            db,
            user_id=user_id,
            scope=str(args["scope"]) if args.get("scope") else None,
            q=str(args.get("query", "")),
        )
        return {
            "count": len(notes),
            "notes": [{"id": n.id, "title": n.title, "scope": n.scope, "body": n.body} for n in notes],
        }

    if tool_name == "capture_to_inbox":
        res = await process_capture(
            db,
            user_id=user_id,
            raw_text=str(args.get("raw_text", "")),
            channel="mcp",
            explicit_scope=str(args["scope"]) if args.get("scope") else None,
        )
        return {
            "capture_id": res["capture_id"],
            "tasks_created": len(res["created_tasks"]),  # type: ignore[arg-type]
            "notes_created": len(res["created_notes"]),  # type: ignore[arg-type]
            "clarifications": res["clarifications"],
        }

    if tool_name == "plan_generate":
        plan = await generate_daily_plan(
            db,
            user_id=user_id,
            work_start_hour=int(args.get("work_start_hour", 9)),  # type: ignore[arg-type]
            work_end_hour=int(args.get("work_end_hour", 18)),  # type: ignore[arg-type]
            scope=str(args["scope"]) if args.get("scope") else None,
        )
        return {
            "plan_id": plan.id,
            "date": plan.plan_date,
            "state": plan.state,
            "rationale": plan.rationale_summary,
            "blocks": [
                {
                    "id": b.id,
                    "title": b.title,
                    "scope": b.scope,
                    "start_at": b.start_at.isoformat(),
                    "end_at": b.end_at.isoformat(),
                    "locked": b.locked,
                }
                for b in plan.blocks
            ],
        }

    if tool_name == "plan_preview":
        plan = await get_today_plan(
            db,
            user_id=user_id,
            plan_date=str(args["plan_date"]) if args.get("plan_date") else None,
        )
        if plan is None:
            return {"plan": None, "message": "No daily plan generated yet."}
        return {
            "plan_id": plan.id,
            "date": plan.plan_date,
            "state": plan.state,
            "blocks": [
                {"id": b.id, "title": b.title, "scope": b.scope, "locked": b.locked}
                for b in plan.blocks
            ],
        }

    if tool_name == "activity_log":
        act = await log_activity(
            db,
            user_id=user_id,
            title=str(args.get("title", "Activity")),
            category=str(args.get("category", "general")),
            duration_minutes=int(args.get("duration_minutes", 30)),  # type: ignore[arg-type]
        )
        return {"id": act.id, "title": act.title, "duration_minutes": act.duration_minutes}

    if tool_name == "daily_report":
        return await build_daily_report(
            db, user_id=user_id, scope=str(args["scope"]) if args.get("scope") else None
        )

    if tool_name == "calendar_availability":
        return await fetch_calendar_events(db, user_id=user_id)

    if tool_name == "gmail_inbox_digest":
        return await fetch_gmail_digest(
            db, user_id=user_id, max_results=int(args.get("max_results", 5))  # type: ignore[arg-type]
        )

    if tool_name == "browser_action":
        action = str(args.get("action", "navigate"))
        target_url = str(args["target_url"]) if args.get("target_url") else None
        params: dict[str, object] = {}
        if args.get("selector"):
            params["selector"] = str(args["selector"])
        if args.get("headless") is not None:
            params["headless"] = bool(args["headless"])
        log = await run_or_queue_automation(
            db=db,
            user_id=user_id,
            action=action,
            target_url=target_url,
            parameters=params,
        )
        return {"id": log.id, "status": log.status, "summary": log.result_summary}

    raise ValueError(f"Unknown MCP tool: {tool_name}")


async def _run_local_tool(name: str, arguments: dict[str, object]) -> str:
    async with AsyncSessionLocal() as db:
        user = await get_or_create_local_user(db)
        result = await dispatch_mcp_tool(db, user.id, name, arguments)
        return json.dumps(result, default=str)


@mcp.tool()
async def task_create(
    title: str,
    scope: str = "PERSONAL",
    priority: str = "medium",
    estimated_minutes: int = 30,
) -> str:
    """Create a MIRA task scoped as WORK, PERSONAL, SHARED, or UNCLASSIFIED."""
    return await _run_local_tool(
        "task_create",
        {
            "title": title,
            "scope": scope,
            "priority": priority,
            "estimated_minutes": estimated_minutes,
        },
    )


@mcp.tool()
async def note_create(body: str, title: str = "", scope: str = "PERSONAL") -> str:
    """Save a scope-isolated note in MIRA."""
    return await _run_local_tool("note_create", {"body": body, "title": title, "scope": scope})


@mcp.tool()
async def plan_generate(work_start_hour: int = 9, work_end_hour: int = 18, scope: str = "") -> str:
    """Generate a feasible daily time-blocked plan."""
    return await _run_local_tool(
        "plan_generate",
        {"work_start_hour": work_start_hour, "work_end_hour": work_end_hour, "scope": scope},
    )


@mcp.tool()
async def daily_report(scope: str = "") -> str:
    """Get MIRA's evidence-based daily productivity report."""
    return await _run_local_tool("daily_report", {"scope": scope})


@mcp.tool()
async def gmail_inbox_digest(max_results: int = 5) -> str:
    """Read recent messages from the user's connected personal Gmail account."""
    return await _run_local_tool("gmail_inbox_digest", {"max_results": max_results})


@mcp.tool()
async def calendar_availability() -> str:
    """Check events from the user's connected personal Google Calendar or .ics feed."""
    return await _run_local_tool("calendar_availability", {})


@mcp.tool()
async def browser_action(
    action: str = "navigate",
    target_url: str = "",
    selector: str = "",
) -> str:
    """Automate a page in the user's ego lite browser with safe confirmation gates."""
    return await _run_local_tool(
        "browser_action",
        {"action": action, "target_url": target_url, "selector": selector},
    )


if __name__ == "__main__":
    mcp.run()
