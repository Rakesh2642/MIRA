import json
import re
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.core import (
    ActivityEvent,
    CaptureRecord,
    Note,
    ProductivityAuditRecord,
    Task,
)
from app.modules.tasks.service import create_task

VALID_SCOPES = {"WORK", "PERSONAL", "SHARED", "UNCLASSIFIED"}
WORK_CUES = re.compile(
    r"\b(work|client|sprint|deploy|office|team|project\s+report|quarterly|invoice|jira|pr)\b",
    re.IGNORECASE,
)
PERSONAL_CUES = re.compile(
    r"\b(personal|groceries|family|home|gym|workout|birthday|errand|shopping|vacation)\b",
    re.IGNORECASE,
)
SHARED_CUES = re.compile(r"\b(shared|both\s+work\s+and\s+personal)\b", re.IGNORECASE)


def classify_scope(text: str, explicit_hint: str | None = None) -> str:
    """Apply strict Work/Personal scope separation (Section 3.3)."""
    if explicit_hint and explicit_hint.upper() in VALID_SCOPES:
        return explicit_hint.upper()
    if PERSONAL_CUES.search(text):
        return "PERSONAL"
    if WORK_CUES.search(text):
        return "WORK"
    if SHARED_CUES.search(text):
        return "SHARED"
    return "UNCLASSIFIED"


def _resolve_relative_deadline(text: str) -> tuple[datetime | None, bool]:
    lowered = text.lower()
    now = datetime.now(UTC)
    if "today" in lowered:
        return (now.replace(hour=18, minute=0, second=0, microsecond=0), "hard" in lowered)
    if "tomorrow" in lowered:
        return ((now + timedelta(days=1)).replace(hour=18, minute=0, second=0, microsecond=0), False)
    if "next week" in lowered:
        return ((now + timedelta(days=7)).replace(hour=18, minute=0, second=0, microsecond=0), False)
    for idx, day in enumerate(("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")):
        if day in lowered:
            days_ahead = (idx - now.weekday()) % 7 or 7
            return ((now + timedelta(days=days_ahead)).replace(hour=17, minute=0, second=0, microsecond=0), True)
    return (None, False)


async def emit_activity_event(
    db: AsyncSession,
    user_id: str,
    event_type: str,
    entity_type: str,
    entity_id: str | None,
    scope: str = "UNCLASSIFIED",
    source_type: str = "user",
    actor: str = "user",
    duration_seconds: int = 0,
    outcome: str = "",
    reason: str = "",
    metadata: dict[str, object] | None = None,
) -> ActivityEvent:
    evt = ActivityEvent(
        user_id=user_id,
        event_type=event_type,
        entity_type=entity_type,
        entity_id=entity_id,
        scope=scope if scope in VALID_SCOPES else "UNCLASSIFIED",
        source_type=source_type,
        actor=actor,
        duration_seconds=duration_seconds,
        outcome=outcome,
        reason=reason,
        metadata_json=json.dumps(metadata or {}),
    )
    db.add(evt)
    await db.flush()
    return evt


async def create_note(
    db: AsyncSession,
    user_id: str,
    body: str,
    title: str = "",
    scope: str = "UNCLASSIFIED",
    tags: list[str] | None = None,
    linked_task_id: str | None = None,
    linked_project_id: str | None = None,
    source_capture_id: str | None = None,
) -> Note:
    norm_scope = scope.upper() if scope.upper() in VALID_SCOPES else classify_scope(body)
    note = Note(
        user_id=user_id,
        title=(title or body[:60]).strip(),
        body=body.strip(),
        scope=norm_scope,
        tags_json=json.dumps(tags or []),
        linked_task_id=linked_task_id,
        linked_project_id=linked_project_id,
        source_capture_id=source_capture_id,
    )
    db.add(note)
    await db.flush()
    await emit_activity_event(
        db,
        user_id=user_id,
        event_type="note.created",
        entity_type="note",
        entity_id=note.id,
        scope=norm_scope,
        outcome="created",
    )
    await db.commit()
    await db.refresh(note)
    return note


async def list_notes(
    db: AsyncSession,
    user_id: str,
    scope: str | None = None,
    q: str | None = None,
) -> list[Note]:
    stmt = select(Note).where(Note.user_id == user_id)
    if scope:
        norm = scope.upper()
        if norm == "WORK":
            stmt = stmt.where(Note.scope.in_(("WORK", "SHARED")))
        else:
            stmt = stmt.where(Note.scope == norm)
    stmt = stmt.order_by(Note.updated_at.desc()).limit(50)
    notes = list((await db.execute(stmt)).scalars().all())
    if q and q.strip():
        needle = q.strip().lower()
        notes = [n for n in notes if needle in n.body.lower() or needle in n.title.lower()]
    return notes


async def convert_note_to_tasks(
    db: AsyncSession,
    user_id: str,
    note_id: str,
) -> list[Task]:
    note = (
        await db.execute(select(Note).where(Note.id == note_id, Note.user_id == user_id))
    ).scalar_one_or_none()
    if note is None:
        return []
    lines = [
        ln.strip(" -*•")
        for ln in re.split(r"[\n;]+", note.body)
        if len(ln.strip(" -*•")) >= 4
    ]
    created: list[Task] = []
    for ln in lines[:10]:
        task = await create_task(
            db,
            user_id=user_id,
            title=ln[:255],
            scope=note.scope,
            source_message_id=note.source_capture_id,
        )
        created.append(task)
    return created


