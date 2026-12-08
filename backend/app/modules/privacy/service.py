from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.core import (
    AchievementClaim,
    Activity,
    ActivityEvent,
    AssignmentRecommendation,
    AutomationApprovalRequest,
    AutomationArtifact,
    AutomationAuditEvent,
    AutomationLog,
    AutomationPlan,
    AutomationRun,
    AutomationStep,
    AutomationTask,
    AutomationTemplate,
    BrowserDomainPermission,
    BrowserExtensionTabSnapshot,
    CalendarEventProposal,
    CandidateProfile,
    CaptureRecord,
    ConsentRecord,
    Conversation,
    DailyPlan,
    DeliveryAuditLog,
    DesktopActionApproval,
    DesktopAuditEvent,
    Document,
    Episode,
    ExtensionCommand,
    FocusSession,
    FollowupRule,
    GitHubDeliveryEvent,
    InferenceTrace,
    IntegrationConnection,
    Interview,
    JobDescription,
    KnowledgeClaim,
    KnowledgeSource,
    LearnerProfile,
    LearnerSkillState,
    LearningGoal,
    LearningResource,
    MatchAssessment,
    Meeting,
    MemoryConflict,
    MemoryRecord,
    MemoryVersion,
    Message,
    Note,
    NotificationDelivery,
    OutboxEvent,
    PlanBlock,
    Preference,
    ProactiveInsightRecord,
    ProceduralRoutine,
    ProductivityAuditRecord,
    Project,
    Reminder,
    ReminderOccurrence,
    ResearchJob,
    ResumeChange,
    ResumeVersion,
    SchedulingAuditEvent,
    SchedulingPreference,
    Task,
    TeamMember,
    Turn,
    User,
    UserVoicePreference,
    WorkActivityRecord,
    WorkBlocker,
    WorkingContext,
    WorkReport,
    WorkSourceEvent,
)

DEFAULT_CONSENT_PURPOSES = (
    ("memory_retention", True),
    ("emotion_adaptation", True),
    ("debug_audio_recording", False),  # Blueprint Sec 9: zero raw audio by default
)


async def list_or_init_consents(db: AsyncSession, user_id: str) -> list[ConsentRecord]:
    res = await db.execute(select(ConsentRecord).where(ConsentRecord.user_id == user_id))
    records = list(res.scalars().all())
    existing_purposes = {r.purpose for r in records}
    now = datetime.now(UTC)

    created = False
    for purpose, default_granted in DEFAULT_CONSENT_PURPOSES:
        if purpose not in existing_purposes:
            rec = ConsentRecord(
                user_id=user_id,
                purpose=purpose,
                granted=default_granted,
                granted_at=now if default_granted else None,
                policy_version="v1.0",
            )
            db.add(rec)
            created = True

    if created:
        await db.commit()
        res = await db.execute(select(ConsentRecord).where(ConsentRecord.user_id == user_id))
        records = list(res.scalars().all())

    return records


async def set_consent(
    db: AsyncSession, user_id: str, purpose: str, granted: bool
) -> ConsentRecord:
    await list_or_init_consents(db, user_id)
    res = await db.execute(
        select(ConsentRecord).where(
            ConsentRecord.user_id == user_id,
            ConsentRecord.purpose == purpose,
        )
    )
    rec = res.scalar_one_or_none()
    now = datetime.now(UTC)
    if rec is None:
        rec = ConsentRecord(
            user_id=user_id,
            purpose=purpose,
            granted=granted,
            granted_at=now if granted else None,
            revoked_at=None if granted else now,
            policy_version="v1.0",
        )
        db.add(rec)
    else:
        rec.granted = granted
        if granted:
            rec.granted_at = now
            rec.revoked_at = None
        else:
            rec.revoked_at = now
        rec.updated_at = now
    await db.commit()
    await db.refresh(rec)
    return rec


