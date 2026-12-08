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
from app.modules.automation.supervisor import (
    create_automation_task,
    create_template,
    decide_automation_approval,
    generate_typed_plan,
    get_run_detail,
    grant_domain_permission,
    list_audit_events,
    list_automation_tasks,
    list_domain_permissions,
    list_runs_for_user,
    list_templates,
    revoke_domain_permission,
    start_automation_run,
    update_run_control,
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
from app.modules.desktop.service import (
    capture_and_ocr_safe,
    capture_screen_safe,
    complete_extension_command,
    decide_desktop_action,
    enqueue_extension_command,
    find_control_safe,
    get_active_window_safe,
    get_desktop_capabilities_summary,
    get_extension_active_tab,
    get_synced_extension_tabs,
    inspect_controls_safe,
    is_emergency_stopped,
    list_desktop_approvals,
    list_desktop_audit,
    list_extension_commands,
    list_windows_safe,
    open_app_safe,
    poll_next_extension_command,
    propose_desktop_action,
    resume_desktop_automation,
    save_extension_active_tab,
    save_extension_tabs_sync,
    switch_window_safe,
    trigger_emergency_stop,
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
from app.modules.insights.copilot import (
    capture_work_activity,
    compute_and_list_ranked_insights,
    confirm_work_report,
    create_claim,
    generate_work_report,
    get_work_report,
    list_blockers,
    list_claims,
    list_work_activities,
    list_work_reports,
    render_report_docx,
    submit_insight_feedback,
    update_blocker,
    update_claim,
    update_work_activity,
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
    approve_or_update_roadmap,
    create_learning_goal,
    delete_learning_goal,
    discover_learning_resources,
    explain_topic_for_user,
    generate_hands_on_lab,
    get_learning_companion_brief,
    get_learning_goal,
    get_or_create_learner_profile,
    list_learning_goals,
    log_learning_progress,
    record_learning_checkpoint,
    update_learner_profile,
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
from app.modules.projects.delivery_copilot import (
    answer_delivery_question,
    compute_project_intelligence,
    decide_task_assignment,
    generate_audience_update,
    generate_technical_doc,
    ingest_github_event,
    list_audit_logs,
    list_team_members,
    recommend_task_assignment,
    run_code_assistance,
    sync_local_git_activity,
    upsert_team_member,
)
from app.modules.projects.service import (
    add_milestone,
    create_project,
    get_project_state,
    list_projects,
    toggle_milestone,
)
from app.modules.registry import PRD_MODULES
from app.modules.reminders.copilot import (
    create_event_proposal,
    create_followup_rule,
    decide_scheduling_approval,
    evaluate_followup_rule,
    find_availability_slots,
    get_or_create_scheduling_preference,
    get_scheduling_metrics_and_deliveries,
    interpret_schedule_request,
    list_scheduling_approvals,
    snooze_reminder,
    update_reminder_fields,
    update_scheduling_preference,
)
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
    AchievementClaimCreate,
    AchievementClaimOut,
    AchievementClaimPatch,
    ActivityCreate,
    ActivityEventOut,
    ActivityOut,
    ActivitySummaryOut,
    ApprovalDecisionRequest,
    AssignmentDecisionRequest,
    AssignmentRecommendationOut,
    AssistantInterpretRequest,
    AudienceStatusRequest,
    AuthResponse,
    AutomationAuditEventOut,
    AutomationConfirmRequest,
    AutomationLogOut,
    AutomationRequest,
    AutomationTemplateCreate,
    AutomationTemplateOut,
    AvailabilityRequest,
    BlockLockRequest,
    CandidateProfileOut,
    CandidateProfilePatch,
    CaptureOut,
    CaptureRequest,
    ChangeDecisionRequest,
    ChatRequest,
    ChatResponse,
    CodeAssistRequest,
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
    DeliveryAuditLogOut,
    DeliveryQuestionRequest,
    DesktopActionApprovalOut,
    DesktopActionDecisionRequest,
    DesktopActionProposeRequest,
    DesktopAuditEventOut,
    DesktopCaptureRequest,
    DesktopFindControlRequest,
    DesktopOpenAppRequest,
    DesktopWindowSwitchRequest,
    DiagnosticsInspectRequest,
    DiagnosticsReadRequest,
    DiagnosticsSearchRequest,
    DocumentOut,
    DomainPermissionCreate,
    DomainPermissionOut,
    EpisodeOut,
    EventProposalCreate,
    EventProposalOut,
    ExtensionActiveTabIn,
    ExtensionActiveTabOut,
    ExtensionCommandCompleteIn,
    ExtensionCommandIn,
    ExtensionCommandOut,
    ExtensionTabItem,
    ExtensionTabsListOut,
    ExtensionTabsSyncIn,
    FocusSessionOut,
    FocusStartRequest,
    FollowupEvaluateRequest,
    FollowupRuleCreate,
    FollowupRuleOut,
    GitHubEventIngestRequest,
    GoogleLocalConnectRequest,
    InferenceTraceOut,
    InsightFeedbackRequest,
    InsightsOut,
    IntegrationConnectionOut,
    InterviewAnswerSubmit,
    InterviewOut,
    InterviewStartRequest,
    JDCreateRequest,
    JDOut,
    KnowledgeClaimOut,
    KnowledgeSourceOut,
    LearnerProfileOut,
    LearnerProfileUpdate,
    LearningCheckpointRequest,
    LearningExplainRequest,
    LearningGoalCreate,
    LearningGoalOut,
    LearningLabRequest,
    LearningProgressCreate,
    LearningResearchRequest,
    LearningResourceOut,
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
    ProactiveInsightOut,
    ProjectCreate,
    ProjectOut,
    ProjectStateOut,
    RegisterRequest,
    ReminderCreate,
    ReminderOut,
    ReminderSnoozeRequest,
    ReminderUpdateRequest,
    ReportGenerateRequest,
    ResearchJobCreateRequest,
    ResearchJobDetailOut,
    ResearchJobOut,
    ResumeChangeOut,
    ResumeImportTextRequest,
    ResumeVersionOut,
    RoadmapApproveRequest,
    RoutineConfirmRequest,
    RoutineOut,
    SchedulingApprovalDecision,
    SchedulingPreferenceOut,
    SchedulingPreferenceUpdate,
    SupervisedRunCreate,
    SupervisedTaskCreate,
    SupervisedTaskOut,
    TailorRequest,
    TaskCreate,
    TaskOut,
    TaskPatchRequest,
    TaskScopePatchRequest,
    TeamMemberOut,
    TeamMemberUpsert,
    TechDocGenerateRequest,
    TurnOut,
    UserOut,
    VoiceHealthOut,
    VoicePreferenceOut,
    VoicePreferenceUpdate,
    VoiceSessionRequest,
    VoiceSessionResponse,
    VoiceTokenRequest,
    VoiceTokenResponse,
    WorkActivityCreateRequest,
    WorkActivityOut,
    WorkActivityPatchRequest,
    WorkBlockerOut,
    WorkBlockerPatchRequest,
    WorkingContextOut,
    WorkReportOut,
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


@router.get("/shell/state")
async def get_desktop_shell_state(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    """Companion snapshot for the Tauri overlay. Safe to poll; does not capture the screen."""
    stopped, reason = is_emergency_stopped(user.id)
    rows = await list_desktop_approvals(db, user.id, limit=20)
    pending = sum(1 for r in rows if r.status == "pending")
    overlay_state = "WAITING_FOR_APPROVAL" if pending else ("INTERRUPTED" if stopped else "IDLE")
    return {
        "ok": True,
        "backend": "RUNNING",
        "emergency_stopped": stopped,
        "emergency_stop_reason": reason,
        "pending_approvals": pending,
        "overlay_state": overlay_state,
        "shell_offline_safe": True,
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


@router.get("/learning/profile", response_model=LearnerProfileOut)
async def get_learner_profile_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> LearnerProfileOut:
    prof = await get_or_create_learner_profile(db, user.id)
    return LearnerProfileOut.model_validate(prof)


@router.put("/learning/profile", response_model=LearnerProfileOut)
async def update_learner_profile_endpoint(
    payload: LearnerProfileUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> LearnerProfileOut:
    prof = await update_learner_profile(
        db,
        user.id,
        role=payload.role,
        experience_years=payload.experience_years,
        primary_tools=payload.primary_tools,
        preferred_style=payload.preferred_style,
        daily_study_minutes=payload.daily_study_minutes,
        cost_preference=payload.cost_preference,
        quiet_hours=payload.quiet_hours,
        consent_calendar=payload.consent_calendar,
    )
    return LearnerProfileOut.model_validate(prof)


@router.get("/learning/companion")
async def get_learning_companion_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    return await get_learning_companion_brief(db, user.id)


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
        db,
        user.id,
        topic=payload.topic,
        target_days=payload.target_days,
        target_outcome=payload.target_outcome,
        current_level=payload.current_level,
        daily_minutes=payload.daily_minutes,
        cost_preference=payload.cost_preference,
        include_live_search=payload.include_live_search,
    )
    return LearningGoalOut.model_validate(goal)


@router.post("/learning/goals/{goal_id}/approve", response_model=LearningGoalOut)
async def approve_goal_roadmap_endpoint(
    goal_id: str,
    payload: RoadmapApproveRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> LearningGoalOut:
    goal = await approve_or_update_roadmap(
        db,
        user.id,
        goal_id=goal_id,
        approved=payload.approved,
        target_days=payload.target_days,
        reminder_enabled=payload.reminder_enabled,
    )
    if goal is None:
        raise HTTPException(status_code=404, detail="Learning goal not found")
    return LearningGoalOut.model_validate(goal)


@router.get("/learning/goals/{goal_id}/resources", response_model=list[LearningResourceOut])
async def list_goal_resources_endpoint(
    goal_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[LearningResourceOut]:
    goal = await get_learning_goal(db, user.id, goal_id)
    if goal is None:
        raise HTTPException(status_code=404, detail="Learning goal not found")
    return [LearningResourceOut.model_validate(r) for r in goal.resources]


@router.post("/learning/goals/{goal_id}/research", response_model=list[LearningResourceOut])
async def research_goal_resources_endpoint(
    goal_id: str,
    payload: LearningResearchRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[LearningResourceOut]:
    items = await discover_learning_resources(
        db, user.id, goal_id=goal_id, include_live_search=payload.include_live_search
    )
    if not items and (await get_learning_goal(db, user.id, goal_id)) is None:
        raise HTTPException(status_code=404, detail="Learning goal not found")
    return [LearningResourceOut.model_validate(r) for r in items]


@router.post("/learning/goals/{goal_id}/explain")
async def explain_goal_concept_endpoint(
    goal_id: str,
    payload: LearningExplainRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    res = await explain_topic_for_user(
        db, user.id, goal_id=goal_id, concept=payload.concept, depth=payload.depth
    )
    if res is None:
        raise HTTPException(status_code=404, detail="Learning goal not found")
    return res


@router.post("/learning/goals/{goal_id}/lab")
async def generate_goal_lab_endpoint(
    goal_id: str,
    payload: LearningLabRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    res = await generate_hands_on_lab(
        db, user.id, goal_id=goal_id, focus_topic=payload.focus_topic
    )
    if res is None:
        raise HTTPException(status_code=404, detail="Learning goal not found")
    return res


@router.post("/learning/goals/{goal_id}/checkpoint", response_model=LearningGoalOut)
async def checkpoint_goal_endpoint(
    goal_id: str,
    payload: LearningCheckpointRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> LearningGoalOut:
    goal = await record_learning_checkpoint(
        db,
        user.id,
        goal_id=goal_id,
        note=payload.note,
        milestone_step=payload.milestone_step,
        evidence_type=payload.evidence_type,
        minutes_spent=payload.minutes_spent,
        progress_delta=payload.progress_delta,
        next_step=payload.next_step,
        blocker_note=payload.blocker_note,
        schedule_friendly_reminder=payload.schedule_friendly_reminder,
    )
    if goal is None:
        raise HTTPException(status_code=404, detail="Learning goal not found")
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


@router.delete("/learning/goals/{goal_id}")
async def delete_goal_endpoint(
    goal_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, bool]:
    ok = await delete_learning_goal(db, user.id, goal_id=goal_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Learning goal not found")
    return {"deleted": True}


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
        business_outcome=payload.business_outcome,
        sprint_name=payload.sprint_name,
        start_date=payload.start_date,
        deadline=payload.deadline,
        budget_notes=payload.budget_notes,
        epics=payload.epics,
    )
    return ProjectOut.model_validate(proj)


@router.get("/projects/team", response_model=list[TeamMemberOut])
async def get_delivery_team(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[TeamMemberOut]:
    rows = await list_team_members(db, user.id)
    return [TeamMemberOut.model_validate(r) for r in rows]


@router.put("/projects/team", response_model=TeamMemberOut)
async def upsert_delivery_team_member(
    payload: TeamMemberUpsert,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> TeamMemberOut:
    row = await upsert_team_member(
        db,
        user.id,
        name=payload.name,
        role=payload.role,
        skills=payload.skills,
        experience_level=payload.experience_level,
        sprint_capacity_hours=payload.sprint_capacity_hours,
        assigned_hours=payload.assigned_hours,
        availability_status=payload.availability_status,
        domain_tags=payload.domain_tags,
        github_username=payload.github_username,
    )
    return TeamMemberOut.model_validate(row)


@router.get("/projects/{project_id}/intelligence")
async def get_project_intelligence_endpoint(
    project_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    intel = await compute_project_intelligence(db, user.id, project_id)
    if intel is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return intel


@router.post(
    "/projects/{project_id}/tasks/{task_id}/recommend-assignee",
    response_model=AssignmentRecommendationOut,
)
async def recommend_project_assignee_endpoint(
    project_id: str,
    task_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AssignmentRecommendationOut:
    rec = await recommend_task_assignment(db, user.id, project_id, task_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Project, task, or available team member not found")
    return AssignmentRecommendationOut.model_validate(rec)


@router.post(
    "/projects/recommendations/{recommendation_id}/decide",
    response_model=AssignmentRecommendationOut,
)
async def decide_project_assignee_endpoint(
    recommendation_id: str,
    payload: AssignmentDecisionRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AssignmentRecommendationOut:
    rec = await decide_task_assignment(
        db,
        user.id,
        recommendation_id,
        approved=payload.approved,
        override_assignee=payload.override_assignee,
        decided_by=user.full_name or user.email,
    )
    if rec is None:
        raise HTTPException(status_code=404, detail="Recommendation not found")
    return AssignmentRecommendationOut.model_validate(rec)


@router.post("/projects/{project_id}/github/events")
async def ingest_project_github_event_endpoint(
    project_id: str,
    payload: GitHubEventIngestRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    res = await ingest_github_event(
        db,
        user.id,
        project_id,
        event_type=payload.event_type,
        payload=payload.model_dump(),
    )
    if res is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return res


@router.post("/projects/{project_id}/github/sync-local")
async def sync_project_local_git_endpoint(
    project_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    res = await sync_local_git_activity(db, user.id, project_id)
    if res is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return res


@router.post("/projects/{project_id}/status-update")
async def generate_project_status_update_endpoint(
    project_id: str,
    payload: AudienceStatusRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    res = await generate_audience_update(db, user.id, project_id, audience=payload.audience)
    if res is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return res


@router.post("/projects/{project_id}/docs/generate")
async def generate_project_tech_doc_endpoint(
    project_id: str,
    payload: TechDocGenerateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    res = await generate_technical_doc(
        db, user.id, project_id, doc_type=payload.doc_type, focus_query=payload.focus_query
    )
    if res is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return res


@router.post("/projects/{project_id}/code-assist")
async def project_code_assist_endpoint(
    project_id: str,
    payload: CodeAssistRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    res = await run_code_assistance(
        db, user.id, project_id, mode=payload.mode, prompt=payload.prompt, file_path=payload.file_path
    )
    if res is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return res


@router.post("/projects/{project_id}/ask")
async def ask_project_delivery_copilot_endpoint(
    project_id: str,
    payload: DeliveryQuestionRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    res = await answer_delivery_question(db, user.id, project_id, question=payload.question)
    if res is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return res


@router.get("/projects/{project_id}/audit", response_model=list[DeliveryAuditLogOut])
async def get_project_delivery_audit_endpoint(
    project_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[DeliveryAuditLogOut]:
    rows = await list_audit_logs(db, user.id, project_id)
    return [DeliveryAuditLogOut.model_validate(r) for r in rows]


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
        ticket_key=payload.ticket_key,
        task_type=payload.task_type,
        required_skills=payload.required_skills,
        assignee_name=payload.assignee_name,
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


@router.get("/automation/permissions/domains", response_model=list[DomainPermissionOut])
async def get_domain_permissions_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[DomainPermissionOut]:
    rows = await list_domain_permissions(db, user.id)
    return [DomainPermissionOut.model_validate(r) for r in rows]


@router.put("/automation/permissions/domains", response_model=DomainPermissionOut)
async def put_domain_permission_endpoint(
    payload: DomainPermissionCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> DomainPermissionOut:
    row = await grant_domain_permission(
        db,
        user.id,
        domain=payload.domain,
        permission_level=payload.permission_level,
        days_valid=payload.days_valid,
    )
    return DomainPermissionOut.model_validate(row)


@router.delete("/automation/permissions/domains/{permission_id}")
async def delete_domain_permission_endpoint(
    permission_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, bool]:
    ok = await revoke_domain_permission(db, user.id, permission_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Domain permission not found")
    return {"revoked": True}


@router.get("/automation/tasks", response_model=list[SupervisedTaskOut])
async def list_supervised_tasks_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[SupervisedTaskOut]:
    rows = await list_automation_tasks(db, user.id)
    return [SupervisedTaskOut.model_validate(r) for r in rows]


@router.post("/automation/tasks", response_model=SupervisedTaskOut, status_code=201)
async def create_supervised_task_endpoint(
    payload: SupervisedTaskCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> SupervisedTaskOut:
    row = await create_automation_task(
        db,
        user.id,
        title=payload.title,
        instruction=payload.instruction,
        mode=payload.mode,
        domains=payload.domains,
        output_schema=payload.output_schema,
        limits=payload.limits,
    )
    return SupervisedTaskOut.model_validate(row)


@router.post("/automation/tasks/{task_id}/plan")
async def generate_supervised_plan_endpoint(
    task_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    res = await generate_typed_plan(db, user.id, task_id)
    if res is None:
        raise HTTPException(status_code=404, detail="Automation task not found")
    return res


@router.post("/automation/tasks/{task_id}/runs")
async def start_supervised_run_endpoint(
    task_id: str,
    payload: SupervisedRunCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    try:
        res = await start_automation_run(db, user.id, task_id, idempotency_key=payload.idempotency_key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if res is None:
        raise HTTPException(status_code=404, detail="Automation task not found")
    return res


@router.get("/automation/runs")
async def list_supervised_runs_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict[str, object]]:
    runs = await list_runs_for_user(db, user.id)
    return [
        {
            "run_id": r.id,
            "task_id": r.task_id,
            "status": r.status,
            "current_step": r.current_step,
            "report_summary": r.report_summary,
            "created_at": r.created_at.isoformat(),
        }
        for r in runs
    ]


@router.get("/automation/runs/{run_id}")
async def get_supervised_run_endpoint(
    run_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    res = await get_run_detail(db, user.id, run_id)
    if res is None:
        raise HTTPException(status_code=404, detail="Automation run not found")
    return res


@router.get("/automation/runs/{run_id}/events")
async def get_supervised_run_events_endpoint(
    run_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict[str, object]]:
    res = await get_run_detail(db, user.id, run_id)
    if res is None:
        raise HTTPException(status_code=404, detail="Automation run not found")
    return list(res["events"])  # type: ignore[arg-type]


@router.get("/automation/runs/{run_id}/artifacts")
async def get_supervised_run_artifacts_endpoint(
    run_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict[str, object]]:
    res = await get_run_detail(db, user.id, run_id)
    if res is None:
        raise HTTPException(status_code=404, detail="Automation run not found")
    return list(res["artifacts"])  # type: ignore[arg-type]


@router.post("/automation/approvals/{approval_id}/decision")
async def decide_supervised_approval_endpoint(
    approval_id: str,
    payload: ApprovalDecisionRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    try:
        return await decide_automation_approval(
            db,
            user.id,
            approval_id,
            decision=payload.decision,
            action_fingerprint=payload.action_fingerprint,
            comment=payload.comment,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/automation/runs/{run_id}/{control_action}")
async def control_supervised_run_endpoint(
    run_id: str,
    control_action: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    if control_action not in {"pause", "resume", "cancel"}:
        raise HTTPException(status_code=400, detail="Unsupported control action")
    res = await update_run_control(db, user.id, run_id, control_action)
    if res is None:
        raise HTTPException(status_code=404, detail="Automation run not found")
    return res


@router.get("/automation/templates", response_model=list[AutomationTemplateOut])
async def list_automation_templates_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[AutomationTemplateOut]:
    rows = await list_templates(db, user.id)
    return [AutomationTemplateOut.model_validate(r) for r in rows]


@router.post("/automation/templates", response_model=AutomationTemplateOut, status_code=201)
async def create_automation_template_endpoint(
    payload: AutomationTemplateCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AutomationTemplateOut:
    try:
        row = await create_template(
            db,
            user.id,
            name=payload.name,
            mode=payload.mode,
            allowed_domains=payload.allowed_domains,
            extract_schema=payload.extract_schema,
            schedule_cron=payload.schedule_cron,
            timezone=payload.timezone,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return AutomationTemplateOut.model_validate(row)


@router.get("/automation/audit", response_model=list[AutomationAuditEventOut])
async def list_automation_audit_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[AutomationAuditEventOut]:
    rows = await list_audit_events(db, user.id)
    return [AutomationAuditEventOut.model_validate(r) for r in rows]


@router.post("/automation/extension/active-tab", response_model=ExtensionActiveTabOut, status_code=201)
async def report_extension_active_tab_endpoint(
    payload: ExtensionActiveTabIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ExtensionActiveTabOut:
    row = await save_extension_active_tab(
        db,
        user.id,
        tab_url=payload.tab_url,
        title=payload.title,
        selected_text=payload.selected_text,
        controls=payload.controls,
        browser_name=payload.browser_name,
    )
    return ExtensionActiveTabOut.model_validate(row)


@router.get("/automation/extension/active-tab", response_model=ExtensionActiveTabOut | None)
async def get_extension_active_tab_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ExtensionActiveTabOut | None:
    row = await get_extension_active_tab(db, user.id)
    return ExtensionActiveTabOut.model_validate(row) if row is not None else None


@router.post("/automation/extension/tabs-sync", response_model=ExtensionActiveTabOut, status_code=201)
async def sync_extension_tabs_endpoint(
    payload: ExtensionTabsSyncIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ExtensionActiveTabOut:
    row = await save_extension_tabs_sync(
        db,
        user.id,
        browser_name=payload.browser_name,
        active_tab_url=payload.active_tab_url,
        active_title=payload.active_title,
        selected_text=payload.selected_text,
        controls=payload.controls,
        tabs=[t.model_dump() for t in payload.tabs],
    )
    return ExtensionActiveTabOut.model_validate(row)


@router.get("/automation/extension/tabs", response_model=ExtensionTabsListOut)
async def list_extension_tabs_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ExtensionTabsListOut:
    data = await get_synced_extension_tabs(db, user.id)
    snap = data["active_snapshot"]
    return ExtensionTabsListOut(
        active_snapshot=ExtensionActiveTabOut.model_validate(snap) if snap is not None else None,
        tabs=[ExtensionTabItem(**t) for t in data["tabs"] if t.get("url")],
    )


def _ext_cmd_out(row: object) -> ExtensionCommandOut:
    return ExtensionCommandOut(
        id=row.id,  # type: ignore[attr-defined]
        command_type=row.command_type,  # type: ignore[attr-defined]
        payload=json.loads(row.payload_json or "{}"),  # type: ignore[attr-defined]
        status=row.status,  # type: ignore[attr-defined]
        result=json.loads(row.result_json or "{}"),  # type: ignore[attr-defined]
        created_at=row.created_at,  # type: ignore[attr-defined]
        completed_at=row.completed_at,  # type: ignore[attr-defined]
    )


@router.post("/automation/extension/commands", response_model=ExtensionCommandOut, status_code=201)
async def enqueue_extension_command_endpoint(
    payload: ExtensionCommandIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ExtensionCommandOut:
    try:
        row = await enqueue_extension_command(
            db,
            user.id,
            command_type=payload.command_type,
            payload=payload.payload,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return _ext_cmd_out(row)


@router.get("/automation/extension/commands", response_model=list[ExtensionCommandOut])
async def list_extension_commands_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ExtensionCommandOut]:
    rows = await list_extension_commands(db, user.id)
    return [_ext_cmd_out(r) for r in rows]


@router.get("/automation/extension/commands/next", response_model=ExtensionCommandOut | None)
async def poll_next_extension_command_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ExtensionCommandOut | None:
    row = await poll_next_extension_command(db, user.id)
    return _ext_cmd_out(row) if row is not None else None


@router.post("/automation/extension/commands/{command_id}/complete", response_model=ExtensionCommandOut)
async def complete_extension_command_endpoint(
    command_id: str,
    payload: ExtensionCommandCompleteIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ExtensionCommandOut:
    try:
        row = await complete_extension_command(
            db,
            user.id,
            command_id=command_id,
            ok=payload.ok,
            result=payload.result,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _ext_cmd_out(row)


@router.get("/desktop/capabilities")
async def get_desktop_capabilities_endpoint(
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    return get_desktop_capabilities_summary(user.id)


@router.get("/desktop/windows")
async def list_desktop_windows_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict[str, object]]:
    return await list_windows_safe(db, user.id)


@router.get("/desktop/active-window")
async def get_active_window_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    return await get_active_window_safe(db, user.id)


@router.post("/desktop/capture")
async def capture_desktop_screen_endpoint(
    payload: DesktopCaptureRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    return await capture_screen_safe(db, user.id, window_title=payload.window_title)


@router.post("/desktop/ocr")
async def ocr_desktop_screen_endpoint(
    payload: DesktopCaptureRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    return await capture_and_ocr_safe(db, user.id, window_title=payload.window_title)


@router.post("/desktop/switch-window")
async def switch_desktop_window_endpoint(
    payload: DesktopWindowSwitchRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    return await switch_window_safe(db, user.id, window_title=payload.window_title)


@router.post("/desktop/open-app")
async def open_desktop_app_endpoint(
    payload: DesktopOpenAppRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    res = await open_app_safe(db, user.id, app_name=payload.app_name)
    appr = res.get("approval")
    if appr is not None:
        return {
            **res,
            "approval": DesktopActionApprovalOut.model_validate(appr).model_dump(),
        }
    return res


@router.post("/desktop/inspect")
async def inspect_desktop_controls_endpoint(
    payload: DesktopCaptureRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    return await inspect_controls_safe(db, user.id, window_title=payload.window_title)


@router.post("/desktop/find-control")
async def find_desktop_control_endpoint(
    payload: DesktopFindControlRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    return await find_control_safe(
        db,
        user.id,
        name=payload.name,
        role=payload.role,
        window_title=payload.window_title,
    )


@router.post("/desktop/actions", response_model=DesktopActionApprovalOut, status_code=201)
async def propose_desktop_action_endpoint(
    payload: DesktopActionProposeRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> DesktopActionApprovalOut:
    try:
        row = await propose_desktop_action(
            db,
            user.id,
            action=payload.action,
            window_title=payload.window_title,
            process_name=payload.process_name,
            target_name=payload.target_name,
            target_role=payload.target_role,
            target_source=payload.target_source,
            bounds=payload.bounds,
            value=payload.value,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return DesktopActionApprovalOut.model_validate(row)


@router.get("/desktop/approvals", response_model=list[DesktopActionApprovalOut])
async def list_desktop_approvals_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[DesktopActionApprovalOut]:
    rows = await list_desktop_approvals(db, user.id)
    return [DesktopActionApprovalOut.model_validate(r) for r in rows]


@router.post("/desktop/approvals/{approval_id}/decide", response_model=DesktopActionApprovalOut)
async def decide_desktop_action_endpoint(
    approval_id: str,
    payload: DesktopActionDecisionRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> DesktopActionApprovalOut:
    try:
        row = await decide_desktop_action(
            db,
            user.id,
            approval_id=approval_id,
            approved=payload.approved,
            action_fingerprint=payload.action_fingerprint,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return DesktopActionApprovalOut.model_validate(row)


@router.post("/desktop/emergency-stop")
async def emergency_stop_desktop_endpoint(
    reason: str = "User triggered emergency stop",
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    return await trigger_emergency_stop(db, user.id, reason=reason)


@router.post("/desktop/resume")
async def resume_desktop_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    return await resume_desktop_automation(db, user.id)


@router.get("/desktop/audit", response_model=list[DesktopAuditEventOut])
async def list_desktop_audit_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[DesktopAuditEventOut]:
    rows = await list_desktop_audit(db, user.id)
    return [DesktopAuditEventOut.model_validate(r) for r in rows]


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
        tz_name=payload.timezone_iana,
    )
    item = await create_reminder(
        db,
        user.id,
        title=payload.title,
        due_at=resolved_due,
        recurrence=payload.recurrence,
        reminder_type=payload.reminder_type,
        timezone_iana=payload.timezone_iana,
        rrule=payload.rrule,
        priority=payload.priority,
        related_task_id=payload.related_task_id,
        related_event_id=payload.related_event_id,
        channels=payload.channels,
        escalation_enabled=payload.escalation_enabled,
    )
    return ReminderOut.model_validate(item)


@router.patch("/reminders/{reminder_id}", response_model=ReminderOut)
async def update_reminder_endpoint(
    reminder_id: str,
    payload: ReminderUpdateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ReminderOut:
    item = await update_reminder_fields(
        db,
        user.id,
        reminder_id,
        title=payload.title,
        due_at=payload.due_at,
        recurrence=payload.recurrence,
        rrule=payload.rrule,
        priority=payload.priority,
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Reminder not found")
    return ReminderOut.model_validate(item)


@router.post("/reminders/{reminder_id}/snooze", response_model=ReminderOut)
async def snooze_reminder_endpoint(
    reminder_id: str,
    payload: ReminderSnoozeRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ReminderOut:
    item = await snooze_reminder(
        db, user.id, reminder_id, snooze_minutes=payload.snooze_minutes
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Reminder not found")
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


@router.post("/assistant/interpret")
async def interpret_scheduling_endpoint(
    payload: AssistantInterpretRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    return await interpret_schedule_request(
        db, user.id, message=payload.message, timezone_name=payload.timezone
    )


@router.get("/scheduling/preferences", response_model=SchedulingPreferenceOut)
async def get_scheduling_preferences_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> SchedulingPreferenceOut:
    pref = await get_or_create_scheduling_preference(db, user.id)
    return SchedulingPreferenceOut.model_validate(pref)


@router.put("/scheduling/preferences", response_model=SchedulingPreferenceOut)
async def put_scheduling_preferences_endpoint(
    payload: SchedulingPreferenceUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> SchedulingPreferenceOut:
    pref = await update_scheduling_preference(
        db, user.id, payload.model_dump(exclude_none=True)
    )
    return SchedulingPreferenceOut.model_validate(pref)


@router.post("/scheduling/pause", response_model=SchedulingPreferenceOut)
async def toggle_scheduling_pause_endpoint(
    paused: bool = True,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> SchedulingPreferenceOut:
    pref = await update_scheduling_preference(db, user.id, {"global_paused": paused})
    return SchedulingPreferenceOut.model_validate(pref)


@router.post("/calendar/availability")
async def check_calendar_availability_endpoint(
    payload: AvailabilityRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    return await find_availability_slots(
        db,
        user.id,
        target_date_str=payload.target_date,
        duration_minutes=payload.duration_minutes,
    )


@router.get("/calendar/events/proposals", response_model=list[EventProposalOut])
async def list_event_proposals_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[EventProposalOut]:
    from app.models.core import CalendarEventProposal

    rows = list(
        (
            await db.execute(
                select(CalendarEventProposal)
                .where(CalendarEventProposal.user_id == user.id)
                .order_by(CalendarEventProposal.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return [EventProposalOut.model_validate(r) for r in rows]


@router.post("/calendar/events/proposals", response_model=EventProposalOut, status_code=201)
async def create_event_proposal_endpoint(
    payload: EventProposalCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> EventProposalOut:
    try:
        prop = await create_event_proposal(
            db,
            user.id,
            title=payload.title,
            starts_at=payload.starts_at,
            ends_at=payload.ends_at,
            participants=payload.participants,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return EventProposalOut.model_validate(prop)


@router.get("/followups", response_model=list[FollowupRuleOut])
async def list_followup_rules_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[FollowupRuleOut]:
    from app.models.core import FollowupRule

    rows = list(
        (
            await db.execute(
                select(FollowupRule)
                .where(FollowupRule.user_id == user.id)
                .order_by(FollowupRule.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return [FollowupRuleOut.model_validate(r) for r in rows]


@router.post("/followups", response_model=FollowupRuleOut, status_code=201)
async def create_followup_rule_endpoint(
    payload: FollowupRuleCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> FollowupRuleOut:
    row = await create_followup_rule(
        db,
        user.id,
        title=payload.title,
        trigger_type=payload.trigger_type,
        recipient=payload.recipient,
        provider_ref=payload.provider_ref,
        wait_business_days=payload.wait_business_days,
        draft_message=payload.draft_message,
    )
    return FollowupRuleOut.model_validate(row)


@router.post("/followups/{rule_id}/evaluate", response_model=FollowupRuleOut)
async def evaluate_followup_rule_endpoint(
    rule_id: str,
    payload: FollowupEvaluateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> FollowupRuleOut:
    row = await evaluate_followup_rule(
        db,
        user.id,
        rule_id,
        incoming_reply_text=payload.incoming_reply_text,
        force_deadline_elapsed=payload.force_deadline_elapsed,
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Follow-up rule not found")
    return FollowupRuleOut.model_validate(row)


@router.get("/scheduling/approvals")
async def list_scheduling_approvals_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict[str, object]]:
    return await list_scheduling_approvals(db, user.id)


@router.post("/scheduling/approvals/{kind}/{entity_id}/decide")
async def decide_scheduling_approval_endpoint(
    kind: str,
    entity_id: str,
    payload: SchedulingApprovalDecision,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    try:
        return await decide_scheduling_approval(
            db,
            user.id,
            kind=kind,
            entity_id=entity_id,
            approved=payload.approved,
            action_hash=payload.action_hash,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/scheduling/metrics")
async def get_scheduling_metrics_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    return await get_scheduling_metrics_and_deliveries(db, user.id)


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


@router.post("/work-activities", status_code=201)
async def create_work_activity_endpoint(
    payload: WorkActivityCreateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    res = await capture_work_activity(
        db,
        user.id,
        summary=payload.summary,
        project_ref=payload.project_ref,
        work_item_ref=payload.work_item_ref,
        actions=payload.actions,
        outcome=payload.outcome,
        blocker=payload.blocker,
        source_type=payload.source_type,
        capture_method=payload.capture_method,
        external_object_id=payload.external_object_id,
        source_url=payload.source_url,
        timezone_name=payload.timezone,
        auto_confirm=payload.auto_confirm,
    )
    act = res["activity"]
    return {
        "activity": WorkActivityOut.model_validate(act),
        "source_event_id": res["source_event_id"],
        "blocker_created_id": res["blocker_created_id"],
    }


@router.get("/work-activities", response_model=list[WorkActivityOut])
async def get_work_activities_endpoint(
    project_ref: str | None = None,
    verification_status: str | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[WorkActivityOut]:
    rows = await list_work_activities(
        db, user.id, project_ref=project_ref, verification_status=verification_status
    )
    return [WorkActivityOut.model_validate(r) for r in rows]


@router.patch("/work-activities/{activity_id}", response_model=WorkActivityOut)
async def patch_work_activity_endpoint(
    activity_id: str,
    payload: WorkActivityPatchRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> WorkActivityOut:
    row = await update_work_activity(
        db,
        user.id,
        activity_id,
        verification_status=payload.verification_status,
        project_ref=payload.project_ref,
        outcome=payload.outcome,
        summary=payload.summary,
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Work activity not found")
    return WorkActivityOut.model_validate(row)


@router.get("/blockers", response_model=list[WorkBlockerOut])
async def list_blockers_endpoint(
    status: str | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[WorkBlockerOut]:
    rows = await list_blockers(db, user.id, status=status)
    return [WorkBlockerOut.model_validate(r) for r in rows]


@router.patch("/blockers/{blocker_id}", response_model=WorkBlockerOut)
async def patch_blocker_endpoint(
    blocker_id: str,
    payload: WorkBlockerPatchRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> WorkBlockerOut:
    row = await update_blocker(
        db,
        user.id,
        blocker_id,
        owner=payload.owner,
        eta=payload.eta,
        cause=payload.cause,
        status=payload.status,
        severity=payload.severity,
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Blocker not found")
    return WorkBlockerOut.model_validate(row)


@router.get("/insights/ranked", response_model=list[ProactiveInsightOut])
async def list_ranked_insights_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ProactiveInsightOut]:
    rows = await compute_and_list_ranked_insights(db, user.id)
    return [ProactiveInsightOut.model_validate(r) for r in rows]


@router.post("/insights/{insight_id}/feedback", response_model=ProactiveInsightOut)
async def post_insight_feedback_endpoint(
    insight_id: str,
    payload: InsightFeedbackRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProactiveInsightOut:
    row = await submit_insight_feedback(db, user.id, insight_id, action=payload.action)
    if row is None:
        raise HTTPException(status_code=404, detail="Insight not found")
    return ProactiveInsightOut.model_validate(row)


@router.get("/claims", response_model=list[AchievementClaimOut])
async def list_claims_endpoint(
    status: str | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[AchievementClaimOut]:
    rows = await list_claims(db, user.id, status=status)
    return [AchievementClaimOut.model_validate(r) for r in rows]


@router.post("/claims", response_model=AchievementClaimOut, status_code=201)
async def create_claim_endpoint(
    payload: AchievementClaimCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AchievementClaimOut:
    row = await create_claim(
        db,
        user.id,
        title=payload.title,
        claim_text=payload.claim_text,
        claim_type=payload.claim_type,
        project_ref=payload.project_ref,
        competency_tags=payload.competency_tags,
        evidence_ids=payload.evidence_ids,
        impact_metric=payload.impact_metric,
        period_start=payload.period_start,
        period_end=payload.period_end,
    )
    return AchievementClaimOut.model_validate(row)


@router.patch("/claims/{claim_id}", response_model=AchievementClaimOut)
async def patch_claim_endpoint(
    claim_id: str,
    payload: AchievementClaimPatch,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AchievementClaimOut:
    try:
        row = await update_claim(
            db,
            user.id,
            claim_id,
            claim_text=payload.claim_text,
            verification_status=payload.verification_status,
            impact_metric=payload.impact_metric,
            evidence_ids=payload.evidence_ids,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return AchievementClaimOut.model_validate(row)


@router.get("/reports", response_model=list[WorkReportOut])
async def list_reports_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[WorkReportOut]:
    rows = await list_work_reports(db, user.id)
    return [WorkReportOut.model_validate(r) for r in rows]


@router.post("/reports/weekly/generate", response_model=WorkReportOut, status_code=201)
async def generate_weekly_report_endpoint(
    payload: ReportGenerateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> WorkReportOut:
    rep = await generate_work_report(
        db,
        user.id,
        report_type="weekly",
        period_start=payload.period_start,
        period_end=payload.period_end,
        timezone_name=payload.timezone,
    )
    return WorkReportOut.model_validate(rep)


@router.post("/reports/appraisal/generate", response_model=WorkReportOut, status_code=201)
async def generate_appraisal_report_endpoint(
    payload: ReportGenerateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> WorkReportOut:
    rtype = payload.report_type if payload.report_type in {"quarterly", "annual"} else "quarterly"
    rep = await generate_work_report(
        db,
        user.id,
        report_type=rtype,
        period_start=payload.period_start,
        period_end=payload.period_end,
        timezone_name=payload.timezone,
    )
    return WorkReportOut.model_validate(rep)


@router.get("/reports/daily")
async def get_daily_report_endpoint(
    report_date: str | None = None,
    scope: str | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    return await build_daily_report(db, user.id, report_date=report_date, scope=scope)


@router.get("/reports/{report_id}", response_model=WorkReportOut)
async def get_report_detail_endpoint(
    report_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> WorkReportOut:
    rep = await get_work_report(db, user.id, report_id)
    if rep is None:
        raise HTTPException(status_code=404, detail="Report not found")
    return WorkReportOut.model_validate(rep)


@router.post("/reports/{report_id}/confirm", response_model=WorkReportOut)
async def confirm_report_endpoint(
    report_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> WorkReportOut:
    rep = await confirm_work_report(db, user.id, report_id)
    if rep is None:
        raise HTTPException(status_code=404, detail="Report not found")
    return WorkReportOut.model_validate(rep)


@router.get("/reports/{report_id}/export-docx")
async def export_work_report_docx_endpoint(
    report_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    rep = await get_work_report(db, user.id, report_id)
    if rep is None:
        raise HTTPException(status_code=404, detail="Report not found")
    data = render_report_docx(rep)
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={
            "Content-Disposition": f'attachment; filename="mira-{rep.report_type}-report-v{rep.version}.docx"'
        },
    )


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
