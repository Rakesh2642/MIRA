import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.core import ConsentRecord, MemoryConflict, MemoryRecord, MemoryVersion

SENSITIVE_RESTRICTED_RE = re.compile(
    r"\b(password|passwd|api[_\s]?key|secret[_\s]?key|access[_\s]?token|private[_\s]?key|"
    r"ssn|social\s+security|credit\s+card|cvv|aadhaar)\b|sk-[A-Za-z0-9]{10,}",
    re.IGNORECASE,
)
SENSITIVE_PERSONAL_RE = re.compile(
    r"\b(salary|compensation|bank\s+account|medical|diagnosis|medication|passport|pan\s+card)\b",
    re.IGNORECASE,
)
PREF_PREFIX_RE = re.compile(
    r"^(?:my\s+preference\s+(?:is\s+)?|i\s+prefer\s+|my\s+favorite\s+(?:[a-z]+\s+)?is\s+|"
    r"we\s+use\s+|our\s+(?:primary\s+)?stack\s+is\s+|actually\s+i\s+switched\s+to\s+)",
    re.IGNORECASE,
)
CONFLICT_CUE_RE = re.compile(
    r"\b(actually|instead|switched\s+(?:from|to)|no\s+longer|not\s+using|replaced|moved\s+to)\b",
    re.IGNORECASE,
)
EXPLICIT_FACT_TRIGGERS = (
    "remember that",
    "remember this",
    "note that",
    "i am working on",
    "decided to",
    "we decided",
)
INFERRED_TRIGGERS = ("i usually", "maybe i should", "every monday", "every week", "i tend to")


@dataclass
class CandidateMemory:
    value: str
    memory_type: str = "fact"
    category: str = "general"
    subject: str | None = None
    predicate: str | None = None
    title: str = ""
    confidence: float = 0.85
    importance: int = 55
    sensitivity: str = "personal"
    explicitness: str = "explicit"
    source_message_id: str | None = None
    source_uri: str | None = None
    proposed_action: str = "create"
    rationale: str = ""


def _tokens(text: str) -> set[str]:
    stop = {"the", "a", "an", "is", "are", "to", "for", "of", "and", "in", "on", "with", "that", "this"}
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in stop and len(w) > 1}


def classify_sensitivity(text: str) -> str:
    if SENSITIVE_RESTRICTED_RE.search(text):
        return "restricted"
    if SENSITIVE_PERSONAL_RE.search(text):
        return "sensitive"
    return "personal"


def _extract_subject_key(text: str) -> str | None:
    """Extract normalized key phrase for conflict detection on preferences/stack."""
    lowered = text.lower().strip()
    m = re.match(
        r"^(?:remember\s+that\s+)?(my\s+[a-z\s]{2,24}?|our\s+[a-z\s]{2,24}?)\s+(?:is|are)\b",
        lowered,
    )
    if m:
        return " ".join(m.group(1).split())
    if re.search(r"\b(i\s+prefer|my\s+preference|we\s+use|switched\s+to|our\s+stack)\b", lowered):
        if any(db_kw in lowered for db_kw in ("postgres", "postgresql", "sqlite", "mysql", "mongodb")):
            return "database_choice"
        if any(lang_kw in lowered for lang_kw in ("tamil", "telugu", "hindi", "english")):
            return "language_preference"
        if any(ed_kw in lowered for ed_kw in ("vscode", "vs code", "neovim", "vim", "cursor", "pycharm")):
            return "editor_choice"
        return "user_preference"
    return None


def extract_candidates_from_turn(
    message: str,
    source_message_id: str | None = None,
) -> list[CandidateMemory]:
    cleaned = " ".join(message.strip().split())
    if len(cleaned) < 6:
        return []

    lowered = cleaned.lower()
    sensitivity = classify_sensitivity(cleaned)

    if any(t in lowered for t in ("remember that", "remember this", "note that")):
        mem_type = "fact"
        cat = "general"
        explicitness = "explicit"
        conf = 0.9
        imp = 70
        rationale = "explicit_remember_trigger"
    elif "decided to" in lowered or "we decided" in lowered or lowered.startswith("decision:"):
        mem_type = "decision"
        cat = "decision"
        explicitness = "explicit"
        conf = 0.9
        imp = 80
        rationale = "explicit_decision_statement"
    elif PREF_PREFIX_RE.search(cleaned) or "my preference" in lowered or "i prefer" in lowered:
        mem_type = "preference"
        cat = "preference"
        explicitness = "explicit"
        conf = 0.88
        imp = 75
        rationale = "explicit_preference_statement"
    elif "i am working on" in lowered or "working on " in lowered:
        mem_type = "fact"
        cat = "project"
        explicitness = "explicit"
        conf = 0.86
        imp = 70
        rationale = "active_project_statement"
    elif any(t in lowered for t in INFERRED_TRIGGERS):
        mem_type = "routine_candidate"
        cat = "routine"
        explicitness = "inferred"
        conf = 0.62
        imp = 45
        rationale = "inferred_routine_signal"
    elif sensitivity in {"restricted", "sensitive"}:
        mem_type = "fact"
        cat = "sensitive"
        explicitness = "explicit"
        conf = 0.85
        imp = 60
        rationale = "sensitive_statement_held_for_confirmation"
    else:
        return []

    return [
        CandidateMemory(
            value=cleaned,
            memory_type=mem_type,
            category=cat,
            subject=_extract_subject_key(cleaned),
            title=cleaned[:80],
            confidence=conf,
            importance=imp,
            sensitivity=sensitivity,
            explicitness=explicitness,
            source_message_id=source_message_id,
            rationale=rationale,
        )
    ]


