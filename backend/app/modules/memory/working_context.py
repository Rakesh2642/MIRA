import json
import re
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.core import Episode, MemoryRecord, ProceduralRoutine, WorkingContext

ENTITY_RE = re.compile(r"\b([A-Z][a-zA-Z0-9_-]{2,}|FastAPI|PostgreSQL|pgvector|Ollama|LiveKit|Docker)\b")


def _extract_entities(text: str) -> list[str]:
    seen: list[str] = []
    for match in ENTITY_RE.findall(text):
        if match not in seen:
            seen.append(match)
        if len(seen) >= 8:
            break
    return seen


async def update_working_context(
    db: AsyncSession,
    user_id: str,
    conversation_id: str,
    message: str,
    intent: str,
    relevant_memory_ids: list[str],
    source_message_id: str | None = None,
    pending_actions: list[str] | None = None,
    current_project_id: str | None = None,
) -> WorkingContext:
    res = await db.execute(
        select(WorkingContext).where(
            WorkingContext.conversation_id == conversation_id,
            WorkingContext.user_id == user_id,
        )
    )
    wc = res.scalar_one_or_none()
    entities = _extract_entities(message)
    now = datetime.now(UTC)

    if wc is None:
        wc = WorkingContext(
            conversation_id=conversation_id,
            user_id=user_id,
            current_goal=message[:200],
            active_entities_json=json.dumps(entities),
            current_project_id=current_project_id,
            decisions_json=json.dumps([]),
            unresolved_questions_json=json.dumps(
                [message[:160]] if "?" in message else []
            ),
            pending_actions_json=json.dumps(pending_actions or []),
            last_confirmed_state=intent,
            relevant_memory_ids_json=json.dumps(relevant_memory_ids[:10]),
            source_message_ids_json=json.dumps([source_message_id] if source_message_id else []),
            updated_at=now,
        )
        db.add(wc)
    else:
        prior_entities = json.loads(wc.active_entities_json or "[]")
        merged_entities = list(dict.fromkeys([*prior_entities, *entities]))[:12]
        wc.active_entities_json = json.dumps(merged_entities)
        if intent not in {"general", "greeting"} or not wc.current_goal:
            wc.current_goal = message[:200]
        if current_project_id:
            wc.current_project_id = current_project_id
        if "?" in message:
            qs = json.loads(wc.unresolved_questions_json or "[]")
            qs.append(message[:160])
            wc.unresolved_questions_json = json.dumps(qs[-5:])
        if pending_actions:
            wc.pending_actions_json = json.dumps(pending_actions[-6:])
        wc.last_confirmed_state = intent
        wc.relevant_memory_ids_json = json.dumps(relevant_memory_ids[:10])
        if source_message_id:
            src_ids = json.loads(wc.source_message_ids_json or "[]")
            if source_message_id not in src_ids:
                src_ids.append(source_message_id)
            wc.source_message_ids_json = json.dumps(src_ids[-20:])
        wc.updated_at = now

    await db.commit()
    await db.refresh(wc)
    return wc


async def get_working_context(
    db: AsyncSession, user_id: str, conversation_id: str
) -> WorkingContext | None:
    res = await db.execute(
        select(WorkingContext).where(
            WorkingContext.conversation_id == conversation_id,
            WorkingContext.user_id == user_id,
        )
    )
    return res.scalar_one_or_none()


async def record_episode(
    db: AsyncSession,
    user_id: str,
    title: str,
    context: str,
    actions: list[str] | None = None,
    outcome: str = "",
    sentiment_label: str = "neutral",
    conversation_id: str | None = None,
    source_message_ids: list[str] | None = None,
) -> Episode:
    ep = Episode(
        user_id=user_id,
        conversation_id=conversation_id,
        title=title[:255],
        context=context,
        actions_json=json.dumps(actions or []),
        outcome=outcome,
        sentiment_label=sentiment_label,
        source_message_ids_json=json.dumps(source_message_ids or []),
    )
    db.add(ep)
    await db.commit()
    await db.refresh(ep)
    return ep


async def list_episodes(db: AsyncSession, user_id: str, limit: int = 30) -> list[Episode]:
    res = await db.execute(
        select(Episode)
        .where(Episode.user_id == user_id)
        .order_by(Episode.occurred_at.desc())
        .limit(limit)
    )
    return list(res.scalars().all())


async def observe_routine_signal(
    db: AsyncSession,
    user_id: str,
    name: str,
    trigger_condition: str,
    steps: list[str],
) -> ProceduralRoutine:
    res = await db.execute(
        select(ProceduralRoutine).where(
            ProceduralRoutine.user_id == user_id,
            ProceduralRoutine.name == name,
        )
    )
    existing = res.scalar_one_or_none()
    now = datetime.now(UTC)
    if existing is not None:
        existing.observation_count += 1
        existing.last_observed_at = now
        if steps:
            existing.steps_json = json.dumps(steps)
        await db.commit()
        await db.refresh(existing)
        return existing

    routine = ProceduralRoutine(
        user_id=user_id,
        name=name[:255],
        trigger_condition=trigger_condition[:255],
        steps_json=json.dumps(steps),
        observation_count=1,
        confirmation_status="candidate",
    )
    db.add(routine)
    await db.commit()
    await db.refresh(routine)
    return routine


async def list_routines(db: AsyncSession, user_id: str) -> list[ProceduralRoutine]:
    res = await db.execute(
        select(ProceduralRoutine)
        .where(ProceduralRoutine.user_id == user_id)
        .order_by(ProceduralRoutine.observation_count.desc())
    )
    return list(res.scalars().all())


async def confirm_routine(
    db: AsyncSession, user_id: str, routine_id: str, approved: bool = True
) -> ProceduralRoutine | None:
    res = await db.execute(
        select(ProceduralRoutine).where(
            ProceduralRoutine.id == routine_id,
            ProceduralRoutine.user_id == user_id,
        )
    )
    routine = res.scalar_one_or_none()
    if routine is None:
        return None
    routine.confirmation_status = "confirmed" if approved else "rejected"
    await db.commit()
    await db.refresh(routine)
    return routine


async def run_consolidation(db: AsyncSession, user_id: str) -> dict[str, object]:
    """Synthesize unconsolidated episodes into a traceable summary without deleting episodes."""
    res = await db.execute(
        select(Episode)
        .where(Episode.user_id == user_id, Episode.consolidated.is_(False))
        .order_by(Episode.occurred_at.asc())
        .limit(20)
    )
    episodes = list(res.scalars().all())
    if not episodes:
        return {"consolidated_episodes": 0, "summary_memory_id": None}

    ep_ids = [e.id for e in episodes]
    bullets = [f"- {e.title}: {e.outcome or e.context[:100]}" for e in episodes]
    summary_text = "Consolidated session episodes:\n" + "\n".join(bullets)

    summary_mem = MemoryRecord(
        user_id=user_id,
        content=summary_text,
        category="episode_summary",
        source="consolidation",
        memory_type="episode",
        title=f"Consolidated Summary ({len(episodes)} episodes)",
        status="active",
        confidence=0.85,
        importance=65,
        sensitivity="personal",
        explicitness="inferred",
        structured_payload_json=json.dumps({"source_episode_ids": ep_ids}),
    )
    db.add(summary_mem)
    for e in episodes:
        e.consolidated = True
    await db.commit()
    await db.refresh(summary_mem)
    return {"consolidated_episodes": len(episodes), "summary_memory_id": summary_mem.id}
