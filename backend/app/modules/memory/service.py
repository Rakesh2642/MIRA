import json
import math
import re
from dataclasses import dataclass
from datetime import UTC, datetime

from google import genai
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.core import MemoryRecord, Preference


@dataclass
class MemoryItem:
    id: str
    content: str
    category: str
    score: float = 1.0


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
        if not self.settings.gemini_configured:
            return None
        try:
            client = genai.Client(api_key=self.settings.GEMINI_API_KEY)
            resp = await client.aio.models.embed_content(
                model=self.settings.GEMINI_EMBEDDING_MODEL,
                contents=text,
            )
            if resp.embeddings and resp.embeddings[0].values:
                return list(resp.embeddings[0].values)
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
        limit: int = 50,
    ) -> list[MemoryRecord]:
        stmt = select(MemoryRecord).where(MemoryRecord.user_id == user_id)
        if category:
            stmt = stmt.where(MemoryRecord.category == category)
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
    ) -> list[MemoryItem]:
        if not self.enabled:
            return []

        records = await self.list_memories(db, user_id=user_id, limit=100)
        if not records:
            return []

        query_emb = await self._embed_text(query)
        query_tokens = _tokenize(query)
        scored: list[MemoryItem] = []

        for rec in records:
            score = 0.0
            if query_emb and rec.embedding_json:
                try:
                    rec_emb = json.loads(rec.embedding_json)
                    score = _cosine_similarity(query_emb, rec_emb)
                except ValueError:
                    score = 0.0
            else:
                rec_tokens = _tokenize(rec.content)
                if query_tokens and rec_tokens:
                    overlap = len(query_tokens & rec_tokens)
                    score = overlap / math.sqrt(len(query_tokens) * len(rec_tokens))

            if score > 0.05 or query.strip().lower() in rec.content.lower():
                scored.append(
                    MemoryItem(
                        id=rec.id,
                        content=rec.content,
                        category=rec.category,
                        score=round(max(score, 0.25), 4),
                    )
                )

        scored.sort(key=lambda item: item.score, reverse=True)
        return scored[:limit]

    async def maybe_remember(
        self,
        db: AsyncSession,
        user_id: str,
        text: str,
    ) -> MemoryRecord | None:
        """Selectively save durable facts when user explicitly signals intent."""
        lowered = text.lower()
        triggers = ("remember that", "remember this", "my preference", "note that", "i am working on")
        if any(t in lowered for t in triggers):
            return await self.save_memory(db, user_id=user_id, content=text, source="orchestrator")
        return None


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
