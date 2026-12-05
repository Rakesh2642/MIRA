import json
import logging
from io import BytesIO

import docx
import pymupdf
from google import genai
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.models.core import Document, Meeting, MeetingActionItem

logger = logging.getLogger(__name__)


def extract_text_from_bytes(filename: str, raw_bytes: bytes) -> str:
    lower = filename.lower()
    if lower.endswith(".pdf"):
        with pymupdf.open(stream=raw_bytes, filetype="pdf") as pdf_doc:
            return "\n".join(page.get_text("text") for page in pdf_doc).strip()
    if lower.endswith(".docx"):
        word_doc = docx.Document(BytesIO(raw_bytes))
        return "\n".join(p.text for p in word_doc.paragraphs if p.text.strip()).strip()
    return raw_bytes.decode("utf-8", errors="replace").strip()


async def _summarize_text(text: str, kind: str = "document") -> str:
    if not text.strip():
        return "No readable text found."
    settings = get_settings()
    if settings.gemini_configured:
        try:
            client = genai.Client(api_key=settings.GEMINI_API_KEY)
            resp = await client.aio.models.generate_content(
                model=settings.GEMINI_TEXT_MODEL,
                contents=f"Summarize this {kind} concisely in 3-5 bullet points:\n\n{text[:12000]}",
            )
            if resp.text:
                return resp.text.strip()
        except Exception as exc:
            logger.warning("Gemini document summarization failed, using fallback: %s", exc)

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    preview = " ".join(lines[:4])
    return preview[:450] + ("..." if len(preview) > 450 else "")


async def process_document_upload(
    db: AsyncSession,
    user_id: str,
    filename: str,
    content_type: str,
    raw_bytes: bytes,
) -> Document:
    extracted = extract_text_from_bytes(filename, raw_bytes)
    summary = await _summarize_text(extracted, kind="document")
    doc = Document(
        user_id=user_id,
        filename=filename,
        content_type=content_type or "text/plain",
        extracted_text=extracted,
        summary=summary,
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)
    return doc


async def list_documents(db: AsyncSession, user_id: str) -> list[Document]:
    res = await db.execute(
        select(Document).where(Document.user_id == user_id).order_by(Document.created_at.desc())
    )
    return list(res.scalars().all())


async def search_documents(db: AsyncSession, user_id: str, query: str) -> list[Document]:
    docs = await list_documents(db, user_id)
    q = query.strip().lower()
    if not q:
        return docs
    return [
        d
        for d in docs
        if q in d.filename.lower()
        or q in d.extracted_text.lower()
        or (d.summary and q in d.summary.lower())
    ]


async def _extract_meeting_intelligence(transcript: str) -> tuple[str, str, list[str]]:
    settings = get_settings()
    if settings.gemini_configured:
        try:
            client = genai.Client(api_key=settings.GEMINI_API_KEY)
            prompt = (
                "Analyze this meeting transcript and return ONLY JSON with keys: "
                "'summary' (string), 'decisions' (string), 'action_items' (array of strings).\n\n"
                f"{transcript[:12000]}"
            )
            resp = await client.aio.models.generate_content(
                model=settings.GEMINI_TEXT_MODEL,
                contents=prompt,
            )
            raw = (resp.text or "").strip().strip("`")
            if raw.startswith("json"):
                raw = raw[4:].strip()
            data = json.loads(raw)
            return (
                str(data.get("summary", "")),
                str(data.get("decisions", "")),
                [str(x) for x in data.get("action_items", []) if str(x).strip()],
            )
        except Exception as exc:
            logger.warning("Gemini meeting extraction failed, using fallback: %s", exc)

    summary = await _summarize_text(transcript, kind="meeting")
    decisions: list[str] = []
    actions: list[str] = []
    for line in transcript.splitlines():
        stripped = line.strip()
        low = stripped.lower()
        if any(k in low for k in ("decided", "decision:", "agreed")):
            decisions.append(stripped)
        if any(k in low for k in ("action:", "todo:", "follow up", "will ", "need to")):
            actions.append(stripped)

    if not actions and transcript.strip():
        actions.append("Review meeting summary and assign next steps.")
    return summary, "\n".join(decisions) or "No explicit decisions detected.", actions


async def create_meeting_record(
    db: AsyncSession,
    user_id: str,
    title: str,
    transcript: str,
) -> Meeting:
    summary, decisions, action_items = await _extract_meeting_intelligence(transcript)
    meeting = Meeting(
        user_id=user_id,
        title=title.strip(),
        transcript=transcript.strip(),
        summary=summary,
        decisions=decisions,
    )
    db.add(meeting)
    await db.flush()

    for item in action_items:
        db.add(MeetingActionItem(meeting_id=meeting.id, description=item))

    await db.commit()
    return await get_meeting(db, user_id, meeting.id)  # type: ignore[return-value]


async def get_meeting(db: AsyncSession, user_id: str, meeting_id: str) -> Meeting | None:
    stmt = (
        select(Meeting)
        .where(Meeting.id == meeting_id, Meeting.user_id == user_id)
        .options(selectinload(Meeting.action_items))
        .execution_options(populate_existing=True)
    )
    res = await db.execute(stmt)
    return res.scalar_one_or_none()


async def list_meetings(db: AsyncSession, user_id: str) -> list[Meeting]:
    stmt = (
        select(Meeting)
        .where(Meeting.user_id == user_id)
        .options(selectinload(Meeting.action_items))
        .order_by(Meeting.created_at.desc())
    )
    res = await db.execute(stmt)
    return list(res.scalars().all())


async def toggle_action_item(
    db: AsyncSession,
    user_id: str,
    meeting_id: str,
    item_id: str,
) -> Meeting | None:
    meeting = await get_meeting(db, user_id, meeting_id)
    if meeting is None:
        return None
    item = next((i for i in meeting.action_items if i.id == item_id), None)
    if item is None:
        return None
    item.completed = not item.completed
    await db.commit()
    return await get_meeting(db, user_id, meeting_id)
