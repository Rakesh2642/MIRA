import json
import logging

from google import genai
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.models.core import Interview, InterviewAnswer, InterviewQuestion

logger = logging.getLogger(__name__)

FALLBACK_BANKS: dict[str, list[tuple[str, str]]] = {
    "databricks": [
        (
            "Explain how Databricks Unity Catalog enforces fine-grained access control and data lineage.",
            "Catalog/Schema/Table three-level namespace, RBAC grants, row/column masking, automated lineage.",
        ),
        (
            "What is the difference between Delta Lake OPTIMIZE, Z-ORDER, and Liquid Clustering?",
            "Small-file compaction, multi-dimensional data skipping, adaptive clustering without full rewrites.",
        ),
        (
            "How do you handle slowly changing dimensions (SCD Type 2) efficiently in Delta Lake?",
            "MERGE INTO with hash comparisons, effective start/end timestamps, active flags.",
        ),
    ],
    "python": [
        (
            "Explain Python's asyncio event loop and when to choose asyncio over multiprocessing.",
            "I/O-bound concurrency vs CPU-bound parallelism, GIL considerations, coroutines.",
        ),
        (
            "How do descriptors, properties, and dataclasses interact in modern Python 3.12?",
            "Attribute access protocol, validation, slots, frozen dataclasses.",
        ),
        (
            "How would you design a memory-efficient streaming pipeline for multi-gigabyte files in Python?",
            "Generators, iterators, chunked reading, lazy evaluation.",
        ),
    ],
}


async def _generate_questions_with_gemini(
    topic: str, difficulty: str, count: int
) -> list[tuple[str, str]]:
    settings = get_settings()
    if not settings.gemini_configured:
        return []
    try:
        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        prompt = (
            f"Generate {count} technical interview questions on '{topic}' at '{difficulty}' difficulty. "
            "Return ONLY a JSON array of objects with keys 'question' and 'focus'."
        )
        resp = await client.aio.models.generate_content(
            model=settings.GEMINI_TEXT_MODEL,
            contents=prompt,
        )
        text = (resp.text or "").strip().strip("`")
        if text.startswith("json"):
            text = text[4:].strip()
        parsed = json.loads(text)
        return [(item["question"], item.get("focus", "")) for item in parsed[:count]]
    except Exception:
        return []


async def start_interview(
    db: AsyncSession,
    user_id: str,
    topic: str,
    difficulty: str = "intermediate",
    num_questions: int = 3,
) -> Interview:
    count = max(1, min(num_questions, 10))
    interview = Interview(
        user_id=user_id,
        topic=topic.strip(),
        difficulty=difficulty,
        status="in_progress",
    )
    db.add(interview)
    await db.flush()

    generated = await _generate_questions_with_gemini(topic, difficulty, count)
    if not generated:
        key = next((k for k in FALLBACK_BANKS if k in topic.lower()), None)
        bank = FALLBACK_BANKS.get(key or "", [])
        generated = list(bank)
        while len(generated) < count:
            idx = len(generated) + 1
            generated.append(
                (
                    f"[{difficulty.title()}] Explain a core architectural trade-off or best practice in {topic} (Question {idx}).",
                    f"Depth of reasoning, concrete trade-offs, and practical {topic} examples.",
                )
            )
        generated = generated[:count]

    for idx, (q_text, focus) in enumerate(generated, start=1):
        db.add(
            InterviewQuestion(
                interview_id=interview.id,
                order_index=idx,
                question_text=q_text,
                expected_focus=focus,
            )
        )

    await db.commit()
    return await get_interview(db, user_id, interview.id)  # type: ignore[return-value]


async def get_interview(db: AsyncSession, user_id: str, interview_id: str) -> Interview | None:
    stmt = (
        select(Interview)
        .where(Interview.id == interview_id, Interview.user_id == user_id)
        .options(selectinload(Interview.questions).selectinload(InterviewQuestion.answer))
        .execution_options(populate_existing=True)
    )
    res = await db.execute(stmt)
    return res.scalar_one_or_none()


async def list_interviews(db: AsyncSession, user_id: str, limit: int = 20) -> list[Interview]:
    stmt = (
        select(Interview)
        .where(Interview.user_id == user_id)
        .options(selectinload(Interview.questions).selectinload(InterviewQuestion.answer))
        .order_by(Interview.created_at.desc())
        .limit(limit)
    )
    res = await db.execute(stmt)
    return list(res.scalars().all())


async def submit_answer(
    db: AsyncSession,
    user_id: str,
    interview_id: str,
    question_id: str,
    user_answer: str,
) -> Interview | None:
    interview = await get_interview(db, user_id, interview_id)
    if interview is None:
        return None

    question = next((q for q in interview.questions if q.id == question_id), None)
    if question is None:
        return None

    score, evaluation, strengths, improvements = await _evaluate_answer(
        topic=interview.topic,
        difficulty=interview.difficulty,
        question=question.question_text,
        expected_focus=question.expected_focus or "",
        user_answer=user_answer,
    )

    if question.answer is None:
        ans = InterviewAnswer(
            question_id=question.id,
            user_answer=user_answer,
            score=score,
            evaluation=evaluation,
            strengths=strengths,
            improvements=improvements,
        )
        db.add(ans)
    else:
        question.answer.user_answer = user_answer
        question.answer.score = score
        question.answer.evaluation = evaluation
        question.answer.strengths = strengths
        question.answer.improvements = improvements

    await db.commit()
    db.expire_all()
    refreshed = await get_interview(db, user_id, interview_id)
    if refreshed is not None:
        answered = [q.answer for q in refreshed.questions if q.answer is not None]
        if answered:
            refreshed.overall_score = round(sum(a.score for a in answered) / len(answered), 2)
        if len(answered) == len(refreshed.questions):
            refreshed.status = "completed"
            refreshed.feedback_summary = (
                f"Completed {len(answered)} questions on {refreshed.topic} "
                f"with average score {refreshed.overall_score}/10."
            )
        await db.commit()
    return await get_interview(db, user_id, interview_id)


async def _evaluate_answer(
    topic: str,
    difficulty: str,
    question: str,
    expected_focus: str,
    user_answer: str,
) -> tuple[float, str, str, str]:
    settings = get_settings()
    if settings.gemini_configured:
        try:
            client = genai.Client(api_key=settings.GEMINI_API_KEY)
            prompt = (
                f"Evaluate this {difficulty} {topic} interview answer.\n"
                f"Question: {question}\nExpected focus: {expected_focus}\nAnswer: {user_answer}\n"
                "Return ONLY JSON with keys: score (0-10 float), evaluation, strengths, improvements."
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
                float(data.get("score", 7.0)),
                str(data.get("evaluation", "Solid response.")),
                str(data.get("strengths", "Clear explanation.")),
                str(data.get("improvements", "Add concrete production examples.")),
            )
        except Exception as exc:
            logger.warning("Gemini interview evaluation failed, using fallback: %s", exc)

    words = len(user_answer.split())
    score = min(9.5, round(4.0 + min(words, 60) / 12.0, 1))
    strengths = "Structured explanation addressing the core prompt." if words >= 12 else "Concise attempt."
    improvements = (
        f"Expand on concrete {topic} trade-offs and edge cases ({expected_focus})."
        if expected_focus
        else "Include specific metrics or real-world examples."
    )
    evaluation = f"Evaluated response ({words} words) for {difficulty} {topic}."
    return score, evaluation, strengths, improvements
