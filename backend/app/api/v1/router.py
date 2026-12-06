import json

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from livekit import api as livekit_api
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_active_database_backend, get_db
from app.models.core import (
    Conversation,
    InferenceTrace,
    JobDescription,
    Message,
    ResumeChange,
    ResumeVersion,
    Turn,
    User,
)
from app.modules.activities.service import get_activity_summary, list_activities, log_activity
from app.modules.auth.service import authenticate_user, get_current_user, register_user
from app.modules.automation.service import (
    browser_manager,
    confirm_automation,
    list_automation_logs,
    run_or_queue_automation,
)
from app.modules.career.service import (
    analyse_resume_version,
    create_job_description,
    decide_resume_change,
    export_tailored_docx,
    get_or_create_candidate_profile,
    ingest_resume,
    match_resume_to_jd,
    propose_tailoring,
    run_company_prep,
)
from app.modules.diagnostics.service import (
    diagnose_issue,
    read_source_file,
    search_source_code,
)
from app.modules.documents.service import (
    create_meeting_record,
    list_documents,
    list_meetings,
    process_document_upload,
    search_documents,
    toggle_action_item,
)
from app.modules.insights.service import generate_insights
from app.modules.integrations.google_mcp import (
    build_google_oauth_url,
    complete_google_oauth_callback,
    connect_personal_gmail_local,
    fetch_calendar_events,
    fetch_gmail_digest,
    list_connections,
)
from app.modules.interviews.service import (
    get_interview,
    get_interview_report,
    get_skill_progress,
    list_interviews,
    start_interview,
    submit_answer,
)
from app.modules.language.service import (
    SUPPORTED_LANGUAGES,
    LanguagePolicyService,
    get_or_create_voice_preference,
    update_voice_preference,
)
from app.modules.learning.service import (
    create_learning_goal,
    list_learning_goals,
    log_learning_progress,
)
from app.modules.mcp.server import dispatch_mcp_tool, list_mira_mcp_tools
from app.modules.memory.governance import (
    approve_candidate,
    archive_memory,
    correct_memory,
    get_memory_detail,
    list_open_conflicts,
    resolve_conflict,
)
from app.modules.memory.outbox import enqueue_outbox_event
from app.modules.memory.service import MemoryService, list_preferences, set_preference
from app.modules.memory.working_context import (
    confirm_routine,
    get_working_context,
    list_episodes,
    list_routines,
    run_consolidation,
)
from app.modules.privacy.service import (
    delete_user_data,
    export_user_data,
    list_or_init_consents,
    set_consent,
)
from app.modules.productivity.capture import (
    convert_note_to_tasks,
    create_note,
    list_notes,
    process_capture,
    update_task_scope,
)
from app.modules.productivity.planner import (
    accept_plan,
    build_daily_report,
    detect_missed_blocks,
    generate_daily_plan,
    get_today_plan,
    list_activity_events,
    start_focus_session,
    stop_focus_session,
    toggle_block_lock,
)
from app.modules.projects.service import (
    add_milestone,
    create_project,
    get_project_state,
    list_projects,
    toggle_milestone,
)
from app.modules.registry import PRD_MODULES
from app.modules.reminders.service import (
    complete_reminder,
    create_reminder,
    delete_reminder,
    list_due_reminders,
    list_reminders,
    parse_due_time,
)
from app.modules.research.service import get_research_job, list_research_jobs, run_research_job
from app.modules.speech.asr import ASRRouter
from app.modules.speech.tts import TTSRouter
from app.modules.tasks.service import complete_task, create_task, list_tasks, update_task_state
from app.orchestrator.orchestrator import MiraOrchestrator
from app.schemas.api import (
    ActivityCreate,
    ActivityEventOut,
    ActivityOut,
    ActivitySummaryOut,
    AuthResponse,
    AutomationConfirmRequest,
    AutomationLogOut,
    AutomationRequest,
    BlockLockRequest,
    CandidateProfileOut,
    CandidateProfilePatch,
    CaptureOut,
    CaptureRequest,
    ChangeDecisionRequest,
    ChatRequest,
    ChatResponse,
    CompanyPrepRequest,
    ConflictResolveRequest,
    ConsentOut,
    ConsentUpdateRequest,
    ConversationCreateRequest,
    ConversationDetailOut,
    ConversationMessageCreateRequest,
    ConversationMessageOut,
    ConversationOut,
    DailyPlanOut,
    DiagnosticsInspectRequest,
    DiagnosticsReadRequest,
    DiagnosticsSearchRequest,
    DocumentOut,
    EpisodeOut,
    FocusSessionOut,
    FocusStartRequest,
    GoogleLocalConnectRequest,
    InferenceTraceOut,
    InsightsOut,
    IntegrationConnectionOut,
    InterviewAnswerSubmit,
    InterviewOut,
    InterviewStartRequest,
    JDCreateRequest,
    JDOut,
    KnowledgeClaimOut,
    KnowledgeSourceOut,
    LearningGoalCreate,
    LearningGoalOut,
    LearningProgressCreate,
    LoginRequest,
    MatchOut,
    MatchRequest,
    MCPCallRequest,
    MeetingCreate,
    MeetingOut,
    MemoryConflictSummaryOut,
    MemoryCorrectionRequest,
    MemoryCreate,
    MemoryDetailOut,
    MemoryOut,
    MemorySearchResult,
    MemoryUpdate,
    MemoryVersionOut,
    MilestoneCreate,
    ModuleInfo,
    NoteCreateRequest,
    NoteOut,
    PlanBlockOut,
    PlanGenerateRequest,
    PreferenceOut,
    PreferenceUpsert,
    PrivacyDeleteRequest,
    ProjectCreate,
    ProjectOut,
    ProjectStateOut,
    RegisterRequest,
    ReminderCreate,
    ReminderOut,
    ResearchJobCreateRequest,
    ResearchJobDetailOut,
    ResearchJobOut,
    ResumeChangeOut,
    ResumeImportTextRequest,
    ResumeVersionOut,
    RoutineConfirmRequest,
    RoutineOut,
    TailorRequest,
    TaskCreate,
    TaskOut,
    TaskPatchRequest,
    TaskScopePatchRequest,
    TurnOut,
    UserOut,
    VoiceHealthOut,
    VoicePreferenceOut,
    VoicePreferenceUpdate,
    VoiceSessionRequest,
    VoiceSessionResponse,
    VoiceTokenRequest,
    VoiceTokenResponse,
    WorkingContextOut,
)

router = APIRouter(prefix="/api/v1")
orchestrator = MiraOrchestrator()
memory_service = MemoryService(enabled=True)


@router.get("/health")
async def health_check() -> dict[str, object]:
    settings = get_settings()
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "gemini_configured": settings.gemini_configured,
        "livekit_configured": settings.livekit_configured,
        "database_backend": get_active_database_backend(),
    }


@router.get("/modules", response_model=list[ModuleInfo])
async def get_modules() -> list[ModuleInfo]:
    return [
        ModuleInfo(
            id=m.id,
            number=m.number,
            name=m.name,
            phase=m.phase,
            status=m.status,
            description=m.description,
        )
        for m in PRD_MODULES
    ]


