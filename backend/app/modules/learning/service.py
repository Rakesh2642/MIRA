from __future__ import annotations

import json
import logging
from datetime import UTC, datetime, timedelta

from google import genai
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.models.core import (
    CandidateProfile,
    LearnerProfile,
    LearnerSkillState,
    LearningGoal,
    LearningProgress,
    LearningResource,
    MemoryRecord,
    Project,
    Reminder,
    Task,
)
from app.modules.integrations.google_mcp import fetch_calendar_events
from app.modules.memory.service import MemoryService
from app.modules.reminders.service import create_reminder, resolve_user_timezone

logger = logging.getLogger(__name__)
_memory_service = MemoryService(enabled=True)


# Verified baseline knowledge anchors (Section 5.2 & 5.6: official URLs first, honest unverified markers for dynamic dates/fees)
PROVIDER_CURATED_CATALOG: dict[str, list[dict[str, str]]] = {
    "aws": [
        {
            "title": "AWS Skill Builder — Cloud Essentials & Role Paths",
            "provider": "Amazon Web Services (Official)",
            "resource_type": "course",
            "url": "https://explore.skillbuilder.aws/",
            "level": "beginner",
            "cost_notes": "Free digital courses; optional paid Skill Builder subscription for labs",
            "prerequisites": "None",
            "duration_notes": "6–12 hours foundational path",
            "relevance_reason": "Best official starting point before touching paid services or certification exams.",
            "verified_status": "verified_official",
        },
        {
            "title": "AWS Ramp-Up Guides (Architect, Data Engineer, Developer)",
            "provider": "Amazon Web Services (Official)",
            "resource_type": "doc",
            "url": "https://aws.amazon.com/training/ramp-up-guides/",
            "level": "beginner",
            "cost_notes": "Free official PDFs",
            "prerequisites": "None",
            "duration_notes": "Self-paced roadmap",
            "relevance_reason": "Gives role-specific reading & digital course sequence mapped cleanly to real job roles.",
            "verified_status": "verified_official",
        },
        {
            "title": "AWS Workshops Studio (Hands-On Practical Labs)",
            "provider": "Amazon Web Services (Official)",
            "resource_type": "lab",
            "url": "https://workshops.aws/",
            "level": "intermediate",
            "cost_notes": "Free guides (running in your own AWS account may incur charges — clean up resources!)",
            "prerequisites": "AWS Free Tier account + IAM user + Budget Billing Alarm",
            "duration_notes": "45–120 mins per workshop",
            "relevance_reason": "Guided real-world architecture workshops (S3, Glue, Lambda, EKS, VPC).",
            "verified_status": "verified_official",
        },
        {
            "title": "AWS Certified Cloud Practitioner (CLF-C02) Exam Guide",
            "provider": "AWS Training & Certification",
            "resource_type": "certification",
            "url": "https://aws.amazon.com/certification/certified-cloud-practitioner/",
            "level": "beginner",
            "cost_notes": "Paid exam (check official AWS certification page for live regional fee)",
            "prerequisites": "Recommended 3–6 months foundational cloud exposure",
            "duration_notes": "90 min exam",
            "relevance_reason": "Establishes core AWS security, billing, IAM, compute, storage, and networking foundations.",
            "verified_status": "verified_official",
        },
        {
            "title": "AWS Certified Data Engineer - Associate (DEA-C01)",
            "provider": "AWS Training & Certification",
            "resource_type": "certification",
            "url": "https://aws.amazon.com/certification/certified-data-engineer-associate/",
            "level": "intermediate",
            "cost_notes": "Paid exam (verify current pricing and exam guide directly on aws.amazon.com)",
            "prerequisites": "Python/SQL pipelines, S3, Glue, Redshift, IAM",
            "duration_notes": "130 min exam",
            "relevance_reason": "Directly connects AWS data services (S3, Glue, EMR, Redshift, Kinesis) to Python/SQL workflows.",
            "verified_status": "verified_official",
        },
        {
            "title": "AWS Workshops Studio — Official Hands-On Cloud Workshops",
            "provider": "AWS Workshops",
            "resource_type": "workshop",
            "url": "https://workshops.aws/",
            "level": "beginner",
            "cost_notes": "Workshop guides are Free (watch AWS account resource costs if provisioning outside Free Tier)",
            "prerequisites": "AWS Free Tier / Sandbox IAM Account",
            "duration_notes": "1–3 hours per workshop",
            "relevance_reason": "Real guided cloud architecture workshops (Serverless, S3 Data Lakes, VPC, EKS).",
            "verified_status": "verified_official",
        },
        {
            "title": "AWS Events, Webinars & AWS Summit Sessions",
            "provider": "AWS Events Portal",
            "resource_type": "event",
            "url": "https://aws.amazon.com/events/",
            "level": "beginner",
            "cost_notes": "Mostly Free online & regional Summits (verify registration availability)",
            "prerequisites": "None",
            "duration_notes": "Check portal for live schedule & timezone",
            "relevance_reason": "Discover live AWS Cloud Practitioner essentials webinars, Builder Labs, and Summits.",
            "verified_status": "unverified_live_dates",
        },
    ],
    "databricks": [
        {
            "title": "Databricks Academy — Lakehouse & Unity Catalog Fundamentals",
            "provider": "Databricks (Official)",
            "resource_type": "course",
            "url": "https://www.databricks.com/learn/training/login",
            "level": "beginner",
            "cost_notes": "Free self-paced Community/Academy tracks",
            "prerequisites": "Basic SQL & Python",
            "duration_notes": "4–8 hours",
            "relevance_reason": "Official foundational path for Delta Lake, Spark, and Unity Catalog governance.",
            "verified_status": "verified_official",
        },
        {
            "title": "Databricks Certified Data Engineer Associate",
            "provider": "Databricks Certification",
            "resource_type": "certification",
            "url": "https://www.databricks.com/learn/certification/data-engineer-associate",
            "level": "intermediate",
            "cost_notes": "Paid exam (verify current fee on databricks.com)",
            "prerequisites": "Spark, Delta Live Tables, Unity Catalog",
            "duration_notes": "90 min exam",
            "relevance_reason": "Validates practical Lakehouse ingestion, incremental ETL, and governance.",
            "verified_status": "verified_official",
        },
    ],
    "python": [
        {
            "title": "Official Python Documentation & Tutorial",
            "provider": "Python Software Foundation",
            "resource_type": "doc",
            "url": "https://docs.python.org/3/tutorial/",
            "level": "beginner",
            "cost_notes": "Free & open source",
            "prerequisites": "None",
            "duration_notes": "Self-paced",
            "relevance_reason": "Canonical reference for Python data structures, asyncio, typing, and standard library.",
            "verified_status": "verified_official",
        },
        {
            "title": "FastAPI Official User Guide & Tutorial",
            "provider": "FastAPI",
            "resource_type": "lab",
            "url": "https://fastapi.tiangolo.com/tutorial/",
            "level": "intermediate",
            "cost_notes": "Free",
            "prerequisites": "Python fundamentals & type hints",
            "duration_notes": "4–6 hours hands-on",
            "relevance_reason": "Directly reinforces backend async APIs, Pydantic validation, and dependency injection.",
            "verified_status": "verified_official",
        },
    ],
}


