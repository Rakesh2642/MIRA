"""Strictly READ-ONLY codebase & runtime diagnostics service for MIRA.

Security contract:
- No write, edit, delete, or command execution operations exist in this module.
- All paths are resolved inside PROJECT_ROOT and blocked from reading secrets/DBs
  (.env, .git, .venv, node_modules, __pycache__, *.db).
"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_active_database_backend
from app.models.core import Reminder
from app.modules.reminders.service import scheduler_status

PROJECT_ROOT = Path(__file__).resolve().parents[4]
ALLOWED_EXTENSIONS = {".py", ".ts", ".tsx", ".css", ".md", ".json"}
BLOCKED_SEGMENTS = {".git", ".venv", "node_modules", "__pycache__", ".next", ".pytest_cache"}
BLOCKED_FILES = {".env", ".env.local"}


def _is_safe_path(candidate: Path) -> bool:
    try:
        resolved = candidate.resolve()
    except OSError:
        return False
    if not resolved.is_relative_to(PROJECT_ROOT):
        return False
    rel_parts = set(resolved.relative_to(PROJECT_ROOT).parts)
    if rel_parts & BLOCKED_SEGMENTS:
        return False
    if resolved.name in BLOCKED_FILES or resolved.name.endswith((".db", ".sqlite", ".sqlite3")):
        return False
    return resolved.suffix.lower() in ALLOWED_EXTENSIONS


def search_source_code(query: str, folder: str = "", limit: int = 20) -> dict[str, object]:
    """Read-only case-insensitive search across MIRA source code."""
    needle = query.strip().lower()
    if len(needle) < 2:
        return {"query": query, "matches": [], "read_only": True}

    search_root = (PROJECT_ROOT / folder.strip("/\\")).resolve() if folder.strip() else PROJECT_ROOT
    if not search_root.is_relative_to(PROJECT_ROOT) or not search_root.exists():
        search_root = PROJECT_ROOT

    matches: list[dict[str, object]] = []
    for path in sorted(search_root.rglob("*")):
        if not path.is_file() or not _is_safe_path(path):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rel = path.relative_to(PROJECT_ROOT).as_posix()
        for line_no, line in enumerate(text.splitlines(), start=1):
            if needle in line.lower():
                matches.append(
                    {
                        "file": rel,
                        "line": line_no,
                        "snippet": line.strip()[:160],
                    }
                )
                if len(matches) >= min(40, limit):
                    return {"query": query, "matches": matches, "read_only": True}
    return {"query": query, "matches": matches, "read_only": True}


def read_source_file(
    relative_path: str, start_line: int = 1, end_line: int = 80
) -> dict[str, object]:
    """Read a bounded slice of a project source file (strictly read-only)."""
    clean_rel = relative_path.strip().lstrip("/\\")
    target = (PROJECT_ROOT / clean_rel).resolve()
    if not target.is_file() or not _is_safe_path(target):
        return {
            "found": False,
            "error": "File not found or blocked from diagnostics inspection.",
            "read_only": True,
        }

    lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    start = max(1, start_line)
    end = min(len(lines), max(start, min(end_line, start + 119)))
    excerpt = [f"{idx}: {lines[idx - 1]}" for idx in range(start, end + 1)]
    return {
        "found": True,
        "file": target.relative_to(PROJECT_ROOT).as_posix(),
        "start_line": start,
        "end_line": end,
        "total_lines": len(lines),
        "content": "\n".join(excerpt),
        "read_only": True,
    }


async def diagnose_issue(
    db: AsyncSession, user_id: str, issue_query: str
) -> dict[str, object]:
    """Inspect MIRA's source code and live runtime state (strictly read-only) to explain bugs."""
    low = issue_query.lower()
    hints: list[str] = []
    evidence: list[dict[str, object]] = []

    if any(k in low for k in ("remind", "3:00", "3pm", "alarm", "notify", "schedule", "timer")):
        rem_rows = list(
            (await db.execute(select(Reminder).where(Reminder.user_id == user_id))).scalars().all()
        )
        sched = scheduler_status()
        counts = {
            "total": len(rem_rows),
            "scheduled": sum(1 for r in rem_rows if r.status == "scheduled"),
            "triggered": sum(1 for r in rem_rows if r.status == "triggered"),
            "completed": sum(1 for r in rem_rows if r.status == "completed"),
        }
        hints.append(f"Reminder runtime state: scheduler={sched}, reminders={counts}")
        for term, folder in [
            ("check_due_reminders", "backend/app/modules/reminders"),
            ("create_reminder", "backend/voice_agent"),
            ("list_due_reminders", "backend/app/api/v1"),
        ]:
            evidence.extend(search_source_code(term, folder=folder, limit=5)["matches"])  # type: ignore[arg-type]
        suggested_files = [
            "backend/app/modules/reminders/service.py",
            "backend/voice_agent/agent.py",
            "backend/app/orchestrator/orchestrator.py",
            "frontend/src/app/page.tsx",
        ]
    elif any(k in low for k in ("voice", "wake", "hey mira", "greeting", "language", "livekit")):
        evidence.extend(search_source_code("MIRA_VOICE_", "backend", limit=8)["matches"])  # type: ignore[arg-type]
        evidence.extend(search_source_code("useWakeWordListener", "frontend/src", limit=5)["matches"])  # type: ignore[arg-type]
        suggested_files = [
            "backend/voice_agent/agent.py",
            "backend/app/modules/language/service.py",
            "frontend/src/hooks/useWakeWord.ts",
        ]
    elif any(k in low for k in ("resume", "interview", "career", "jd", "tailor")):
        evidence.extend(search_source_code("propose_tailoring", "backend/app/modules/career", limit=5)["matches"])  # type: ignore[arg-type]
        suggested_files = [
            "backend/app/modules/career/service.py",
            "backend/app/modules/interviews/service.py",
            "frontend/src/components/views/CareerAndDocsViews.tsx",
        ]
    else:
        tokens = [w for w in low.split() if len(w) >= 4][:3]
        for tok in tokens:
            evidence.extend(search_source_code(tok, limit=5)["matches"])  # type: ignore[arg-type]
        suggested_files = [
            "backend/app/api/v1/router.py",
            "backend/app/orchestrator/orchestrator.py",
        ]

    # Deduplicate matches while preserving order
    seen: set[tuple[object, object]] = set()
    unique_evidence: list[dict[str, object]] = []
    for item in evidence:
        key = (item.get("file"), item.get("line"))
        if key not in seen:
            seen.add(key)
            unique_evidence.append(item)

    return {
        "read_only": True,
        "can_modify_code": False,
        "database_backend": get_active_database_backend(),
        "issue_query": issue_query,
        "runtime_checks": hints,
        "suspect_files": suggested_files,
        "code_matches": unique_evidence[:15],
        "guidance": (
            "Read-only diagnosis complete. Share these exact files and line numbers when updating the codebase."
        ),
    }