async def _append_version(
    db: AsyncSession,
    memory_id: str,
    user_id: str,
    previous_value: str | None,
    new_value: str,
    reason: str,
    actor: str = "system",
    source_message_id: str | None = None,
) -> MemoryVersion:
    res = await db.execute(
        select(MemoryVersion)
        .where(MemoryVersion.memory_id == memory_id)
        .order_by(MemoryVersion.version.desc())
        .limit(1)
    )
    latest = res.scalar_one_or_none()
    next_ver = (latest.version + 1) if latest is not None else 1
    ver = MemoryVersion(
        memory_id=memory_id,
        user_id=user_id,
        version=next_ver,
        previous_value=previous_value,
        new_value=new_value,
        reason=reason,
        actor=actor,
        source_message_id=source_message_id,
    )
    db.add(ver)
    await db.flush()
    return ver


async def admit_candidate(
    db: AsyncSession,
    user_id: str,
    candidate: CandidateMemory,
    embedding: list[float] | None = None,
) -> dict[str, object]:
    """Run the 8-Gate Memory Admission Pipeline (Whitepaper Section 8)."""
    settings = get_settings()
    val = candidate.value.strip()

    # Gate 1: Schema check
    if len(val) < 3:
        return {"action": "rejected", "reason": "schema_empty_value"}

    # Gate 2: Source provenance check
    if not candidate.source_message_id and not candidate.source_uri and candidate.explicitness != "explicit":
        return {"action": "rejected", "reason": "missing_source_provenance"}

    # Gate 3 & Gate 8 (early consent policy check): memory retention consent
    consent_res = await db.execute(
        select(ConsentRecord).where(
            ConsentRecord.user_id == user_id,
            ConsentRecord.purpose == "memory_retention",
        )
    )
    consent = consent_res.scalar_one_or_none()
    if consent is not None and not consent.granted:
        return {"action": "discarded", "reason": "memory_retention_consent_revoked"}

    # Load active memories owned by user_id (Gate 3 ownership filter)
    active_res = await db.execute(
        select(MemoryRecord).where(
            MemoryRecord.user_id == user_id,
            MemoryRecord.status == "active",
        )
    )
    existing_active = list(active_res.scalars().all())
    cand_tokens = _tokens(val)

    # Gate 6: Deduplication against active records
    for ex in existing_active:
        ex_tokens = _tokens(ex.content)
        if cand_tokens and ex_tokens:
            jaccard = len(cand_tokens & ex_tokens) / len(cand_tokens | ex_tokens)
            if jaccard >= 0.78 or val.lower() == ex.content.strip().lower():
                return {"action": "deduplicated", "memory_id": ex.id}

    # Gate 7: Conflict detection (contradictions never silently overwrite)
    conflicting_existing: MemoryRecord | None = None
    cand_subj = candidate.subject or _extract_subject_key(val)
    has_conflict_cue = bool(CONFLICT_CUE_RE.search(val))
    for ex in existing_active:
        ex_subj = _extract_subject_key(ex.content)
        if cand_subj and ex_subj and cand_subj == ex_subj:
            conflicting_existing = ex
            break
        if has_conflict_cue and cand_tokens and _tokens(ex.content):
            overlap = len(cand_tokens & _tokens(ex.content))
            if overlap >= 2:
                conflicting_existing = ex
                break

    # Gate 4 (Sensitivity) + Gate 5 (Confidence & Explicitness)
    if conflicting_existing is not None:
        status = "candidate"
        reason = "conflict_held_for_resolution"
    elif candidate.sensitivity in {"restricted", "sensitive"}:
        status = "candidate"
        reason = f"sensitivity_{candidate.sensitivity}_confirmation_required"
    elif (
        candidate.explicitness == "explicit"
        and candidate.confidence >= settings.MEMORY_AUTO_SAVE_THRESHOLD
    ):
        status = "active"
        reason = "auto_committed"
    else:
        status = "candidate"
        reason = "below_auto_save_threshold"

    rec = MemoryRecord(
        user_id=user_id,
        content=val,
        category=candidate.category,
        source="orchestrator" if candidate.source_message_id else "user",
        embedding_json=json.dumps(embedding) if embedding else None,
        memory_type=candidate.memory_type,
        title=candidate.title or val[:80],
        status=status,
        confidence=candidate.confidence,
        importance=candidate.importance,
        sensitivity=candidate.sensitivity,
        explicitness=candidate.explicitness,
        source_message_id=candidate.source_message_id,
        source_uri=candidate.source_uri,
        structured_payload_json=json.dumps(
            {"subject": cand_subj, "rationale": candidate.rationale}
        ),
    )
    db.add(rec)
    await db.flush()
    await _append_version(
        db,
        memory_id=rec.id,
        user_id=user_id,
        previous_value=None,
        new_value=val,
        reason=reason,
        actor="system",
        source_message_id=candidate.source_message_id,
    )

    conflict_id: str | None = None
    if conflicting_existing is not None:
        conflict = MemoryConflict(
            user_id=user_id,
            candidate_memory_id=rec.id,
            existing_memory_id=conflicting_existing.id,
            conflict_type="contradiction",
            resolution_status="open",
        )
        db.add(conflict)
        await db.flush()
        conflict_id = conflict.id

    await db.commit()
    await db.refresh(rec)
    return {
        "action": "conflict_detected" if conflict_id else status,
        "memory_id": rec.id,
        "status": status,
        "conflict_id": conflict_id,
        "reason": reason,
    }