# ---------------------------------------------------------------------------
# Auth (JWT + Argon2)
# ---------------------------------------------------------------------------


@router.post("/auth/register", response_model=AuthResponse, status_code=201)
async def register(payload: RegisterRequest, db: AsyncSession = Depends(get_db)) -> AuthResponse:
    user, token = await register_user(db, payload.email, payload.password, payload.full_name)
    return AuthResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/auth/login", response_model=AuthResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)) -> AuthResponse:
    user, token = await authenticate_user(db, payload.email, payload.password)
    return AuthResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/auth/me", response_model=UserOut)
async def auth_me(user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(user)


# ---------------------------------------------------------------------------
# Module 1: Chat & Voice
# ---------------------------------------------------------------------------


@router.post("/chat", response_model=ChatResponse)
async def chat_with_mira(
    payload: ChatRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ChatResponse:
    return await orchestrator.handle_message(
        db=db,
        message=payload.message,
        conversation_id=payload.conversation_id,
        channel=payload.channel,
        user_id=user.id,
    )


@router.get("/conversations", response_model=list[ConversationOut])
async def get_conversations(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ConversationOut]:
    res = await db.execute(
        select(Conversation)
        .where(Conversation.user_id == user.id)
        .order_by(Conversation.created_at.desc())
        .limit(20)
    )
    return [ConversationOut.model_validate(c) for c in res.scalars().all()]


@router.get("/conversations/{conversation_id}/messages")
async def get_conversation_messages(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict[str, object]]:
    conv_res = await db.execute(
        select(Conversation).where(Conversation.id == conversation_id, Conversation.user_id == user.id)
    )
    if conv_res.scalar_one_or_none() is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    res = await db.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.asc())
    )
    return [
        {
            "id": m.id,
            "role": m.role,
            "content": m.content,
            "intent": m.intent,
            "created_at": m.created_at,
        }
        for m in res.scalars().all()
    ]


@router.post("/voice/token", response_model=VoiceTokenResponse)
async def create_voice_token(payload: VoiceTokenRequest) -> VoiceTokenResponse:
    settings = get_settings()
    room_name = (payload.room_name or "").strip() or settings.MIRA_LIVEKIT_ROOM
    if not settings.livekit_configured:
        return VoiceTokenResponse(
            configured=False,
            livekit_url=settings.LIVEKIT_URL,
            room_name=room_name,
            token=None,
            message=(
                "LiveKit credentials are not configured. Set LIVEKIT_URL, LIVEKIT_API_KEY, "
                "and LIVEKIT_API_SECRET in .env to enable real-time voice rooms."
            ),
        )

    token = (
        livekit_api.AccessToken(settings.LIVEKIT_API_KEY, settings.LIVEKIT_API_SECRET)
        .with_identity(payload.participant_name)
        .with_name(payload.participant_name)
        .with_grants(
            livekit_api.VideoGrants(
                room_join=True,
                room=room_name,
                can_publish=True,
                can_subscribe=True,
            )
        )
        .to_jwt()
    )

    return VoiceTokenResponse(
        configured=True,
        livekit_url=settings.LIVEKIT_URL,
        room_name=room_name,
        token=token,
        message="LiveKit voice token generated.",
    )


# ---------------------------------------------------------------------------
# Module 2: Personal Memory & Preferences
# ---------------------------------------------------------------------------


@router.get("/memories", response_model=list[MemoryOut])
async def list_memories_endpoint(
    category: str | None = None,
    status: str | None = None,
    memory_type: str | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[MemoryOut]:
    items = await memory_service.list_memories(
        db,
        user.id,
        category=category,
        status=status,
        memory_type=memory_type,
    )
    return [MemoryOut.model_validate(m) for m in items]


@router.get("/memories/conflicts/open")
async def list_memory_conflicts_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict[str, object]]:
    return await list_open_conflicts(db, user.id)


