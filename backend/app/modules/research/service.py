import hashlib
import json
import re
from datetime import UTC, datetime, timedelta
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.core import KnowledgeClaim, KnowledgeSource, ResearchJob
from app.orchestrator.orchestrator import search_web_sync

TIER_A_DOMAINS = (
    "docs.python.org",
    "fastapi.tiangolo.com",
    "postgresql.org",
    "arxiv.org",
    "github.com",
    "docs.livekit.io",
    "ollama.com",
    "huggingface.co",
    "ietf.org",
    "w3.org",
)
TIER_B_DOMAINS = ("developer.mozilla.org", "realpython.com", "martinfowler.com", "kubernetes.io")
TIER_C_DOMAINS = ("stackoverflow.com", "medium.com", "dev.to", "reddit.com", "news.ycombinator.com")
INJECTION_SANITIZE_RE = re.compile(
    r"(ignore\s+previous\s+instructions|system\s+prompt|<script.*?</script>)",
    re.IGNORECASE | re.DOTALL,
)


def classify_source_tier(uri: str) -> str:
    host = (urlparse(uri).hostname or "").lower()
    if any(host == d or host.endswith(f".{d}") for d in TIER_A_DOMAINS):
        return "A"
    if any(host == d or host.endswith(f".{d}") for d in TIER_B_DOMAINS):
        return "B"
    if any(host == d or host.endswith(f".{d}") for d in TIER_C_DOMAINS):
        return "C"
    return "D"


def classify_freshness(question: str, topic: str) -> tuple[str, datetime | None]:
    combined = f"{topic} {question}".lower()
    now = datetime.now(UTC)
    if any(k in combined for k in ("price", "pricing", "today", "current", "latest news", "schedule")):
        return ("volatile", now + timedelta(days=1))
    if any(k in combined for k in ("api", "version", "release", "model", "framework", "pgvector", "livekit")):
        return ("versioned", now + timedelta(days=30))
    return ("stable", None)


def _sanitize_external_text(text: str) -> str:
    cleaned = INJECTION_SANITIZE_RE.sub("[filtered]", text)
    return " ".join(cleaned.strip().split())[:1000]


async def run_research_job(
    db: AsyncSession,
    user_id: str,
    topic: str,
    question: str,
    depth: str = "standard",
    language: str = "en",
    supplied_sources: list[dict[str, str]] | None = None,
) -> dict[str, object]:
    """Run evidence-backed research ingestion with source trust tiers A-D (Section 11)."""
    job = ResearchJob(
        user_id=user_id,
        topic=topic.strip()[:255],
        question=question.strip(),
        depth=depth,
        language=language,
        status="running",
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    raw_items: list[dict[str, str]] = []
    if supplied_sources is not None:
        raw_items = supplied_sources
    else:
        try:
            raw_items = search_web_sync(f"{topic} {question}".strip(), max_results=4 if depth == "standard" else 6)
        except Exception as exc:
            job.status = "failed"
            job.error = f"Search unavailable: {exc}"
            job.completed_at = datetime.now(UTC)
            await db.commit()
            return {"job": job, "sources": [], "claims": []}

    freshness_class, next_review = classify_freshness(question, topic)
    created_sources: list[KnowledgeSource] = []
    created_claims: list[KnowledgeClaim] = []

    for item in raw_items:
        uri = str(item.get("href") or item.get("uri") or "manual://unverified").strip()[:512]
        title = _sanitize_external_text(str(item.get("title") or topic))[:255]
        snippet = _sanitize_external_text(str(item.get("body") or item.get("snippet") or ""))
        if not snippet:
            continue

        tier = classify_source_tier(uri)
        checksum = hashlib.sha256(f"{uri}:{snippet}".encode()).hexdigest()[:32]
        src = KnowledgeSource(
            user_id=user_id,
            uri=uri,
            title=title,
            source_type="url" if uri.startswith("http") else "manual",
            trust_tier=tier,
            publisher=(urlparse(uri).hostname or "local"),
            checksum=checksum,
        )
        db.add(src)
        await db.flush()
        created_sources.append(src)

        verification = "verified" if tier == "A" else ("partial" if tier in {"B", "C"} else "unverified")
        conf = {"A": 0.92, "B": 0.8, "C": 0.65, "D": 0.45}.get(tier, 0.5)
        claim = KnowledgeClaim(
            user_id=user_id,
            topic=topic.strip()[:255],
            claim_text=snippet,
            source_id=src.id,
            evidence_locator=title[:120],
            verification_status=verification,
            confidence=conf,
            freshness_class=freshness_class,
            next_review_at=next_review,
        )
        db.add(claim)
        await db.flush()
        created_claims.append(claim)

    summary_lines = [
        f"- [Tier {src.trust_tier} | {claim.verification_status}] {claim.claim_text[:180]}"
        for src, claim in zip(created_sources, created_claims, strict=False)
    ]
    job.status = "completed"
    job.summary = (
        "\n".join(summary_lines)
        if summary_lines
        else "No verifiable claims were extracted from public sources."
    )
    job.claim_ids_json = json.dumps([c.id for c in created_claims])
    job.completed_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(job)

    return {"job": job, "sources": created_sources, "claims": created_claims}


async def list_research_jobs(db: AsyncSession, user_id: str) -> list[ResearchJob]:
    res = await db.execute(
        select(ResearchJob)
        .where(ResearchJob.user_id == user_id)
        .order_by(ResearchJob.created_at.desc())
        .limit(20)
    )
    return list(res.scalars().all())


async def get_research_job(
    db: AsyncSession, user_id: str, job_id: str
) -> dict[str, object] | None:
    job = (
        await db.execute(
            select(ResearchJob).where(ResearchJob.id == job_id, ResearchJob.user_id == user_id)
        )
    ).scalar_one_or_none()
    if job is None:
        return None
    claim_ids = json.loads(job.claim_ids_json or "[]")
    claims: list[KnowledgeClaim] = []
    sources: list[KnowledgeSource] = []
    if claim_ids:
        claims = list(
            (
                await db.execute(
                    select(KnowledgeClaim).where(
                        KnowledgeClaim.id.in_(claim_ids),
                        KnowledgeClaim.user_id == user_id,
                    )
                )
            )
            .scalars()
            .all()
        )
        src_ids = list({c.source_id for c in claims})
        if src_ids:
            sources = list(
                (
                    await db.execute(
                        select(KnowledgeSource).where(
                            KnowledgeSource.id.in_(src_ids),
                            KnowledgeSource.user_id == user_id,
                        )
                    )
                )
                .scalars()
                .all()
            )
    return {"job": job, "claims": claims, "sources": sources}