async def correct_memory(
    db: AsyncSession,
    user_id: str,
    memory_id: str,
    new_content: str,
    reason: str = "user_correction",
    category: str | None = None,
    valid_to: datetime | None = None,
    source_message_id: str | None = None,
) -> tuple[MemoryRecord | None, MemoryVersion | None]:
    res = await db.execute(
        select(MemoryRecord).where(MemoryRecord.id == memory_id, MemoryRecord.user_id == user_id)
    )
    rec = res.scalar_one_or_none()
    if rec is None:
        return (None, None)

    prev = rec.content
    rec.content = new_content.strip()
    if category:
        rec.category = category
    if valid_to is not None:
        rec.valid_to = valid_to
    rec.status = "active"
    rec.updated_at = datetime.now(UTC)

    ver = await _append_version(
        db,
        memory_id=rec.id,
        user_id=user_id,
        previous_value=prev,
        new_value=rec.content,
        reason=reason,
        actor="user",
        source_message_id=source_message_id,
    )
    await db.commit()
    await db.refresh(rec)
    return (rec, ver)


async def approve_candidate(
    db: AsyncSession,
    user_id: str,
    memory_id: str,
) -> MemoryRecord | None:
    res = await db.execute(
        select(MemoryRecord).where(MemoryRecord.id == memory_id, MemoryRecord.user_id == user_id)
    )
    rec = res.scalar_one_or_none()
    if rec is None:
        return None
    rec.status = "active"
    rec.explicitness = "explicit"
    rec.confidence = max(rec.confidence, 0.9)
    rec.updated_at = datetime.now(UTC)
    await _append_version(
        db,
        memory_id=rec.id,
        user_id=user_id,
        previous_value=rec.content,
        new_value=rec.content,
        reason="user_approved_candidate",
        actor="user",
    )
    await db.commit()
    await db.refresh(rec)
    return rec


async def archive_memory(
    db: AsyncSession,
    user_id: str,
    memory_id: str,
) -> MemoryRecord | None:
    res = await db.execute(
        select(MemoryRecord).where(MemoryRecord.id == memory_id, MemoryRecord.user_id == user_id)
    )
    rec = res.scalar_one_or_none()
    if rec is None:
        return None
    now = datetime.now(UTC)
    rec.status = "archived"
    rec.valid_to = rec.valid_to or now
    rec.updated_at = now
    await _append_version(
        db,
        memory_id=rec.id,
        user_id=user_id,
        previous_value=rec.content,
        new_value=rec.content,
        reason="user_archived",
        actor="user",
    )
    await db.commit()
    await db.refresh(rec)
    return rec