async def export_user_data(db: AsyncSession, user: User) -> dict[str, object]:
    convs = list(
        (await db.execute(select(Conversation).where(Conversation.user_id == user.id)))
        .scalars()
        .all()
    )
    conv_ids = [c.id for c in convs]
    turns = (
        list(
            (await db.execute(select(Turn).where(Turn.conversation_id.in_(conv_ids))))
            .scalars()
            .all()
        )
        if conv_ids
        else []
    )
    memories = list(
        (await db.execute(select(MemoryRecord).where(MemoryRecord.user_id == user.id)))
        .scalars()
        .all()
    )
    tasks = list(
        (await db.execute(select(Task).where(Task.user_id == user.id))).scalars().all()
    )
    activities = list(
        (await db.execute(select(Activity).where(Activity.user_id == user.id)))
        .scalars()
        .all()
    )
    consents = await list_or_init_consents(db, user.id)
    voice_pref = (
        await db.execute(
            select(UserVoicePreference).where(UserVoicePreference.user_id == user.id)
        )
    ).scalar_one_or_none()

    return {
        "exported_at": datetime.now(UTC).isoformat(),
        "raw_audio_retained": False,
        "user": {"id": user.id, "email": user.email, "full_name": user.full_name},
        "voice_preference": (
            {
                "input_mode": voice_pref.input_mode,
                "preferred_response_language": voice_pref.preferred_response_language,
                "script": voice_pref.script,
                "register": voice_pref.register,
                "speed": voice_pref.speed,
                "emotion_adaptation_enabled": voice_pref.emotion_adaptation_enabled,
                "llm_provider": voice_pref.llm_provider,
            }
            if voice_pref
            else None
        ),
        "conversations": [
            {"id": c.id, "title": c.title, "channel": c.channel, "created_at": c.created_at.isoformat()}
            for c in convs
        ],
        "turns": [
            {
                "id": t.id,
                "conversation_id": t.conversation_id,
                "speaker": t.speaker,
                "transcript_raw": t.transcript_raw,
                "transcript_normalized": t.transcript_normalized,
                "detected_language": t.detected_language,
                "response_language": t.response_language,
                "tone_hint": t.tone_hint,
                "created_at": t.created_at.isoformat(),
            }
            for t in turns
        ],
        "memories": [
            {"id": m.id, "content": m.content, "category": m.category, "source": m.source}
            for m in memories
        ],
        "tasks": [{"id": t.id, "title": t.title, "status": t.status} for t in tasks],
        "activities": [
            {"id": a.id, "title": a.title, "category": a.category, "duration_minutes": a.duration_minutes}
            for a in activities
        ],
        "consents": [
            {"purpose": c.purpose, "granted": c.granted, "policy_version": c.policy_version}
            for c in consents
        ],
    }


async def delete_user_data(
    db: AsyncSession,
    user_id: str,
    scope: str = "conversations_and_memory",
) -> dict[str, object]:
    """Delete user data under retention controls (Blueprint Sec 8 & 9)."""
    conv_ids = list(
        (await db.execute(select(Conversation.id).where(Conversation.user_id == user_id)))
        .scalars()
        .all()
    )
    if conv_ids:
        turn_ids = list(
            (await db.execute(select(Turn.id).where(Turn.conversation_id.in_(conv_ids))))
            .scalars()
            .all()
        )
        if turn_ids:
            await db.execute(delete(InferenceTrace).where(InferenceTrace.turn_id.in_(turn_ids)))
        await db.execute(delete(Turn).where(Turn.conversation_id.in_(conv_ids)))
        await db.execute(delete(Message).where(Message.conversation_id.in_(conv_ids)))
        await db.execute(delete(WorkingContext).where(WorkingContext.conversation_id.in_(conv_ids)))
        await db.execute(delete(Conversation).where(Conversation.user_id == user_id))

    await db.execute(delete(MemoryConflict).where(MemoryConflict.user_id == user_id))
    await db.execute(delete(MemoryVersion).where(MemoryVersion.user_id == user_id))
    await db.execute(delete(Episode).where(Episode.user_id == user_id))
    await db.execute(delete(MemoryRecord).where(MemoryRecord.user_id == user_id))

    if scope == "all":
        for model in (
            Task,
            Activity,
            ActivityEvent,
            CaptureRecord,
            Note,
            PlanBlock,
            DailyPlan,
            FocusSession,
            IntegrationConnection,
            ProductivityAuditRecord,
            CandidateProfile,
            ResumeChange,
            MatchAssessment,
            ResumeVersion,
            JobDescription,
            NotificationDelivery,
            ReminderOccurrence,
            FollowupRule,
            CalendarEventProposal,
            SchedulingAuditEvent,
            SchedulingPreference,
            Reminder,
            AutomationAuditEvent,
            AutomationArtifact,
            AutomationApprovalRequest,
            AutomationStep,
            AutomationRun,
            AutomationPlan,
            AutomationTask,
            AutomationTemplate,
            BrowserDomainPermission,
            AutomationLog,
            Preference,
            UserVoicePreference,
            Document,
            Meeting,
            LearnerSkillState,
            LearningResource,
            LearningGoal,
            LearnerProfile,
            Interview,
            DeliveryAuditLog,
            AssignmentRecommendation,
            GitHubDeliveryEvent,
            TeamMember,
            Project,
            ProceduralRoutine,
            KnowledgeClaim,
            KnowledgeSource,
            ResearchJob,
            WorkReport,
            ProactiveInsightRecord,
            AchievementClaim,
            WorkBlocker,
            WorkActivityRecord,
            WorkSourceEvent,
            DesktopActionApproval,
            DesktopAuditEvent,
            BrowserExtensionTabSnapshot,
            ExtensionCommand,
            OutboxEvent,
        ):
            await db.execute(delete(model).where(model.user_id == user_id))

    await db.commit()
    return {"deleted": True, "scope": scope, "timestamp": datetime.now(UTC).isoformat()}