async def update_task_scope(
    db: AsyncSession,
    user_id: str,
    task_id: str,
    new_scope: str,
    reason: str = "user_scope_update",
) -> Task | None:
    norm = new_scope.upper()
    if norm not in VALID_SCOPES:
        raise ValueError(f"Scope must be one of {sorted(VALID_SCOPES)}")
    task = (
        await db.execute(select(Task).where(Task.id == task_id, Task.user_id == user_id))
    ).scalar_one_or_none()
    if task is None:
        return None
    old_scope = task.scope
    task.scope = norm
    task.version += 1
    db.add(
        ProductivityAuditRecord(
            user_id=user_id,
            entity_type="task",
            entity_id=task.id,
            operation="task.scope_changed",
            actor="user",
            before_json=json.dumps({"scope": old_scope}),
            after_json=json.dumps({"scope": norm}),
            reason=reason,
        )
    )
    await emit_activity_event(
        db,
        user_id=user_id,
        event_type="task.scope_changed",
        entity_type="task",
        entity_id=task.id,
        scope=norm,
        outcome=f"{old_scope}->{norm}",
        reason=reason,
    )
    await db.commit()
    await db.refresh(task)
    return task


async def process_capture(
    db: AsyncSession,
    user_id: str,
    raw_text: str,
    channel: str = "text",
    explicit_scope: str | None = None,
) -> dict[str, object]:
    """Multi-item natural language capture into Task/Note records (Section 3.1 & 5.1)."""
    cleaned = " ".join(raw_text.strip().split())
    capture = CaptureRecord(user_id=user_id, raw_text=cleaned, channel=channel, status="committed")
    db.add(capture)
    await db.flush()

    await emit_activity_event(
        db,
        user_id=user_id,
        event_type="capture.received",
        entity_type="capture",
        entity_id=capture.id,
        scope=classify_scope(cleaned, explicit_scope),
        source_type=channel,
    )

    # Check if explicit note capture
    lowered = cleaned.lower()
    if "save as a personal note" in lowered or "save as note" in lowered or lowered.startswith("note:"):
        note_scope = "PERSONAL" if "personal" in lowered else classify_scope(cleaned, explicit_scope)
        body = re.sub(
            r"^(?:save\s+as\s+(?:a\s+)?(?:personal\s+)?note[,:\s]*|note:\s*)",
            "",
            cleaned,
            flags=re.IGNORECASE,
        ).strip()
        note = await create_note(
            db,
            user_id=user_id,
            body=body or cleaned,
            scope=note_scope,
            source_capture_id=capture.id,
        )
        capture.parsed_items_json = json.dumps([{"type": "note", "id": note.id, "scope": note.scope}])
        await db.commit()
        return {
            "capture_id": capture.id,
            "created_tasks": [],
            "created_notes": [note],
            "clarifications": [],
        }

    # Parse trailing scope qualifiers e.g. "Groceries are personal. Report is work."
    sentences = [s.strip() for s in re.split(r"[.!?\n]+", cleaned) if s.strip()]
    scope_overrides: dict[str, str] = {}
    action_sentences: list[str] = []
    for sent in sentences:
        m = re.match(r"^([A-Za-z0-9\s]{2,32})\s+(?:is|are)\s+(personal|work|shared)$", sent, re.IGNORECASE)
        if m:
            scope_overrides[m.group(1).strip().lower()] = m.group(2).upper()
        else:
            action_sentences.append(sent)

    deadline, is_hard = _resolve_relative_deadline(cleaned)
    raw_clauses: list[str] = []
    for sent in action_sentences:
        stripped = re.sub(r"^(?:today|tomorrow|next\s+week)\s+", "", sent, flags=re.IGNORECASE).strip()
        parts = re.split(r"\s*,\s*and\s+|\s*,\s*|\s+and\s+", stripped)
        for p in parts:
            item = p.strip(" ,.")
            if len(item) >= 3:
                raw_clauses.append(item)

    if not raw_clauses:
        raw_clauses = [cleaned]

    created_tasks: list[Task] = []
    clarifications: list[str] = []
    parsed_meta: list[dict[str, object]] = []

    for clause in raw_clauses[:10]:
        override_scope: str | None = explicit_scope
        for kw, sc in scope_overrides.items():
            if kw in clause.lower():
                override_scope = sc
                break
        scope = classify_scope(clause, override_scope)
        task = await create_task(
            db,
            user_id=user_id,
            title=clause[:255],
            priority="high" if is_hard else "medium",
            scope=scope,
            deadline_at=deadline,
            is_hard_deadline=is_hard,
            source_message_id=capture.id,
        )
        await emit_activity_event(
            db,
            user_id=user_id,
            event_type="task.created",
            entity_type="task",
            entity_id=task.id,
            scope=scope,
            source_type=channel,
            metadata={"title": task.title},
        )
        created_tasks.append(task)
        parsed_meta.append({"type": "task", "id": task.id, "title": task.title, "scope": scope})
        if scope == "UNCLASSIFIED":
            clarifications.append(f"I left '{task.title}' UNCLASSIFIED. Should it be Personal or Work?")

    capture.parsed_items_json = json.dumps(parsed_meta)
    capture.status = "needs_clarification" if clarifications else "committed"
    await db.commit()
    return {
        "capture_id": capture.id,
        "created_tasks": created_tasks,
        "created_notes": [],
        "clarifications": clarifications,
    }
