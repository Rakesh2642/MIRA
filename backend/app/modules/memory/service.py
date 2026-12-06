import json
import logging
import math
import re
from dataclasses import dataclass
from datetime import UTC, datetime

import httpx
from google import genai
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.core import MemoryRecord, Preference
from app.modules.memory.governance import admit_candidate, extract_candidates_from_turn

logger = logging.getLogger(__name__)


@dataclass
class MemoryItem:
    id: str
    content: str
    category: str
    score: float = 1.0
    memory_type: str = "fact"
    status: str = "active"
    confidence: float = 0.9
    sensitivity: str = "personal"
    source_message_id: str | None = None
    valid_from: datetime | None = None


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


class MemoryService:
    """Long-term Personal Memory & Knowledge Management (Module 2).

    Supports persistent PostgreSQL/SQLite memory records, Gemini vector embeddings
    with local lexical similarity fallback, and user edit/delete controls.
    """

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled
        self.settings = get_settings()

    async def _embed_text(self, text: str) -> list[float] | None:
        if self.settings.gemini_configured:
            try:
                client = genai.Client(api_key=self.settings.GEMINI_API_KEY)
                resp = await client.aio.models.embed_content(
                    model=self.settings.GEMINI_EMBEDDING_MODEL,
                    contents=text,
                )
                if resp.embeddings and resp.embeddings[0].values:
                    return list(resp.embeddings[0].values)
            except Exception as exc:
                logger.debug("Gemini embedding failed cleanly; falling back: %s", exc)
        if self.settings.LLM_PROVIDER == "ollama" and self.settings.OLLAMA_EMBEDDING_MODEL:
            try:
                async with httpx.AsyncClient(timeout=httpx.Timeout(4.0, connect=0.3)) as client:
                    resp = await client.post(
                        f"{self.settings.OLLAMA_BASE_URL.rstrip('/')}/api/embeddings",
                        json={
                            "model": self.settings.OLLAMA_EMBEDDING_MODEL,
                            "prompt": text,
                        },
                    )
                    if resp.status_code == 200:
                        emb = resp.json().get("embedding")
                        if isinstance(emb, list) and emb:
                            return [float(v) for v in emb]
            except Exception:
                return None
        return None

    async def save_memory(
        self,
        db: AsyncSession,
        user_id: str,
        content: str,
        category: str = "general",
        source: str = "user",
    ) -> MemoryRecord:
        embedding = await self._embed_text(content)
        record = MemoryRecord(
            user_id=user_id,
            content=content.strip(),
            category=category,
            source=source,
            embedding_json=json.dumps(embedding) if embedding else None,
        )
        db.add(record)
        await db.commit()
        await db.refresh(record)
        return record

    async def list_memories(
        self,
        db: AsyncSession,
        user_id: str,
        category: str | None = None,
        status: str | None = None,
        memory_type: str | None = None,
        limit: int = 50,
    ) -> list[MemoryRecord]:
        stmt = select(MemoryRecord).where(MemoryRecord.user_id == user_id)
        if category:
            stmt = stmt.where(MemoryRecord.category == category)
        if status:
            stmt = stmt.where(MemoryRecord.status == status)
        if memory_type:
            stmt = stmt.where(MemoryRecord.memory_type == memory_type)
        stmt = stmt.order_by(MemoryRecord.updated_at.desc()).limit(limit)
        res = await db.execute(stmt)
        return list(res.scalars().all())

    async def update_memory(
        self,
        db: AsyncSession,
        user_id: str,
        memory_id: str,
        content: str,
        category: str | None = None,
    ) -> MemoryRecord | None:
        res = await db.execute(
            select(MemoryRecord).where(MemoryRecord.id == memory_id, MemoryRecord.user_id == user_id)
        )
        record = res.scalar_one_or_none()
        if record is None:
            return None
        record.content = content.strip()
        if category:
            record.category = category
        embedding = await self._embed_text(record.content)
        record.embedding_json = json.dumps(embedding) if embedding else record.embedding_json
        record.updated_at = datetime.now(UTC)
        await db.commit()
        await db.refresh(record)
        return record

    async def delete_memory(self, db: AsyncSession, user_id: str, memory_id: str) -> bool:
        res = await db.execute(
            select(MemoryRecord).where(MemoryRecord.id == memory_id, MemoryRecord.user_id == user_id)
        )
        record = res.scalar_one_or_none()
        if record is None:
            return False
        await db.delete(record)
        await db.commit()
        return True

    async def retrieve_relevant(
        self,
        db: AsyncSession,
        user_id: str,
        query: str,
        limit: int = 5,
        memory_type: str | None = None,
        include_inactive: bool = False,
    ) -> list[MemoryItem]:
        """Hybrid Lexical + Vector RRF retrieval scoped by ownership, status, and sensitivity."""
        if not self.enabled:
            return []

        stmt = select(MemoryRecord).where(MemoryRecord.user_id == user_id)
        if not include_inactive:
            stmt = stmt.where(MemoryRecord.status == "active")
            stmt = stmt.where(MemoryRecord.sensitivity != "restricted")
        if memory_type:
            stmt = stmt.where(MemoryRecord.memory_type == memory_type)
        stmt = stmt.order_by(MemoryRecord.updated_at.desc()).limit(150)

        records = list((await db.execute(stmt)).scalars().all())
        if not records:
            return []

        query_emb = await self._embed_text(query)
        query_tokens = _tokenize(query)
        lowered_query = query.strip().lower()

        lex_ranked: list[tuple[str, float]] = []
        vec_ranked: list[tuple[str, float]] = []
        by_id = {r.id: r for r in records}

        for rec in records:
            rec_tokens = _tokenize(rec.content)
            lex_score = 0.0
            if query_tokens and rec_tokens:
                overlap = len(query_tokens & rec_tokens)
                lex_score = overlap / math.sqrt(len(query_tokens) * len(rec_tokens))
            if lowered_query and lowered_query in rec.content.lower():
                lex_score = max(lex_score, 0.75)
            if lex_score > 0.05:
                lex_ranked.append((rec.id, lex_score))

            if query_emb and rec.embedding_json:
                try:
                    rec_emb = json.loads(rec.embedding_json)
                    vscore = _cosine_similarity(query_emb, rec_emb)
                    if vscore > 0.2:
                        vec_ranked.append((rec.id, vscore))
                except ValueError:
                    pass

        lex_ranked.sort(key=lambda pair: pair[1], reverse=True)
        vec_ranked.sort(key=lambda pair: pair[1], reverse=True)

        # Reciprocal Rank Fusion (Section 10.3) + importance/confidence metadata boost
        rrf_scores: dict[str, float] = {}
        for rank, (mid, _) in enumerate(lex_ranked, start=1):
            rrf_scores[mid] = rrf_scores.get(mid, 0.0) + 1.0 / (60.0 + rank)
        for rank, (mid, _) in enumerate(vec_ranked, start=1):
            rrf_scores[mid] = rrf_scores.get(mid, 0.0) + 1.0 / (60.0 + rank)

        scored: list[MemoryItem] = []
        for mid, base_rrf in rrf_scores.items():
            rec = by_id[mid]
            boost = 1.0 + (rec.importance / 400.0) + (rec.confidence * 0.1)
            scored.append(
                MemoryItem(
                    id=rec.id,
                    content=rec.content,
                    category=rec.category,
                    score=round(base_rrf * boost * 30.0, 4),
                    memory_type=rec.memory_type,
                    status=rec.status,
                    confidence=rec.confidence,
                    sensitivity=rec.sensitivity,
                    source_message_id=rec.source_message_id,
                    valid_from=rec.valid_from,
                )
            )

        scored.sort(key=lambda item: item.score, reverse=True)
        return scored[:limit]

    async def maybe_remember(
        self,
        db: AsyncSession,
        user_id: str,
        text: str,
        source_message_id: str | None = None,
    ) -> MemoryRecord | None:
        """Route message through extraction + 8-gate admission pipeline cleanly."""
        candidates = extract_candidates_from_turn(text, source_message_id=source_message_id)
        if not candidates:
            return None
        last_rec: MemoryRecord | None = None
        for cand in candidates:
            embedding = await self._embed_text(cand.value)
            outcome = await admit_candidate(db, user_id=user_id, candidate=cand, embedding=embedding)
            mid = outcome.get("memory_id")
            if isinstance(mid, str):
                last_rec = (
                    await db.execute(select(MemoryRecord).where(MemoryRecord.id == mid))
                ).scalar_one_or_none()
        return last_rec


async def set_preference(db: AsyncSession, user_id: str, key: str, value: str) -> Preference:
    res = await db.execute(
        select(Preference).where(Preference.user_id == user_id, Preference.key == key)
    )
    pref = res.scalar_one_or_none()
    if pref is None:
        pref = Preference(user_id=user_id, key=key, value=value)
        db.add(pref)
    else:
        pref.value = value
        pref.updated_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(pref)
    return pref


async def list_preferences(db: AsyncSession, user_id: str) -> list[Preference]:
    res = await db.execute(select(Preference).where(Preference.user_id == user_id))
    return list(res.scalars().all())