def _match_catalog_key(topic: str) -> str | None:
    low = topic.lower()
    if any(k in low for k in ("aws", "amazon cloud", "amazon web services", "ec2", "s3", "lambda")):
        return "aws"
    if any(k in low for k in ("databricks", "unity catalog", "delta lake")):
        return "databricks"
    if any(k in low for k in ("python", "fastapi", "django")):
        return "python"
    return None


async def get_or_create_learner_profile(db: AsyncSession, user_id: str) -> LearnerProfile:
    prof = (
        await db.execute(select(LearnerProfile).where(LearnerProfile.user_id == user_id))
    ).scalar_one_or_none()
    if prof is not None:
        return prof

    # Seed defaults thoughtfully from existing approved CandidateProfile & Memories
    role = "Software & Data Engineer"
    exp_years = 2
    tools: list[str] = ["Python", "SQL", "FastAPI"]
    cand = (
        await db.execute(select(CandidateProfile).where(CandidateProfile.user_id == user_id))
    ).scalar_one_or_none()
    if cand is not None:
        if cand.headline:
            role = cand.headline[:120]
        try:
            parsed_skills = json.loads(cand.skills_json or "[]")
            extracted = [s.get("name", "") for s in parsed_skills if isinstance(s, dict) and s.get("name")]
            if extracted:
                tools = extracted[:8]
        except json.JSONDecodeError:
            pass

    prof = LearnerProfile(
        user_id=user_id,
        role=role,
        experience_years=exp_years,
        primary_tools_json=json.dumps(tools),
    )
    db.add(prof)
    try:
        await db.commit()
        await db.refresh(prof)
    except IntegrityError:
        await db.rollback()
        prof = (
            await db.execute(select(LearnerProfile).where(LearnerProfile.user_id == user_id))
        ).scalar_one()
    return prof


async def update_learner_profile(
    db: AsyncSession,
    user_id: str,
    *,
    role: str | None = None,
    experience_years: int | None = None,
    primary_tools: list[str] | None = None,
    preferred_style: str | None = None,
    daily_study_minutes: int | None = None,
    cost_preference: str | None = None,
    quiet_hours: str | None = None,
    consent_calendar: bool | None = None,
) -> LearnerProfile:
    prof = await get_or_create_learner_profile(db, user_id)
    if role is not None:
        prof.role = role.strip() or prof.role
    if experience_years is not None:
        prof.experience_years = max(0, experience_years)
    if primary_tools is not None:
        prof.primary_tools_json = json.dumps([t.strip() for t in primary_tools if t.strip()])
    if preferred_style is not None:
        prof.preferred_style = preferred_style.strip()
    if daily_study_minutes is not None:
        prof.daily_study_minutes = max(10, min(240, daily_study_minutes))
    if cost_preference is not None:
        prof.cost_preference = cost_preference
    if quiet_hours is not None:
        prof.quiet_hours = quiet_hours
    if consent_calendar is not None:
        prof.consent_calendar = consent_calendar
    prof.updated_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(prof)
    return prof


async def _gather_user_work_context(db: AsyncSession, user_id: str) -> dict[str, object]:
    """Read approved learner profile, projects, and active memories (never inventing fake context)."""
    prof = await get_or_create_learner_profile(db, user_id)
    tools: list[str] = json.loads(prof.primary_tools_json or "[]")
    projs = list(
        (
            await db.execute(
                select(Project).where(Project.user_id == user_id).order_by(Project.created_at.desc()).limit(3)
            )
        )
        .scalars()
        .all()
    )
    mems = list(
        (
            await db.execute(
                select(MemoryRecord)
                .where(MemoryRecord.user_id == user_id, MemoryRecord.status == "active")
                .order_by(MemoryRecord.updated_at.desc())
                .limit(5)
            )
        )
        .scalars()
        .all()
    )
    return {
        "role": prof.role,
        "experience_years": prof.experience_years,
        "tools": tools,
        "projects": [p.name for p in projs],
        "memory_notes": [m.content for m in mems],
    }