@router.post("/memories/conflicts/{conflict_id}/resolve")
async def resolve_memory_conflict_endpoint(
    conflict_id: str,
    payload: ConflictResolveRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    try:
        resolved = await resolve_conflict(
            db, user.id, conflict_id=conflict_id, resolution=payload.resolution, note=payload.note
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if resolved is None:
        raise HTTPException(status_code=404, detail="Conflict not found")
    return {
        "id": resolved.id,
        "resolution_status": resolved.resolution_status,
        "resolved_memory_version_id": resolved.resolved_memory_version_id,
    }


@router.get("/memories/search", response_model=list[MemorySearchResult])
async def search_memories_endpoint(
    q: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[MemorySearchResult]:
    hits = await memory_service.retrieve_relevant(db, user.id, query=q, limit=10)
    return [
        MemorySearchResult(id=h.id, content=h.content, category=h.category, score=h.score)
        for h in hits
    ]


@router.post("/memories", response_model=MemoryOut, status_code=201)
async def create_memory_endpoint(
    payload: MemoryCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> MemoryOut:
    rec = await memory_service.save_memory(
        db, user.id, content=payload.content, category=payload.category
    )
    return MemoryOut.model_validate(rec)


@router.patch("/memories/{memory_id}", response_model=MemoryOut)
async def update_memory_endpoint(
    memory_id: str,
    payload: MemoryUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> MemoryOut:
    rec = await memory_service.update_memory(
        db, user.id, memory_id=memory_id, content=payload.content, category=payload.category
    )
    if rec is None:
        raise HTTPException(status_code=404, detail="Memory not found")
    return MemoryOut.model_validate(rec)


@router.get("/memories/{memory_id}", response_model=MemoryDetailOut)
async def get_memory_detail_endpoint(
    memory_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> MemoryDetailOut:
    detail = await get_memory_detail(db, user.id, memory_id=memory_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Memory not found")
    return MemoryDetailOut(
        memory=MemoryOut.model_validate(detail["memory"]),
        versions=[MemoryVersionOut.model_validate(v) for v in detail["versions"]],  # type: ignore[attr-defined]
        conflicts=[MemoryConflictSummaryOut.model_validate(c) for c in detail["conflicts"]],  # type: ignore[attr-defined]
    )


@router.post("/memories/{memory_id}/corrections", response_model=MemoryDetailOut)
async def correct_memory_endpoint(
    memory_id: str,
    payload: MemoryCorrectionRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> MemoryDetailOut:
    rec, _ = await correct_memory(
        db,
        user.id,
        memory_id=memory_id,
        new_content=payload.content,
        reason=payload.reason,
        category=payload.category,
        valid_to=payload.valid_to,
    )
    if rec is None:
        raise HTTPException(status_code=404, detail="Memory not found")
    return await get_memory_detail_endpoint(memory_id=rec.id, db=db, user=user)


@router.post("/memories/{memory_id}/approve", response_model=MemoryOut)
async def approve_memory_endpoint(
    memory_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> MemoryOut:
    rec = await approve_candidate(db, user.id, memory_id=memory_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Memory not found")
    return MemoryOut.model_validate(rec)


@router.post("/memories/{memory_id}/archive", response_model=MemoryOut)
async def archive_memory_endpoint(
    memory_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> MemoryOut:
    rec = await archive_memory(db, user.id, memory_id=memory_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Memory not found")
    return MemoryOut.model_validate(rec)


@router.delete("/memories/{memory_id}")
async def delete_memory_endpoint(
    memory_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, bool]:
    deleted = await memory_service.delete_memory(db, user.id, memory_id=memory_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Memory not found")
    return {"deleted": True}


@router.get("/preferences", response_model=list[PreferenceOut])
async def get_preferences_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[PreferenceOut]:
    prefs = await list_preferences(db, user.id)
    return [PreferenceOut.model_validate(p) for p in prefs]


@router.put("/preferences", response_model=PreferenceOut)
async def upsert_preference_endpoint(
    payload: PreferenceUpsert,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> PreferenceOut:
    pref = await set_preference(db, user.id, key=payload.key, value=payload.value)
    return PreferenceOut.model_validate(pref)


# ---------------------------------------------------------------------------
# Module 3: Daily Activities & Summary
# ---------------------------------------------------------------------------


@router.get("/activities", response_model=list[ActivityOut])
async def get_activities(
    today_only: bool = False,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ActivityOut]:
    items = await list_activities(db=db, user_id=user.id, today_only=today_only)
    return [ActivityOut.model_validate(a) for a in items]


@router.post("/activities", response_model=ActivityOut, status_code=201)
async def create_new_activity(
    payload: ActivityCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ActivityOut:
    item = await log_activity(
        db=db,
        user_id=user.id,
        title=payload.title,
        category=payload.category,
        duration_minutes=payload.duration_minutes,
        notes=payload.notes,
    )
    return ActivityOut.model_validate(item)


@router.get("/activities/summary", response_model=ActivitySummaryOut)
async def activity_summary(
    days: int = 7,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ActivitySummaryOut:
    summary = await get_activity_summary(db=db, user_id=user.id, days=days)
    return ActivitySummaryOut(**summary)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Module 4: AI Mock Interviews
# ---------------------------------------------------------------------------


@router.get("/interviews", response_model=list[InterviewOut])
async def get_interviews(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[InterviewOut]:
    items = await list_interviews(db, user.id)
    return [InterviewOut.model_validate(i) for i in items]


@router.post("/interviews", response_model=InterviewOut, status_code=201)
async def create_interview(
    payload: InterviewStartRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> InterviewOut:
    item = await start_interview(
        db,
        user.id,
        topic=payload.topic,
        difficulty=payload.difficulty,
        num_questions=payload.num_questions,
        mode=payload.mode,
        experience_years=payload.experience_years,
        target_role=payload.target_role,
        company_name=payload.company_name,
        feedback_timing=payload.feedback_timing,
    )
    return InterviewOut.model_validate(item)


@router.post("/interviews/{interview_id}/answer", response_model=InterviewOut)
async def answer_interview_question(
    interview_id: str,
    payload: InterviewAnswerSubmit,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> InterviewOut:
    updated = await submit_answer(
        db,
        user.id,
        interview_id=interview_id,
        question_id=payload.question_id,
        user_answer=payload.answer,
        allow_follow_up=payload.allow_follow_up,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="Interview or question not found")
    return InterviewOut.model_validate(updated)


@router.get("/interviews/{interview_id}", response_model=InterviewOut)
async def get_interview_detail(
    interview_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> InterviewOut:
    item = await get_interview(db, user.id, interview_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Interview not found")
    return InterviewOut.model_validate(item)


@router.get("/interviews/{interview_id}/report")
async def get_interview_report_endpoint(
    interview_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    rep = await get_interview_report(db, user.id, interview_id)
    if rep is None:
        raise HTTPException(status_code=404, detail="Interview not found")
    return rep


@router.get("/progress/skills")
async def get_skill_progress_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    return await get_skill_progress(db, user.id)


# ---------------------------------------------------------------------------
# Module 5: Learning & Skill Development
# ---------------------------------------------------------------------------


@router.get("/learning/goals", response_model=list[LearningGoalOut])
async def get_learning_goals(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[LearningGoalOut]:
    goals = await list_learning_goals(db, user.id)
    return [LearningGoalOut.model_validate(g) for g in goals]


@router.post("/learning/goals", response_model=LearningGoalOut, status_code=201)
async def create_goal(
    payload: LearningGoalCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> LearningGoalOut:
    goal = await create_learning_goal(
        db, user.id, topic=payload.topic, target_days=payload.target_days
    )
    return LearningGoalOut.model_validate(goal)


@router.post("/learning/goals/{goal_id}/progress", response_model=LearningGoalOut)
async def add_goal_progress(
    goal_id: str,
    payload: LearningProgressCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> LearningGoalOut:
    goal = await log_learning_progress(
        db,
        user.id,
        goal_id=goal_id,
        note=payload.note,
        minutes_spent=payload.minutes_spent,
        progress_delta=payload.progress_delta,
    )
    if goal is None:
        raise HTTPException(status_code=404, detail="Learning goal not found")
    return LearningGoalOut.model_validate(goal)


# ---------------------------------------------------------------------------
# Module 6: Projects, Milestones & Tasks
# ---------------------------------------------------------------------------


@router.get("/projects", response_model=list[ProjectOut])
async def get_projects(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ProjectOut]:
    items = await list_projects(db, user.id)
    return [ProjectOut.model_validate(p) for p in items]


@router.post("/projects", response_model=ProjectOut, status_code=201)
async def create_new_project(
    payload: ProjectCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProjectOut:
    proj = await create_project(
        db,
        user.id,
        name=payload.name,
        description=payload.description,
        objectives=payload.objectives,
        tech_notes=payload.tech_notes,
        github_repo=payload.github_repo,
    )
    return ProjectOut.model_validate(proj)


@router.post("/projects/{project_id}/milestones", response_model=ProjectOut, status_code=201)
async def add_project_milestone(
    project_id: str,
    payload: MilestoneCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProjectOut:
    proj = await add_milestone(db, user.id, project_id=project_id, title=payload.title)
    if proj is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return ProjectOut.model_validate(proj)


@router.post("/projects/{project_id}/milestones/{milestone_id}/toggle", response_model=ProjectOut)
async def toggle_project_milestone(
    project_id: str,
    milestone_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProjectOut:
    proj = await toggle_milestone(db, user.id, project_id=project_id, milestone_id=milestone_id)
    if proj is None:
        raise HTTPException(status_code=404, detail="Project or milestone not found")
    return ProjectOut.model_validate(proj)


@router.get("/tasks", response_model=list[TaskOut])
async def get_tasks(
    status: str | None = None,
    scope: str | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[TaskOut]:
    tasks = await list_tasks(db=db, user_id=user.id, status=status, scope=scope)
    return [TaskOut.model_validate(t) for t in tasks]


@router.post("/tasks", response_model=TaskOut, status_code=201)
async def create_new_task(
    payload: TaskCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> TaskOut:
    task = await create_task(
        db=db,
        user_id=user.id,
        title=payload.title,
        description=payload.description,
        priority=payload.priority,
        project_id=payload.project_id,
        scope=payload.scope,
        importance=payload.importance,
        urgency=payload.urgency,
        estimated_minutes=payload.estimated_minutes,
        deadline_at=payload.deadline_at,
        is_hard_deadline=payload.is_hard_deadline,
        depends_on_task_id=payload.depends_on_task_id,
    )
    return TaskOut.model_validate(task)


@router.post("/tasks/{task_id}/scope", response_model=TaskOut)
async def change_task_scope_endpoint(
    task_id: str,
    payload: TaskScopePatchRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> TaskOut:
    try:
        task = await update_task_scope(
            db, user.id, task_id=task_id, new_scope=payload.scope, reason=payload.reason
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return TaskOut.model_validate(task)


@router.post("/tasks/{task_id}/complete", response_model=TaskOut)
async def mark_task_completed(
    task_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> TaskOut:
    task = await complete_task(db=db, user_id=user.id, task_id=task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return TaskOut.model_validate(task)


# ---------------------------------------------------------------------------
# Module 7: Meetings & Document Intelligence
# ---------------------------------------------------------------------------


@router.get("/documents", response_model=list[DocumentOut])
async def get_documents(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[DocumentOut]:
    docs = await list_documents(db, user.id)
    return [DocumentOut.model_validate(d) for d in docs]


@router.get("/documents/search", response_model=list[DocumentOut])
async def search_documents_endpoint(
    q: str = "",
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[DocumentOut]:
    docs = await search_documents(db, user.id, query=q)
    return [DocumentOut.model_validate(d) for d in docs]


@router.post("/documents/upload", response_model=DocumentOut, status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> DocumentOut:
    raw_bytes = await file.read()
    doc = await process_document_upload(
        db=db,
        user_id=user.id,
        filename=file.filename or "uploaded.txt",
        content_type=file.content_type or "text/plain",
        raw_bytes=raw_bytes,
    )
    return DocumentOut.model_validate(doc)


@router.get("/meetings", response_model=list[MeetingOut])
async def get_meetings(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[MeetingOut]:
    items = await list_meetings(db, user.id)
    return [MeetingOut.model_validate(m) for m in items]


@router.post("/meetings", response_model=MeetingOut, status_code=201)
async def create_meeting(
    payload: MeetingCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> MeetingOut:
    meeting = await create_meeting_record(
        db, user.id, title=payload.title, transcript=payload.transcript
    )
    return MeetingOut.model_validate(meeting)


@router.post("/meetings/{meeting_id}/action-items/{item_id}/toggle", response_model=MeetingOut)
async def toggle_meeting_action_item(
    meeting_id: str,
    item_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> MeetingOut:
    meeting = await toggle_action_item(db, user.id, meeting_id=meeting_id, item_id=item_id)
    if meeting is None:
        raise HTTPException(status_code=404, detail="Meeting or action item not found")
    return MeetingOut.model_validate(meeting)


# ---------------------------------------------------------------------------
# Module 8: Smart Automation & Browser Control (Playwright)
# ---------------------------------------------------------------------------


@router.get("/automation/browser/status")
async def get_browser_status() -> dict[str, object]:
    return browser_manager.status()


@router.get("/automation/logs", response_model=list[AutomationLogOut])
async def get_automation_logs(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[AutomationLogOut]:
    logs = await list_automation_logs(db, user.id)
    return [AutomationLogOut.model_validate(x) for x in logs]


@router.post("/automation/execute", response_model=AutomationLogOut)
async def execute_automation(
    payload: AutomationRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AutomationLogOut:
    log = await run_or_queue_automation(
        db=db,
        user_id=user.id,
        action=payload.action,
        target_url=payload.target_url,
        parameters=payload.parameters,
        require_confirmation=payload.require_confirmation,
    )
    return AutomationLogOut.model_validate(log)


@router.post("/automation/{log_id}/confirm", response_model=AutomationLogOut)
async def confirm_automation_endpoint(
    log_id: str,
    payload: AutomationConfirmRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AutomationLogOut:
    log = await confirm_automation(db, user.id, log_id=log_id, approved=payload.approved)
    if log is None:
        raise HTTPException(status_code=404, detail="Automation log not found")
    return AutomationLogOut.model_validate(log)


# ---------------------------------------------------------------------------
# Module 9: Personal Scheduling & Reminders (APScheduler)
# ---------------------------------------------------------------------------


@router.get("/reminders", response_model=list[ReminderOut])
async def get_reminders(
    active_only: bool = False,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ReminderOut]:
    items = await list_reminders(db, user.id, active_only=active_only)
    return [ReminderOut.model_validate(r) for r in items]


@router.get("/reminders/due", response_model=list[ReminderOut])
async def get_due_reminders_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ReminderOut]:
    items = await list_due_reminders(db, user.id)
    return [ReminderOut.model_validate(r) for r in items]


@router.post("/reminders", response_model=ReminderOut, status_code=201)
async def create_reminder_endpoint(
    payload: ReminderCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ReminderOut:
    resolved_due = parse_due_time(
        due_at=payload.due_at,
        due_text=payload.due_text,
        in_minutes=payload.in_minutes,
        in_hours=payload.in_hours,
    )
    item = await create_reminder(
        db,
        user.id,
        title=payload.title,
        due_at=resolved_due,
        recurrence=payload.recurrence,
    )
    return ReminderOut.model_validate(item)


@router.post("/reminders/{reminder_id}/complete", response_model=ReminderOut)
async def complete_reminder_endpoint(
    reminder_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ReminderOut:
    item = await complete_reminder(db, user.id, reminder_id=reminder_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Reminder not found")
    return ReminderOut.model_validate(item)


@router.delete("/reminders/{reminder_id}")
async def delete_reminder_endpoint(
    reminder_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, bool]:
    deleted = await delete_reminder(db, user.id, reminder_id_or_title=reminder_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Reminder not found")
    return {"deleted": True}


# ---------------------------------------------------------------------------
# Module 10: AI Insights & Proactive Assistant
# ---------------------------------------------------------------------------


@router.get("/insights", response_model=InsightsOut)
async def get_insights(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> InsightsOut:
    data = await generate_insights(db, user.id)
    return InsightsOut(**data)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Multilingual Voice Blueprint (Section 8 Contracts & Privacy Controls)
# ---------------------------------------------------------------------------


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailOut)
async def get_conversation_detail(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ConversationDetailOut:
    conv_res = await db.execute(
        select(Conversation).where(Conversation.id == conversation_id, Conversation.user_id == user.id)
    )
    conv = conv_res.scalar_one_or_none()
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    msgs = list(
        (
            await db.execute(
                select(Message)
                .where(Message.conversation_id == conversation_id)
                .order_by(Message.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    turns = list(
        (
            await db.execute(
                select(Turn)
                .where(Turn.conversation_id == conversation_id)
                .order_by(Turn.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    turn_ids = [t.id for t in turns]
    traces: list[InferenceTrace] = []
    if turn_ids:
        traces = list(
            (
                await db.execute(
                    select(InferenceTrace)
                    .where(InferenceTrace.turn_id.in_(turn_ids))
                    .order_by(InferenceTrace.created_at.asc())
                )
            )
            .scalars()
            .all()
        )

    return ConversationDetailOut(
        conversation=ConversationOut.model_validate(conv),
        messages=[ConversationMessageOut.model_validate(m) for m in msgs],
        turns=[TurnOut.model_validate(t) for t in turns],
        traces=[InferenceTraceOut.model_validate(tr) for tr in traces],
    )


@router.post("/voice/session", response_model=VoiceSessionResponse)
async def create_voice_session(
    payload: VoiceSessionRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> VoiceSessionResponse:
    settings = get_settings()
    pref = await get_or_create_voice_preference(db, user.id)

    if payload.language_mode:
        if payload.language_mode == "auto":
            pref = await update_voice_preference(db, user.id, {"input_mode": "auto"})
        elif payload.language_mode in SUPPORTED_LANGUAGES:
            pref = await update_voice_preference(
                db,
                user.id,
                {"input_mode": "preferred", "preferred_response_language": payload.language_mode},
            )

    conv: Conversation | None = None
    if payload.conversation_id:
        res = await db.execute(
            select(Conversation).where(
                Conversation.id == payload.conversation_id,
                Conversation.user_id == user.id,
            )
        )
        conv = res.scalar_one_or_none()
    if conv is None:
        conv = Conversation(user_id=user.id, title="MIRA Voice Session", channel="voice")
        db.add(conv)
        await db.commit()
        await db.refresh(conv)

    room_name = (payload.room_name or "").strip() or settings.MIRA_LIVEKIT_ROOM
    token: str | None = None
    configured = settings.livekit_configured
    msg = (
        "LiveKit credentials are not configured; voice session metadata initialized in local mode."
    )
    if configured:
        token = (
            livekit_api.AccessToken(settings.LIVEKIT_API_KEY, settings.LIVEKIT_API_SECRET)
            .with_identity(payload.participant_name)
            .with_name(payload.participant_name)
            .with_grants(
                livekit_api.VideoGrants(
                    room_join=True,
                    room=room_name,
                    can_publish=True,
                    can_subscribe=True,
                )
            )
            .to_jwt()
        )
        msg = "Multilingual voice session ready."

    return VoiceSessionResponse(
        configured=configured,
        livekit_url=settings.LIVEKIT_URL,
        room_name=room_name,
        token=token,
        conversation_id=conv.id,
        preferred_language=pref.preferred_response_language,
        input_mode=pref.input_mode,
        voice_persona=settings.MIRA_VOICE_NAME,
        message=msg,
    )


@router.post("/voice/transcribe")
async def transcribe_voice_ephemeral(
    file: UploadFile = File(...),
    language_hint: str | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    """Transcribe uploaded audio ephemerally (zero raw audio persisted)."""
    import tempfile
    from pathlib import Path

    asr = ASRRouter()
    if not asr.whisper.is_available:
        raise HTTPException(
            status_code=503,
            detail="faster-whisper is not available on this host.",
        )

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Empty audio payload.")

    suffix = Path(file.filename or "audio.wav").suffix or ".wav"
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(raw_bytes)
            tmp_path = Path(tmp.name)
        lang_arg = language_hint if language_hint in SUPPORTED_LANGUAGES else None
        event = asr.whisper.transcribe_file(tmp_path, language=lang_arg)
    finally:
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)

    pref = await get_or_create_voice_preference(db, user.id)
    decision = LanguagePolicyService().resolve(event.text, pref)
    return {
        "text_raw": decision.transcript_raw,
        "text_normalized": decision.transcript_normalized,
        "detected_language": decision.detected_language,
        "response_language": decision.response_language,
        "confidence": event.confidence,
        "model_id": event.model_id,
        "latency_ms": event.latency_ms,
        "raw_audio_retained": False,
    }


@router.get("/voice/health", response_model=VoiceHealthOut)
async def get_voice_health() -> VoiceHealthOut:
    import httpx

    settings = get_settings()
    asr_router = ASRRouter()
    tts_router = TTSRouter()

    ollama_reachable = False
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(0.4)) as client:
            resp = await client.get(f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/tags")
            ollama_reachable = resp.status_code == 200
    except Exception:
        ollama_reachable = False

    return VoiceHealthOut(
        livekit={
            "configured": settings.livekit_configured,
            "url": settings.LIVEKIT_URL,
            "room": settings.MIRA_LIVEKIT_ROOM,
            "voice_name": settings.MIRA_VOICE_NAME,
            "license": "Apache-2.0",
        },
        llm={
            "configured_provider": settings.LLM_PROVIDER,
            "gemini_configured": settings.gemini_configured,
            "gemini_model": settings.GEMINI_TEXT_MODEL,
            "ollama_base_url": settings.OLLAMA_BASE_URL,
            "ollama_model": settings.OLLAMA_MODEL,
            "ollama_reachable": ollama_reachable,
        },
        asr=asr_router.health(),
        tts=tts_router.health(),
        privacy={
            "raw_audio_retention": settings.RAW_AUDIO_RETENTION,
            "ephemeral_emotion_mode": True,
        },
        supported_languages=SUPPORTED_LANGUAGES,
    )


@router.get("/preferences/voice", response_model=VoicePreferenceOut)
async def get_voice_preference_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> VoicePreferenceOut:
    pref = await get_or_create_voice_preference(db, user.id)
    return VoicePreferenceOut.model_validate(pref)


@router.patch("/preferences/voice", response_model=VoicePreferenceOut)
async def patch_voice_preference_endpoint(
    payload: VoicePreferenceUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> VoicePreferenceOut:
    updates = payload.model_dump(exclude_none=True)
    if "input_mode" in updates and updates["input_mode"] not in {"auto", "preferred"}:
        raise HTTPException(status_code=400, detail="input_mode must be 'auto' or 'preferred'")
    if (
        "preferred_response_language" in updates
        and updates["preferred_response_language"] not in SUPPORTED_LANGUAGES
    ):
        raise HTTPException(
            status_code=400, detail="preferred_response_language must be one of en, ta, te, hi"
        )
    if "script" in updates and updates["script"] not in {"native", "roman"}:
        raise HTTPException(status_code=400, detail="script must be 'native' or 'roman'")
    if "register" in updates and updates["register"] not in {"everyday", "polite"}:
        raise HTTPException(status_code=400, detail="register must be 'everyday' or 'polite'")
    if "llm_provider" in updates and updates["llm_provider"] not in {
        "auto",
        "gemini",
        "ollama",
        "local",
    }:
        raise HTTPException(
            status_code=400, detail="llm_provider must be one of auto, gemini, ollama, local"
        )
    pref = await update_voice_preference(db, user.id, updates)
    return VoicePreferenceOut.model_validate(pref)


@router.get("/memory", response_model=list[MemoryOut])
async def list_memory_alias(
    category: str | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[MemoryOut]:
    items = await memory_service.list_memories(db, user.id, category=category)
    return [MemoryOut.model_validate(m) for m in items]


@router.post("/memory", response_model=MemoryOut, status_code=201)
async def create_memory_alias(
    payload: MemoryCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> MemoryOut:
    rec = await memory_service.save_memory(
        db, user.id, content=payload.content, category=payload.category
    )
    return MemoryOut.model_validate(rec)


@router.delete("/memory/{memory_id}")
async def delete_memory_alias(
    memory_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, bool]:
    deleted = await memory_service.delete_memory(db, user.id, memory_id=memory_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Memory not found")
    return {"deleted": True}


@router.post("/privacy/export")
async def export_privacy_data(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    return await export_user_data(db, user)


@router.post("/privacy/delete")
async def delete_privacy_data(
    payload: PrivacyDeleteRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    if payload.scope not in {"conversations_and_memory", "all"}:
        raise HTTPException(
            status_code=400, detail="scope must be 'conversations_and_memory' or 'all'"
        )
    return await delete_user_data(db, user.id, scope=payload.scope)


@router.get("/privacy/consent", response_model=list[ConsentOut])
async def get_privacy_consents(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ConsentOut]:
    records = await list_or_init_consents(db, user.id)
    return [ConsentOut.model_validate(r) for r in records]


@router.put("/privacy/consent", response_model=ConsentOut)
async def put_privacy_consent(
    payload: ConsentUpdateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ConsentOut:
    rec = await set_consent(db, user.id, purpose=payload.purpose, granted=payload.granted)
    if payload.purpose == "emotion_adaptation":
        await update_voice_preference(
            db, user.id, {"emotion_adaptation_enabled": payload.granted}
        )
    return ConsentOut.model_validate(rec)


# ---------------------------------------------------------------------------
# Personal Memory & Knowledge System v2.0 Endpoints (Appendix A)
# ---------------------------------------------------------------------------


@router.post("/conversations", response_model=ConversationOut, status_code=201)
async def create_conversation_endpoint(
    payload: ConversationCreateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ConversationOut:
    conv = Conversation(user_id=user.id, title=payload.title.strip(), channel=payload.channel)
    db.add(conv)
    await db.commit()
    await db.refresh(conv)
    return ConversationOut.model_validate(conv)


@router.post("/conversations/{conversation_id}/messages", status_code=201)
async def append_conversation_message_endpoint(
    conversation_id: str,
    payload: ConversationMessageCreateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    conv = (
        await db.execute(
            select(Conversation).where(
                Conversation.id == conversation_id, Conversation.user_id == user.id
            )
        )
    ).scalar_one_or_none()
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    msg = Message(
        conversation_id=conv.id,
        role="user",
        content=payload.content.strip(),
        intent="capture",
    )
    db.add(msg)
    await db.commit()
    await db.refresh(msg)
    evt = await enqueue_outbox_event(
        db,
        user_id=user.id,
        event_type="memory.extract_message",
        payload={"conversation_id": conv.id, "message_id": msg.id},
        idempotency_key=f"capture:{msg.id}",
    )
    return {
        "message_id": msg.id,
        "conversation_id": conv.id,
        "outbox_event_id": evt.id,
        "status": "persisted",
    }


@router.get("/conversations/{conversation_id}/context", response_model=WorkingContextOut)
async def get_conversation_working_context(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> WorkingContextOut:
    import json

    wc = await get_working_context(db, user.id, conversation_id=conversation_id)
    if wc is None:
        raise HTTPException(status_code=404, detail="Working context not found")
    return WorkingContextOut(
        id=wc.id,
        conversation_id=wc.conversation_id,
        current_goal=wc.current_goal,
        active_entities=json.loads(wc.active_entities_json or "[]"),
        current_project_id=wc.current_project_id,
        decisions=json.loads(wc.decisions_json or "[]"),
        unresolved_questions=json.loads(wc.unresolved_questions_json or "[]"),
        pending_actions=json.loads(wc.pending_actions_json or "[]"),
        last_confirmed_state=wc.last_confirmed_state,
        relevant_memory_ids=json.loads(wc.relevant_memory_ids_json or "[]"),
        source_message_ids=json.loads(wc.source_message_ids_json or "[]"),
        updated_at=wc.updated_at,
    )


@router.patch("/tasks/{task_id}", response_model=TaskOut)
async def patch_task_state_endpoint(
    task_id: str,
    payload: TaskPatchRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> TaskOut:
    try:
        updated = await update_task_state(
            db,
            user.id,
            task_id=task_id,
            new_status=payload.status,
            priority=payload.priority,
            title=payload.title,
            description=payload.description,
            completion_evidence=payload.completion_evidence,
            explicit_reopen=payload.explicit_reopen,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if updated is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return TaskOut.model_validate(updated)


@router.get("/projects/{project_id}/state", response_model=ProjectStateOut)
async def get_project_state_endpoint(
    project_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProjectStateOut:
    state = await get_project_state(db, user.id, project_id=project_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return ProjectStateOut(**state)  # type: ignore[arg-type]


@router.get("/episodes", response_model=list[EpisodeOut])
async def get_episodes_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[EpisodeOut]:
    items = await list_episodes(db, user.id)
    return [EpisodeOut.model_validate(e) for e in items]


@router.get("/routines", response_model=list[RoutineOut])
async def get_routines_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[RoutineOut]:
    items = await list_routines(db, user.id)
    return [RoutineOut.model_validate(r) for r in items]


@router.post("/routines/{routine_id}/confirm", response_model=RoutineOut)
async def confirm_routine_endpoint(
    routine_id: str,
    payload: RoutineConfirmRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> RoutineOut:
    item = await confirm_routine(db, user.id, routine_id=routine_id, approved=payload.approved)
    if item is None:
        raise HTTPException(status_code=404, detail="Routine not found")
    return RoutineOut.model_validate(item)


@router.post("/consolidation/run")
async def run_consolidation_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    return await run_consolidation(db, user.id)


@router.post("/research/jobs", response_model=ResearchJobDetailOut, status_code=201)
async def create_research_job_endpoint(
    payload: ResearchJobCreateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ResearchJobDetailOut:
    res = await run_research_job(
        db,
        user.id,
        topic=payload.topic,
        question=payload.question,
        depth=payload.depth,
        language=payload.language,
        supplied_sources=payload.supplied_sources,
    )
    return ResearchJobDetailOut(
        job=ResearchJobOut.model_validate(res["job"]),
        claims=[KnowledgeClaimOut.model_validate(c) for c in res["claims"]],  # type: ignore[attr-defined]
        sources=[KnowledgeSourceOut.model_validate(s) for s in res["sources"]],  # type: ignore[attr-defined]
    )


@router.get("/research/jobs", response_model=list[ResearchJobOut])
async def list_research_jobs_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ResearchJobOut]:
    items = await list_research_jobs(db, user.id)
    return [ResearchJobOut.model_validate(j) for j in items]


@router.get("/research/jobs/{job_id}", response_model=ResearchJobDetailOut)
async def get_research_job_endpoint(
    job_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ResearchJobDetailOut:
    detail = await get_research_job(db, user.id, job_id=job_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Research job not found")
    return ResearchJobDetailOut(
        job=ResearchJobOut.model_validate(detail["job"]),
        claims=[KnowledgeClaimOut.model_validate(c) for c in detail["claims"]],  # type: ignore[attr-defined]
        sources=[KnowledgeSourceOut.model_validate(s) for s in detail["sources"]],  # type: ignore[attr-defined]
    )


@router.post("/export")
async def export_all_user_data_alias(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    return await export_user_data(db, user)


# ---------------------------------------------------------------------------
# Daily Activity & Productivity Agent + Free MCP & Gmail Hub (Section 14)
# ---------------------------------------------------------------------------


@router.post("/captures", response_model=CaptureOut, status_code=201)
async def capture_items_endpoint(
    payload: CaptureRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> CaptureOut:
    res = await process_capture(
        db,
        user.id,
        raw_text=payload.raw_text,
        channel=payload.channel,
        explicit_scope=payload.scope,
    )
    return CaptureOut(
        capture_id=str(res["capture_id"]),
        created_tasks=[TaskOut.model_validate(t) for t in res["created_tasks"]],  # type: ignore[attr-defined]
        created_notes=[NoteOut.model_validate(n) for n in res["created_notes"]],  # type: ignore[attr-defined]
        clarifications=list(res["clarifications"]),  # type: ignore[arg-type]
    )


@router.get("/notes", response_model=list[NoteOut])
async def get_notes_endpoint(
    scope: str | None = None,
    q: str | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[NoteOut]:
    items = await list_notes(db, user.id, scope=scope, q=q)
    return [NoteOut.model_validate(n) for n in items]


@router.post("/notes", response_model=NoteOut, status_code=201)
async def create_note_endpoint(
    payload: NoteCreateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> NoteOut:
    note = await create_note(
        db,
        user.id,
        body=payload.body,
        title=payload.title,
        scope=payload.scope,
        tags=payload.tags,
        linked_task_id=payload.linked_task_id,
        linked_project_id=payload.linked_project_id,
    )
    return NoteOut.model_validate(note)


@router.post("/notes/{note_id}/to-tasks", response_model=list[TaskOut])
async def note_to_tasks_endpoint(
    note_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[TaskOut]:
    tasks = await convert_note_to_tasks(db, user.id, note_id=note_id)
    return [TaskOut.model_validate(t) for t in tasks]


@router.post("/plans/generate", response_model=DailyPlanOut)
async def generate_plan_endpoint(
    payload: PlanGenerateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> DailyPlanOut:
    plan = await generate_daily_plan(
        db,
        user.id,
        plan_date=payload.plan_date,
        work_start_hour=payload.work_start_hour,
        work_end_hour=payload.work_end_hour,
        scope=payload.scope,
    )
    return DailyPlanOut.model_validate(plan)


@router.get("/plans/today", response_model=DailyPlanOut | None)
async def get_today_plan_endpoint(
    plan_date: str | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> DailyPlanOut | None:
    plan = await get_today_plan(db, user.id, plan_date=plan_date)
    return DailyPlanOut.model_validate(plan) if plan else None


@router.post("/plans/{plan_id}/accept", response_model=DailyPlanOut)
async def accept_plan_endpoint(
    plan_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> DailyPlanOut:
    plan = await accept_plan(db, user.id, plan_id=plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Plan not found")
    return DailyPlanOut.model_validate(plan)


@router.post("/plans/blocks/{block_id}/lock", response_model=PlanBlockOut)
async def lock_plan_block_endpoint(
    block_id: str,
    payload: BlockLockRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> PlanBlockOut:
    blk = await toggle_block_lock(db, user.id, block_id=block_id, locked=payload.locked)
    if blk is None:
        raise HTTPException(status_code=404, detail="Plan block not found")
    return PlanBlockOut.model_validate(blk)


@router.get("/plans/missed")
async def get_missed_blocks_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict[str, object]]:
    return await detect_missed_blocks(db, user.id)


@router.post("/focus/start", response_model=FocusSessionOut, status_code=201)
async def start_focus_endpoint(
    payload: FocusStartRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> FocusSessionOut:
    sess = await start_focus_session(
        db, user.id, title=payload.title, task_id=payload.task_id, scope=payload.scope
    )
    return FocusSessionOut.model_validate(sess)


@router.post("/focus/{session_id}/stop", response_model=FocusSessionOut)
async def stop_focus_endpoint(
    session_id: str,
    pause_only: bool = False,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> FocusSessionOut:
    sess = await stop_focus_session(db, user.id, session_id=session_id, pause_only=pause_only)
    if sess is None:
        raise HTTPException(status_code=404, detail="Focus session not found")
    return FocusSessionOut.model_validate(sess)


@router.get("/activity/events", response_model=list[ActivityEventOut])
async def get_activity_events_endpoint(
    scope: str | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ActivityEventOut]:
    events = await list_activity_events(db, user.id, scope=scope)
    return [ActivityEventOut.model_validate(e) for e in events]


@router.get("/reports/daily")
async def get_daily_report_endpoint(
    report_date: str | None = None,
    scope: str | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    return await build_daily_report(db, user.id, report_date=report_date, scope=scope)


@router.get("/integrations/connections", response_model=list[IntegrationConnectionOut])
async def list_integrations_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[IntegrationConnectionOut]:
    conns = await list_connections(db, user.id)
    return [IntegrationConnectionOut.model_validate(c) for c in conns]


@router.post("/integrations/google/oauth/start")
async def start_google_oauth_endpoint(
    account_hint: str = "",
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    return build_google_oauth_url(user_id=user.id, account_hint=account_hint)


@router.get("/integrations/google/callback", response_model=IntegrationConnectionOut)
async def google_oauth_callback_endpoint(
    code: str,
    state: str,
    db: AsyncSession = Depends(get_db),
) -> IntegrationConnectionOut:
    try:
        conn = await complete_google_oauth_callback(db, code=code, state=state)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Google OAuth callback failed: {exc}") from exc
    return IntegrationConnectionOut.model_validate(conn)


@router.post("/integrations/google/connect-local", response_model=IntegrationConnectionOut)
async def connect_google_local_endpoint(
    payload: GoogleLocalConnectRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> IntegrationConnectionOut:
    conn = await connect_personal_gmail_local(
        db, user.id, account_email=payload.account_email, ics_url=payload.ics_url
    )
    return IntegrationConnectionOut.model_validate(conn)


@router.post("/integrations/google/sync")
async def sync_google_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    return await fetch_calendar_events(db, user.id)


@router.get("/integrations/google/gmail/digest")
async def get_gmail_digest_endpoint(
    max_results: int = 5,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    return await fetch_gmail_digest(db, user.id, max_results=max_results)


@router.get("/integrations/mcp/tools")
async def list_mcp_tools_endpoint() -> list[dict[str, object]]:
    return list_mira_mcp_tools()


@router.post("/integrations/mcp/call")
async def call_mcp_tool_endpoint(
    payload: MCPCallRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    try:
        result = await dispatch_mcp_tool(db, user.id, payload.tool_name, payload.arguments)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"tool_name": payload.tool_name, "result": result}


# ---------------------------------------------------------------------------
# Career Intelligence, Resume Tailoring & Company Prep (v1.0 Blueprint)
# ---------------------------------------------------------------------------


@router.get("/candidates/me/profile", response_model=CandidateProfileOut)
async def get_candidate_profile_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> CandidateProfileOut:
    prof = await get_or_create_candidate_profile(db, user.id, display_name=user.full_name)
    return CandidateProfileOut.model_validate(prof)


@router.patch("/candidates/me/profile", response_model=CandidateProfileOut)
async def patch_candidate_profile_endpoint(
    payload: CandidateProfilePatch,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> CandidateProfileOut:
    prof = await get_or_create_candidate_profile(db, user.id, display_name=user.full_name)
    if payload.display_name is not None:
        prof.display_name = payload.display_name
    if payload.headline is not None:
        prof.headline = payload.headline
    if payload.summary is not None:
        prof.summary = payload.summary
    if payload.target_roles is not None:
        prof.target_roles_json = json.dumps(payload.target_roles)
    await db.commit()
    await db.refresh(prof)
    return CandidateProfileOut.model_validate(prof)


@router.get("/career/resumes", response_model=list[ResumeVersionOut])
async def list_resumes_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ResumeVersionOut]:
    rows = list(
        (
            await db.execute(
                select(ResumeVersion)
                .where(ResumeVersion.user_id == user.id)
                .order_by(ResumeVersion.version.desc())
            )
        )
        .scalars()
        .all()
    )
    return [ResumeVersionOut.model_validate(r) for r in rows]


@router.post("/career/resumes/upload", status_code=201)
async def upload_resume_endpoint(
    file: UploadFile = File(...),
    title: str | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    raw_bytes = await file.read()
    res = await ingest_resume(
        db,
        user.id,
        filename=file.filename or "resume.txt",
        raw_bytes=raw_bytes,
        title=title,
    )
    rv = res["resume_version"]
    return {
        "resume_version": ResumeVersionOut.model_validate(rv).model_dump(mode="json"),
        "audit": res["audit"],
    }


@router.post("/career/resumes/import-text", status_code=201)
async def import_resume_text_endpoint(
    payload: ResumeImportTextRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    res = await ingest_resume(
        db,
        user.id,
        filename=payload.filename,
        raw_bytes=payload.raw_text.encode("utf-8"),
        title=payload.title,
    )
    rv = res["resume_version"]
    return {
        "resume_version": ResumeVersionOut.model_validate(rv).model_dump(mode="json"),
        "audit": res["audit"],
    }


@router.post("/career/resumes/{resume_id}/analyse")
async def analyse_resume_endpoint(
    resume_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    res = await analyse_resume_version(db, user.id, resume_id)
    if res is None:
        raise HTTPException(status_code=404, detail="Resume version not found")
    rv = res["resume_version"]
    return {
        "resume_version": ResumeVersionOut.model_validate(rv).model_dump(mode="json"),
        "audit": res["audit"],
    }


@router.get("/career/job-descriptions", response_model=list[JDOut])
async def list_jds_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[JDOut]:
    rows = list(
        (
            await db.execute(
                select(JobDescription)
                .where(JobDescription.user_id == user.id)
                .order_by(JobDescription.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return [JDOut.model_validate(j) for j in rows]


@router.post("/career/job-descriptions", response_model=JDOut, status_code=201)
async def create_jd_endpoint(
    payload: JDCreateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> JDOut:
    jd = await create_job_description(
        db,
        user.id,
        role=payload.role,
        raw_text=payload.raw_text,
        company=payload.company,
        location=payload.location,
        seniority=payload.seniority,
    )
    return JDOut.model_validate(jd)


@router.post("/career/matches", response_model=MatchOut, status_code=201)
async def match_resume_endpoint(
    payload: MatchRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> MatchOut:
    assessment = await match_resume_to_jd(
        db, user.id, resume_version_id=payload.resume_version_id, jd_id=payload.jd_id
    )
    if assessment is None:
        raise HTTPException(status_code=404, detail="Resume version or Job Description not found")
    return MatchOut.model_validate(assessment)


@router.get("/career/resumes/{resume_id}/changes", response_model=list[ResumeChangeOut])
async def list_resume_changes_endpoint(
    resume_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ResumeChangeOut]:
    rows = list(
        (
            await db.execute(
                select(ResumeChange)
                .where(ResumeChange.resume_version_id == resume_id, ResumeChange.user_id == user.id)
                .order_by(ResumeChange.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return [ResumeChangeOut.model_validate(c) for c in rows]


@router.post("/career/resumes/{resume_id}/tailor", response_model=list[ResumeChangeOut])
async def tailor_resume_endpoint(
    resume_id: str,
    payload: TailorRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ResumeChangeOut]:
    changes = await propose_tailoring(
        db, user.id, resume_version_id=resume_id, jd_id=payload.jd_id
    )
    if not changes:
        # Either resume/JD missing or zero evidence-backed improvements needed; verify presence
        rv = (
            await db.execute(
                select(ResumeVersion).where(
                    ResumeVersion.id == resume_id, ResumeVersion.user_id == user.id
                )
            )
        ).scalar_one_or_none()
        if rv is None:
            raise HTTPException(status_code=404, detail="Resume version not found")
    return [ResumeChangeOut.model_validate(c) for c in changes]


@router.post("/career/changes/{change_id}/decide", response_model=ResumeChangeOut)
async def decide_resume_change_endpoint(
    change_id: str,
    payload: ChangeDecisionRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ResumeChangeOut:
    ch = await decide_resume_change(db, user.id, change_id=change_id, approved=payload.approved)
    if ch is None:
        raise HTTPException(status_code=404, detail="Resume change not found")
    return ResumeChangeOut.model_validate(ch)


@router.get("/career/resumes/{resume_id}/export-docx")
async def export_resume_docx_endpoint(
    resume_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    data = await export_tailored_docx(db, user.id, resume_version_id=resume_id)
    if data is None:
        raise HTTPException(status_code=404, detail="Resume version not found")
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="tailored-resume-{resume_id[:8]}.docx"'},
    )


@router.post("/career/company-prep")
async def company_prep_endpoint(
    payload: CompanyPrepRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    return await run_company_prep(
        db,
        user.id,
        company=payload.company,
        role=payload.role,
        jd_text=payload.jd_text,
        supplied_sources=payload.supplied_sources,
    )


# ---------------------------------------------------------------------------
# Strictly Read-Only Codebase & Runtime Self-Diagnostics
# ---------------------------------------------------------------------------


@router.post("/diagnostics/search")
async def diagnostics_search_endpoint(
    payload: DiagnosticsSearchRequest,
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    return search_source_code(query=payload.query, folder=payload.folder)


@router.post("/diagnostics/read")
async def diagnostics_read_endpoint(
    payload: DiagnosticsReadRequest,
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    return read_source_file(
        relative_path=payload.path,
        start_line=payload.start_line,
        end_line=payload.end_line,
    )


@router.post("/diagnostics/inspect")
async def diagnostics_inspect_endpoint(
    payload: DiagnosticsInspectRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    return await diagnose_issue(db, user.id, issue_query=payload.issue)