async def list_open_conflicts(
    db: AsyncSession,
    user_id: str,
) -> list[dict[str, object]]:
    res = await db.execute(
        select(MemoryConflict)
        .where(MemoryConflict.user_id == user_id, MemoryConflict.resolution_status == "open")
        .order_by(MemoryConflict.created_at.desc())
    )
    conflicts = list(res.scalars().all())
    out: list[dict[str, object]] = []
    for c in conflicts:
        cand = (
            await db.execute(select(MemoryRecord).where(MemoryRecord.id == c.candidate_memory_id))
        ).scalar_one_or_none()
        ex = (
            await db.execute(select(MemoryRecord).where(MemoryRecord.id == c.existing_memory_id))
        ).scalar_one_or_none()
        out.append(
            {
                "id": c.id,
                "conflict_type": c.conflict_type,
                "resolution_status": c.resolution_status,
                "created_at": c.created_at,
                "candidate": {
                    "id": cand.id,
                    "content": cand.content,
                    "created_at": cand.created_at,
                }
                if cand
                else None,
                "existing": {
                    "id": ex.id,
                    "content": ex.content,
                    "created_at": ex.created_at,
                }
                if ex
                else None,
            }
        )
    return out


async def resolve_conflict(
    db: AsyncSession,
    user_id: str,
    conflict_id: str,
    resolution: str,
    note: str | None = None,
) -> MemoryConflict | None:
    res = await db.execute(
        select(MemoryConflict).where(
            MemoryConflict.id == conflict_id,
            MemoryConflict.user_id == user_id,
        )
    )
    conflict = res.scalar_one_or_none()
    if conflict is None:
        return None

    cand = (
        await db.execute(
            select(MemoryRecord).where(
                MemoryRecord.id == conflict.candidate_memory_id,
                MemoryRecord.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    ex = (
        await db.execute(
            select(MemoryRecord).where(
                MemoryRecord.id == conflict.existing_memory_id,
                MemoryRecord.user_id == user_id,
            )
        )
    ).scalar_one_or_none()

    now = datetime.now(UTC)
    ver: MemoryVersion | None = None
    if resolution == "resolved_keep_existing":
        if cand is not None:
            cand.status = "archived"
            cand.valid_to = now
            ver = await _append_version(
                db, cand.id, user_id, cand.content, cand.content, "conflict_keep_existing", actor="user"
            )
    elif resolution == "resolved_use_new":
        if ex is not None:
            ex.status = "superseded"
            ex.valid_to = now
            await _append_version(
                db, ex.id, user_id, ex.content, ex.content, "superseded_by_conflict_resolution", actor="user"
            )
        if cand is not None:
            cand.status = "active"
            cand.supersedes_id = ex.id if ex else None
            cand.updated_at = now
            ver = await _append_version(
                db,
                cand.id,
                user_id,
                ex.content if ex else None,
                cand.content,
                "conflict_resolved_use_new",
                actor="user",
            )
    elif resolution == "resolved_both_temporal":
        if cand is not None:
            cand.status = "active"
            cand.updated_at = now
            ver = await _append_version(
                db, cand.id, user_id, None, cand.content, "conflict_resolved_both_temporal", actor="user"
            )
    else:
        raise ValueError(
            "resolution must be resolved_keep_existing, resolved_use_new, or resolved_both_temporal"
        )

    conflict.resolution_status = resolution
    conflict.resolution_actor = "user"
    conflict.resolution_note = note
    conflict.resolved_memory_version_id = ver.id if ver else None
    conflict.resolved_at = now
    await db.commit()
    await db.refresh(conflict)
    return conflict


async def get_memory_detail(
    db: AsyncSession,
    user_id: str,
    memory_id: str,
) -> dict[str, object] | None:
    rec = (
        await db.execute(
            select(MemoryRecord).where(MemoryRecord.id == memory_id, MemoryRecord.user_id == user_id)
        )
    ).scalar_one_or_none()
    if rec is None:
        return None
    versions = list(
        (
            await db.execute(
                select(MemoryVersion)
                .where(MemoryVersion.memory_id == rec.id, MemoryVersion.user_id == user_id)
                .order_by(MemoryVersion.version.desc())
            )
        )
        .scalars()
        .all()
    )
    conflicts = list(
        (
            await db.execute(
                select(MemoryConflict).where(
                    MemoryConflict.user_id == user_id,
                    (MemoryConflict.candidate_memory_id == rec.id)
                    | (MemoryConflict.existing_memory_id == rec.id),
                )
            )
        )
        .scalars()
        .all()
    )
    return {"memory": rec, "versions": versions, "conflicts": conflicts}