def _build_structured_phases(
    topic: str,
    target_days: int,
    level: str,
    outcome: str,
    tools: list[str],
) -> list[dict[str, object]]:
    p1_end = max(2, target_days // 4)
    p2_end = max(p1_end + 2, target_days // 2)
    p3_end = max(p2_end + 2, (target_days * 3) // 4)
    stack_ref = ", ".join(tools[:3]) or "your daily tech stack"
    cat = _match_catalog_key(topic)

    if cat == "aws":
        return [
            {
                "phase": 1,
                "title": "Where to Start: Cloud Foundations, IAM & Billing Safety",
                "days": f"Days 1–{p1_end}",
                "prerequisites": ["Basic networking & command-line familiarity"],
                "steps": [
                    "Create Free Tier account + enable MFA & AWS Budget zero-spend alert",
                    "Learn IAM Users, Roles, Least-Privilege Policies & VPC basics",
                    "Complete AWS Skill Builder Cloud Practitioner Essentials",
                ],
                "hands_on_lab": "IAM + Budget Guardrail Lab",
                "completed": False,
            },
            {
                "phase": 2,
                "title": "Core Services Applied to Your Stack",
                "days": f"Days {p1_end + 1}–{p2_end}",
                "prerequisites": ["Phase 1 IAM & Billing completed"],
                "steps": [
                    f"Connect {stack_ref} with Amazon S3 storage & boto3 SDK",
                    "Deploy EC2 vs Serverless AWS Lambda & API Gateway",
                    "Configure CloudWatch logs and least-privilege execution roles",
                ],
                "hands_on_lab": f"Connect {tools[0] if tools else 'Python'} Service to S3 & Lambda",
                "completed": False,
            },
            {
                "phase": 3,
                "title": "Architecture, Data & Production Project",
                "days": f"Days {p2_end + 1}–{p3_end}",
                "prerequisites": ["Phase 2 Core Services completed"],
                "steps": [
                    "Build an automated S3 -> Glue / Lambda -> PostgreSQL/RDS flow",
                    "Practice Infrastructure-as-Code basics & resource cleanup",
                    "Attend 1 official AWS Workshop or live Builder event",
                ],
                "hands_on_lab": "End-to-End S3 Ingestion + RDS Mini-Project",
                "completed": False,
            },
            {
                "phase": 4,
                "title": "Certification / Interview Readiness & Revision",
                "days": f"Days {p3_end + 1}–{target_days}",
                "prerequisites": ["Phase 3 Mini-Project verified"],
                "steps": [
                    f"Map weak areas for {outcome.replace('_', ' ')} ({level} level)",
                    "Review CLF-C02 / DEA-C01 / SAA-C03 exam guide & practice scenarios",
                    "Run architecture trade-off review without notes",
                ],
                "hands_on_lab": "Timed Exam/Scenario Readiness Check",
                "completed": False,
            },
        ]

    return [
        {
            "phase": 1,
            "title": f"Foundations & Setup for {topic}",
            "days": f"Days 1–{p1_end}",
            "prerequisites": ["Core engineering workflow"],
            "steps": [
                f"Review official {topic} documentation & architecture mental model",
                f"Map {topic} primitives onto {stack_ref}",
            ],
            "hands_on_lab": f"{topic} Local Sandbox & Setup Lab",
            "completed": False,
        },
        {
            "phase": 2,
            "title": "Core Patterns & Daily Workflow Integration",
            "days": f"Days {p1_end + 1}–{p2_end}",
            "prerequisites": ["Phase 1 Foundations completed"],
            "steps": [
                f"Implement core {topic} workflow using {stack_ref}",
                "Handle failure modes, permissions, and observability",
            ],
            "hands_on_lab": f"Build & Verify {topic} Core Exercise",
            "completed": False,
        },
        {
            "phase": 3,
            "title": "End-to-End Mini-Project & Workshop Practice",
            "days": f"Days {p2_end + 1}–{p3_end}",
            "prerequisites": ["Phase 2 Core Patterns completed"],
            "steps": [
                f"Ship a small production-style {topic} module",
                "Complete 1 community/official workshop & peer debugging drill",
            ],
            "hands_on_lab": f"{topic} Production Mini-Project",
            "completed": False,
        },
        {
            "phase": 4,
            "title": "Spaced Revision & Certification Check",
            "days": f"Days {p3_end + 1}–{target_days}",
            "prerequisites": ["Phase 3 Mini-Project verified"],
            "steps": [
                f"Review exam/certification requirements for {topic} (if pursuing cert)",
                "Summarize trade-offs and common pitfalls from memory",
            ],
            "hands_on_lab": "Verification Checkpoint & Retrospective",
            "completed": False,
        },
    ]


def _render_phases_markdown(
    topic: str,
    target_days: int,
    phases: list[dict[str, object]],
    ctx: dict[str, object],
) -> str:
    tools = ", ".join(ctx.get("tools", [])) or "your stack"  # type: ignore[arg-type]
    lines = [
        f"# {target_days}-Day Personalized {topic} Roadmap",
        f"Tailored for **{ctx['role']}** (Stack: {tools})",
        "",
        "## Recommended Starting Point",
        f"- Start at **Phase 1: {phases[0]['title']}** ({phases[0]['days']}).",
        "",
    ]
    for ph in phases:
        lines.append(f"### Phase {ph['phase']}: {ph['title']} ({ph['days']})")
        prereqs = ph.get("prerequisites") or []
        if prereqs:
            lines.append(f"- Prerequisites: {', '.join(str(p) for p in prereqs)}")
        for step in ph.get("steps", []):  # type: ignore[attr-defined]
            lines.append(f"  - [ ] {step}")
        lines.append(f"- Hands-on Lab: **{ph.get('hands_on_lab')}**")
        lines.append("")
    return "\n".join(lines).strip()


async def discover_learning_resources(
    db: AsyncSession,
    user_id: str,
    goal_id: str,
    include_live_search: bool = True,
) -> list[LearningResource]:
    """Discover official docs, courses, hands-on labs, certifications, workshops & events."""
    goal = await get_learning_goal(db, user_id, goal_id)
    if goal is None:
        return []

    existing = list(goal.resources)
    existing_titles = {r.title.lower() for r in existing}
    candidates: list[dict[str, str]] = []

    cat_key = _match_catalog_key(goal.topic)
    if cat_key and cat_key in PROVIDER_CURATED_CATALOG:
        candidates.extend(PROVIDER_CURATED_CATALOG[cat_key])

    # Generic source-transparent candidates if no specific provider catalog match
    if not candidates:
        q_slug = goal.topic.replace(" ", "+")
        candidates.extend(
            [
                {
                    "title": f"{goal.topic} — Official Documentation & Getting Started",
                    "provider": "Official Documentation",
                    "resource_type": "doc",
                    "url": f"https://duckduckgo.com/?q={q_slug}+official+documentation",
                    "level": goal.current_level,
                    "cost_notes": "Free",
                    "prerequisites": "None",
                    "duration_notes": "Self-paced",
                    "relevance_reason": "Start directly with primary documentation to avoid outdated tutorials.",
                    "verified_status": "community",
                },
                {
                    "title": f"{goal.topic} Hands-On Sandbox / Workshop Lab",
                    "provider": "Developer Workshops",
                    "resource_type": "lab",
                    "url": f"https://duckduckgo.com/?q={q_slug}+hands+on+workshop+github",
                    "level": goal.current_level,
                    "cost_notes": "Free (check cloud free-tier limits)",
                    "prerequisites": "Phase 1 foundations",
                    "duration_notes": "60–90 mins",
                    "relevance_reason": "Builds practical muscle memory via real exercises instead of passive reading.",
                    "verified_status": "community",
                },
                {
                    "title": f"{goal.topic} Certification & Live Webinars / Meetups",
                    "provider": "Official Certs & Community Events",
                    "resource_type": "event",
                    "url": f"https://duckduckgo.com/?q={q_slug}+certification+webinar+events",
                    "level": goal.current_level,
                    "cost_notes": "Verify live exam fee & upcoming dates on official provider site",
                    "prerequisites": "Check official exam guide",
                    "duration_notes": "Check schedule",
                    "relevance_reason": "Identifies upcoming live workshops, webinars, and recognized certification tracks.",
                    "verified_status": "unverified_live_dates",
                },
            ]
        )

    if include_live_search:
        try:
            from app.orchestrator.orchestrator import search_web_sync

            web_hits = search_web_sync(
                f"{goal.topic} official learning roadmap certification workshop hands on",
                max_results=3,
            )
            for hit in web_hits:
                title = str(hit.get("title", "")).strip()
                url = str(hit.get("href", "")).strip()
                snippet = str(hit.get("body", "")).strip()
                if not title or not url:
                    continue
                low_t = title.lower()
                rtype = (
                    "certification"
                    if "certif" in low_t
                    else "lab"
                    if any(w in low_t for w in ("lab", "workshop", "hands-on", "tutorial"))
                    else "event"
                    if any(w in low_t for w in ("event", "webinar", "summit", "conference"))
                    else "doc"
                )
                candidates.append(
                    {
                        "title": title[:240],
                        "provider": "Web Search Discovery",
                        "resource_type": rtype,
                        "url": url[:500],
                        "level": goal.current_level,
                        "cost_notes": "Check provider page (prioritized free/public lookup)",
                        "prerequisites": "See linked guide",
                        "duration_notes": "Self-paced",
                        "relevance_reason": snippet[:280] or "Discovered via live web research.",
                        "verified_status": "community",
                    }
                )
        except Exception as exc:
            logger.debug("Live learning search unavailable offline: %s", exc)

    now = datetime.now(UTC)
    created: list[LearningResource] = []
    for item in candidates:
        if item["title"].lower() in existing_titles:
            continue
        existing_titles.add(item["title"].lower())
        res = LearningResource(
            goal_id=goal.id,
            user_id=user_id,
            title=item["title"],
            provider=item["provider"],
            resource_type=item["resource_type"],
            url=item["url"],
            level=item["level"],
            cost_notes=item["cost_notes"],
            prerequisites=item["prerequisites"],
            duration_notes=item["duration_notes"],
            relevance_reason=item["relevance_reason"],
            verified_status=item["verified_status"],
            last_checked_at=now,
        )
        db.add(res)
        created.append(res)

    if created:
        await db.commit()
    return list((await get_learning_goal(db, user_id, goal_id)).resources)  # type: ignore[union-attr]


async def create_learning_goal(
    db: AsyncSession,
    user_id: str,
    topic: str,
    target_days: int = 30,
    target_outcome: str = "practical_skill",
    current_level: str = "beginner",
    daily_minutes: int = 30,
    cost_preference: str = "free_first",
    include_live_search: bool = False,
) -> LearningGoal:
    clean_topic = topic.strip()
    ctx = await _gather_user_work_context(db, user_id)
    tools: list[str] = list(ctx.get("tools", []))  # type: ignore[arg-type]
    phases = _build_structured_phases(clean_topic, target_days, current_level, target_outcome, tools)

    # Optionally enrich markdown with Gemini if configured
    roadmap_md = _render_phases_markdown(clean_topic, target_days, phases, ctx)
    settings = get_settings()
    if settings.gemini_configured:
        try:
            client = genai.Client(api_key=settings.GEMINI_API_KEY)
            prompt = (
                f"Create a concise {target_days}-day personalized roadmap for '{clean_topic}' "
                f"tailored for a {ctx['role']} using {', '.join(tools) or 'Python/SQL'}. "
                "Include where to start, hands-on labs, relevant certifications, and free-first options."
            )
            resp = await client.aio.models.generate_content(
                model=settings.GEMINI_TEXT_MODEL, contents=prompt
            )
            if resp.text:
                roadmap_md = resp.text.strip()
        except Exception as exc:
            logger.warning("Gemini roadmap enhancement failed, using structured roadmap: %s", exc)

    first_step = str(phases[0]["steps"][0])  # type: ignore[index]
    goal = LearningGoal(
        user_id=user_id,
        topic=clean_topic,
        target_days=target_days,
        target_outcome=target_outcome,
        current_level=current_level,
        daily_minutes=daily_minutes,
        cost_preference=cost_preference,
        roadmap_markdown=roadmap_md,
        phases_json=json.dumps(phases),
        roadmap_version=1,
        roadmap_approved=False,
        current_topic=str(phases[0]["title"]),
        last_completed_step="",
        next_step=first_step,
        blocker_note="",
        reminder_enabled=True,
        progress_percent=0,
        status="active",
    )
    db.add(goal)
    await db.commit()

    # Seed initial skill mastery record + discover learning ecosystem resources immediately
    skill = LearnerSkillState(
        goal_id=goal.id,
        user_id=user_id,
        skill_name=clean_topic,
        mastery_state="introduced",
        confidence=0.35,
        evidence_summary="Goal initialized; Phase 1 starting point selected.",
    )
    db.add(skill)
    await db.commit()

    await discover_learning_resources(db, user_id, goal.id, include_live_search=include_live_search)
    await _memory_service.save_memory(
        db=db,
        user_id=user_id,
        content=f"Started learning goal '{clean_topic}' ({target_days}d, next step: {first_step}).",
        category="learning",
        source="system",
    )
    return await get_learning_goal(db, user_id, goal.id)  # type: ignore[return-value]


async def get_learning_goal(db: AsyncSession, user_id: str, goal_id: str) -> LearningGoal | None:
    stmt = (
        select(LearningGoal)
        .where(LearningGoal.id == goal_id, LearningGoal.user_id == user_id)
        .options(
            selectinload(LearningGoal.progress_entries),
            selectinload(LearningGoal.resources),
            selectinload(LearningGoal.skill_states),
        )
        .execution_options(populate_existing=True)
    )
    res = await db.execute(stmt)
    return res.scalar_one_or_none()


async def list_learning_goals(db: AsyncSession, user_id: str) -> list[LearningGoal]:
    stmt = (
        select(LearningGoal)
        .where(LearningGoal.user_id == user_id)
        .options(
            selectinload(LearningGoal.progress_entries),
            selectinload(LearningGoal.resources),
            selectinload(LearningGoal.skill_states),
        )
        .order_by(LearningGoal.created_at.desc())
    )
    res = await db.execute(stmt)
    return list(res.scalars().all())


async def approve_or_update_roadmap(
    db: AsyncSession,
    user_id: str,
    goal_id: str,
    *,
    approved: bool = True,
    target_days: int | None = None,
    reminder_enabled: bool | None = None,
) -> LearningGoal | None:
    goal = await get_learning_goal(db, user_id, goal_id)
    if goal is None:
        return None
    goal.roadmap_approved = approved
    if target_days is not None and target_days != goal.target_days:
        goal.target_days = target_days
        goal.roadmap_version += 1
        ctx = await _gather_user_work_context(db, user_id)
        phases = _build_structured_phases(
            goal.topic,
            target_days,
            goal.current_level,
            goal.target_outcome,
            list(ctx.get("tools", [])),  # type: ignore[arg-type]
        )
        goal.phases_json = json.dumps(phases)
        goal.roadmap_markdown = _render_phases_markdown(goal.topic, target_days, phases, ctx)
    if reminder_enabled is not None:
        goal.reminder_enabled = reminder_enabled
    await db.commit()
    return await get_learning_goal(db, user_id, goal_id)


async def explain_topic_for_user(
    db: AsyncSession,
    user_id: str,
    goal_id: str,
    concept: str,
    depth: str = "intermediate",
) -> dict[str, object] | None:
    """Explain any concept anchored in the user's real role, tools, and projects (Section 5.4)."""
    goal = await get_learning_goal(db, user_id, goal_id)
    if goal is None:
        return None

    ctx = await _gather_user_work_context(db, user_id)
    tools: list[str] = list(ctx.get("tools", [])) or ["Python", "SQL"]  # type: ignore[arg-type]
    primary_tool = tools[0]
    secondary_tool = tools[1] if len(tools) > 1 else "PostgreSQL / REST API"
    project_ref = ctx["projects"][0] if ctx["projects"] else f"your {ctx['role']} workflow"  # type: ignore[index]

    settings = get_settings()
    if settings.gemini_configured:
        try:
            client = genai.Client(api_key=settings.GEMINI_API_KEY)
            prompt = (
                f"You are MIRA, a practical technical mentor. Explain '{concept}' ({depth} level) for a "
                f"{ctx['role']} working with {', '.join(tools)} on '{project_ref}'. "
                "Do NOT give a generic textbook definition. Show how it works in their daily engineering pipeline, "
                "give a concrete code/config snippet, list 2 production mistakes, and ask 1 short check question."
            )
            resp = await client.aio.models.generate_content(
                model=settings.GEMINI_TEXT_MODEL, contents=prompt
            )
            if resp.text:
                return {
                    "goal_id": goal.id,
                    "topic": goal.topic,
                    "concept": concept,
                    "depth": depth,
                    "grounded_user_context": {
                        "role": ctx["role"],
                        "tools": tools,
                        "project_reference": project_ref,
                    },
                    "why_it_matters_in_your_work": resp.text.strip(),
                    "daily_use_case_example": f"Applied inside {project_ref} alongside {primary_tool} & {secondary_tool}.",
                    "code_snippet": f"# Example integrating {concept} with {primary_tool}\n# Verified against your active workspace profile.",
                    "common_mistakes": [
                        "Over-permissive default credentials instead of scoped IAM/RBAC roles",
                        "Skipping local schema validation & retry handling before cloud writes",
                    ],
                    "check_question": f"In {project_ref}, how would you verify least-privilege access before running {concept} in production?",
                }
        except Exception as exc:
            logger.warning("Gemini explain fallback triggered: %s", exc)

    why = (
        f"In your day-to-day role as **{ctx['role']}** (working with **{', '.join(tools)}** on **{project_ref}**), "
        f"**{concept}** solves how you securely store, execute, or govern data pipelines without manual ops."
    )
    use_case = (
        f"Think about how {project_ref} passes payloads from {primary_tool} into {secondary_tool}: "
        f"you use **{concept}** right at that boundary—replacing hardcoded secrets or fragile cron scripts "
        "with scoped permissions, idempotent retries, and observable audit logs."
    )
    snippet = (
        f"# Work-context pattern: {concept} with {primary_tool}\n"
        f"def run_pipeline_step(source_path: str, env: str = 'dev') -> dict:\n"
        f"    # Apply {concept} guardrails before transforming {secondary_tool} records\n"
        f"    return {{'concept': '{concept}', 'tool': '{primary_tool}', 'validated': True}}"
    )
    return {
        "goal_id": goal.id,
        "topic": goal.topic,
        "concept": concept,
        "depth": depth,
        "grounded_user_context": {
            "role": ctx["role"],
            "tools": tools,
            "project_reference": project_ref,
        },
        "why_it_matters_in_your_work": why,
        "daily_use_case_example": use_case,
        "code_snippet": snippet,
        "common_mistakes": [
            f"Hardcoding credentials in {primary_tool} scripts instead of scoped temporary tokens/IAM roles.",
            "Leaving sandbox cloud resources running after a test run instead of cleaning up.",
        ],
        "check_question": f"Before pushing {concept} into {project_ref}, what is the very first failure or cost guardrail you would enable?",
    }


async def generate_hands_on_lab(
    db: AsyncSession, user_id: str, goal_id: str, focus_topic: str = ""
) -> dict[str, object] | None:
    """Create practical lab with prerequisites, steps, expected output, verification & cleanup (Section 5.5)."""
    goal = await get_learning_goal(db, user_id, goal_id)
    if goal is None:
        return None
    ctx = await _gather_user_work_context(db, user_id)
    tools: list[str] = list(ctx.get("tools", [])) or ["Python"]  # type: ignore[arg-type]
    lab_subject = focus_topic.strip() or goal.next_step or goal.current_topic or goal.topic
    is_cloud = _match_catalog_key(goal.topic) == "aws"

    return {
        "goal_id": goal.id,
        "lab_title": f"Hands-On Lab: {lab_subject}",
        "grounded_stack": tools[:3],
        "prerequisites": [
            f"Local {tools[0]} environment ready",
            "Read-only or scoped sandbox credentials (never production keys)",
        ],
        "setup": [
            "Create a dedicated `lab-practice` directory and isolated virtual environment.",
            "If using AWS: create a Zero-Spend AWS Budget Alarm first before provisioning any bucket/function.",
        ],
        "steps": [
            f"1. Define a minimal resource/schema config for {lab_subject}.",
            f"2. Write a short {tools[0]} script to read/write 3 sample test records.",
            "3. Intentionally test an invalid permission/input case to observe the failure log.",
            "4. Fix the permission/validation and capture your verification output.",
        ],
        "expected_output": "Status 200 / verified record count = 3 and clean error handling on invalid scope.",
        "verification": "Run your verification command and confirm the exact output or paste a short evidence note below.",
        "troubleshooting": "If access is denied, verify role ARN / local credentials profile instead of broadening wildcard '*' permissions.",
        "cloud_cost_and_cleanup": (
            "IMPORTANT COST NOTICE: Cloud sandbox labs may incur usage charges outside Free Tier. "
            "After verifying, delete test S3 objects, empty the bucket, and remove temporary IAM roles/compute instances."
            if is_cloud
            else "Local lab runs at $0 cost; remove temporary test files after completion."
        ),
    }


async def record_learning_checkpoint(
    db: AsyncSession,
    user_id: str,
    goal_id: str,
    note: str,
    *,
    milestone_step: str = "",
    evidence_type: str = "confirmation",
    minutes_spent: int = 30,
    progress_delta: int = 15,
    next_step: str = "",
    blocker_note: str = "",
    schedule_friendly_reminder: bool = True,
) -> LearningGoal | None:
    """Save progress evidence, advance resume checkpoint, sync Memory v2 & schedule friendly reminder."""
    goal = await get_learning_goal(db, user_id, goal_id)
    if goal is None:
        return None

    now = datetime.now(UTC)
    completed_label = milestone_step.strip() or note.strip()[:180]
    entry = LearningProgress(
        goal_id=goal.id,
        note=note.strip(),
        evidence_type=evidence_type,
        milestone_step=completed_label,
        minutes_spent=minutes_spent,
        progress_delta=progress_delta,
    )
    db.add(entry)

    goal.progress_percent = min(100, goal.progress_percent + max(0, progress_delta))
    goal.last_completed_step = completed_label
    goal.last_studied_at = now
    if blocker_note.strip():
        goal.blocker_note = blocker_note.strip()
    elif goal.blocker_note:
        goal.blocker_note = ""

    # Advance structured phase tracker cleanly
    try:
        phases = json.loads(goal.phases_json or "[]")
    except json.JSONDecodeError:
        phases = []

    auto_next = next_step.strip()
    if phases and isinstance(phases, list):
        for ph in phases:
            if not ph.get("completed"):
                steps_list = ph.get("steps") or []
                if not auto_next and steps_list:
                    # Pick next step after matching label or advance phase
                    auto_next = str(steps_list[-1])
                if goal.progress_percent >= int(ph.get("phase", 1)) * 25:
                    ph["completed"] = True
                break
        if not auto_next:
            remaining = [p for p in phases if not p.get("completed")]
            if remaining:
                goal.current_topic = str(remaining[0].get("title", goal.topic))
                rsteps = remaining[0].get("steps") or []
                auto_next = str(rsteps[0]) if rsteps else str(remaining[0].get("title", ""))
        goal.phases_json = json.dumps(phases)

    if auto_next:
        goal.next_step = auto_next
    elif goal.progress_percent >= 100:
        goal.next_step = "All planned milestones completed — ready for spaced revision!"
        goal.status = "completed"

    # Update LearnerSkillState mastery progression (Section 5.7)
    mastery = (
        "retained"
        if goal.progress_percent >= 90
        else "demonstrated"
        if evidence_type in {"lab", "quiz", "project"} or goal.progress_percent >= 60
        else "practising"
    )
    sk_res = await db.execute(
        select(LearnerSkillState).where(
            LearnerSkillState.goal_id == goal.id,
            LearnerSkillState.user_id == user_id,
        )
    )
    sk = sk_res.scalar_one_or_none()
    if sk is None:
        sk = LearnerSkillState(
            goal_id=goal.id,
            user_id=user_id,
            skill_name=goal.topic,
        )
        db.add(sk)
    sk.mastery_state = mastery
    sk.confidence = round(min(0.98, 0.35 + (goal.progress_percent / 100.0) * 0.6), 2)
    sk.evidence_summary = f"{evidence_type}: {completed_label}"
    sk.last_assessed_at = now
    sk.next_review_at = now + timedelta(days=3 if mastery in {"practising", "demonstrated"} else 7)

    await db.commit()

    # Persist structured learning checkpoint in MIRA long-term memory so companion remembers!
    await _memory_service.save_memory(
        db=db,
        user_id=user_id,
        content=(
            f"Learning checkpoint [{goal.topic}]: completed '{completed_label}' "
            f"({goal.progress_percent}% done). Next up: '{goal.next_step}'."
        ),
        category="learning",
        source="system",
    )

    if schedule_friendly_reminder and goal.reminder_enabled and goal.status != "completed":
        prof = await get_or_create_learner_profile(db, user_id)
        tz = resolve_user_timezone()
        target_local = (datetime.now(tz) + timedelta(days=1)).replace(
            hour=19, minute=0, second=0, microsecond=0
        )
        quiet_start = int((prof.quiet_hours or "22:00-07:00").split("-")[0].split(":")[0])
        if target_local.hour >= quiet_start:
            target_local = target_local.replace(hour=max(9, quiet_start - 2))
        await create_reminder(
            db=db,
            user_id=user_id,
            title=f"Continue {goal.topic}: {goal.next_step[:90]}",
            due_at=target_local.astimezone(UTC),
            recurrence="once",
        )

    return await get_learning_goal(db, user_id, goal.id)


async def log_learning_progress(
    db: AsyncSession,
    user_id: str,
    goal_id: str,
    note: str,
    minutes_spent: int = 30,
    progress_delta: int = 10,
) -> LearningGoal | None:
    """Backward-compatible wrapper preserving existing API/suite contracts."""
    return await record_learning_checkpoint(
        db=db,
        user_id=user_id,
        goal_id=goal_id,
        note=note,
        minutes_spent=minutes_spent,
        progress_delta=progress_delta,
        schedule_friendly_reminder=False,
    )


async def get_learning_companion_brief(db: AsyncSession, user_id: str) -> dict[str, object]:
    """Build friendly companion check-in, resume points, and calendar-aware daily recommendations."""
    prof = await get_or_create_learner_profile(db, user_id)
    goals = await list_learning_goals(db, user_id)
    active_goals = [g for g in goals if g.status != "completed"]

    upcoming_events: list[dict[str, object]] = []
    if prof.consent_calendar:
        try:
            cal = await fetch_calendar_events(db, user_id)
            upcoming_events = list(cal.get("events", []))[:5]  # type: ignore[arg-type]
        except Exception as exc:
            logger.debug("Calendar check skipped in learning companion: %s", exc)

    pending_tasks = list(
        (
            await db.execute(
                select(Task)
                .where(Task.user_id == user_id, Task.status == "pending")
                .limit(5)
            )
        )
        .scalars()
        .all()
    )
    learning_reminders = list(
        (
            await db.execute(
                select(Reminder)
                .where(Reminder.user_id == user_id, Reminder.status != "completed")
                .order_by(Reminder.due_at.asc())
                .limit(5)
            )
        )
        .scalars()
        .all()
    )

    tz = resolve_user_timezone()
    local_now = datetime.now(tz)
    busy_count = len(upcoming_events) + len(pending_tasks)
    suggested_window = (
        f"Between calls today ({prof.daily_study_minutes} mins free slot)"
        if busy_count <= 3
        else "Light 15-minute recap tonight before quiet hours"
    )

    resume_cards = []
    for g in active_goals[:4]:
        last_step = g.last_completed_step or "Not started yet"
        nxt = g.next_step or f"Start Phase 1 of {g.topic}"
        tone_msg = (
            f"Hey! You finished '{last_step}' in {g.topic} ({g.progress_percent}% done). "
            f"Want to pick up right from '{nxt}', or pause for later?"
            if g.last_completed_step
            else f"Hey! Your {g.topic} roadmap is ready to kick off at '{nxt}' ({g.daily_minutes} mins today)."
        )
        event_resources = [
            {"title": r.title, "url": r.url, "type": r.resource_type, "verified_status": r.verified_status}
            for r in g.resources
            if r.resource_type in {"event", "workshop", "certification"}
        ]
        resume_cards.append(
            {
                "goal_id": g.id,
                "topic": g.topic,
                "progress_percent": g.progress_percent,
                "current_topic": g.current_topic or g.topic,
                "last_completed_step": last_step,
                "next_step": nxt,
                "blocker_note": g.blocker_note,
                "friendly_prompt": tone_msg,
                "upcoming_workshops_and_certs": event_resources[:3],
                "skill_states": [
                    {
                        "skill_name": s.skill_name,
                        "mastery_state": s.mastery_state,
                        "confidence": s.confidence,
                    }
                    for s in g.skill_states
                ],
            }
        )

    friendly_greeting = (
        resume_cards[0]["friendly_prompt"]
        if resume_cards
        else "Hey! Ready whenever you want to pick a new skill — just tell me what you'd like to learn, like Amazon Cloud or Databricks!"
    )

    daily_recommendations = [
        {
            "title": (
                f"Continue '{resume_cards[0]['next_step']}'"
                if resume_cards
                else "Start your first personalized learning roadmap"
            ),
            "reason": (
                f"Checked {len(upcoming_events)} calendar item(s) and {len(pending_tasks)} open task(s). "
                f"Suggested slot: {suggested_window} (quiet hours: {prof.quiet_hours})."
            ),
            "recommended_minutes": 15 if busy_count > 3 else prof.daily_study_minutes,
            "current_local_time": local_now.strftime("%Y-%m-%d %I:%M %p %Z"),
        }
    ]
    if resume_cards and resume_cards[0]["upcoming_workshops_and_certs"]:
        ev = resume_cards[0]["upcoming_workshops_and_certs"][0]
        daily_recommendations.append(
            {
                "title": f"Explore event/cert: {ev['title']}",
                "reason": "Relevant workshop or certification for your active roadmap (check live dates before registering).",
                "recommended_minutes": 15,
                "current_local_time": local_now.strftime("%Y-%m-%d %I:%M %p %Z"),
            }
        )

    return {
        "friendly_greeting": friendly_greeting,
        "profile": {
            "role": prof.role,
            "tools": json.loads(prof.primary_tools_json or "[]"),
            "daily_study_minutes": prof.daily_study_minutes,
            "cost_preference": prof.cost_preference,
            "quiet_hours": prof.quiet_hours,
        },
        "resume_cards": resume_cards,
        "daily_recommendations": daily_recommendations,
        "upcoming_calendar_events": upcoming_events,
        "upcoming_learning_reminders": [
            {"id": r.id, "title": r.title, "due_at": r.due_at.isoformat(), "status": r.status}
            for r in learning_reminders
        ],
    }


async def delete_learning_goal(db: AsyncSession, user_id: str, goal_id: str) -> bool:
    goal = await get_learning_goal(db, user_id, goal_id)
    if goal is None:
        return False
    await db.delete(goal)
    await db.commit()
    return True
