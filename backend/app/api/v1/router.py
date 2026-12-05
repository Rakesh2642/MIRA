from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from livekit import api as livekit_api
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_active_database_backend, get_db
from app.models.core import Conversation, Message, User
from app.modules.activities.service import get_activity_summary, list_activities, log_activity
from app.modules.auth.service import authenticate_user, get_current_user, register_user
from app.modules.automation.service import (
    confirm_automation,
    list_automation_logs,
    run_or_queue_automation,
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
from app.modules.interviews.service import (
    get_interview,
    list_interviews,
    start_interview,
    submit_answer,
)
from app.modules.learning.service import (
    create_learning_goal,
    list_learning_goals,
    log_learning_progress,
)
from app.modules.memory.service import MemoryService, list_preferences, set_preference
from app.modules.projects.service import (
    add_milestone,
    create_project,
    list_projects,
    toggle_milestone,
)
from app.modules.registry import PRD_MODULES
from app.modules.reminders.service import complete_reminder, create_reminder, list_reminders
from app.modules.tasks.service import complete_task, create_task, list_tasks
from app.orchestrator.orchestrator import MiraOrchestrator
from app.schemas.api import (
    ActivityCreate,
    ActivityOut,
    ActivitySummaryOut,
    AuthResponse,
    AutomationConfirmRequest,
    AutomationLogOut,
    AutomationRequest,
    ChatRequest,
    ChatResponse,
    ConversationOut,
    DocumentOut,
    InsightsOut,
    InterviewAnswerSubmit,
    InterviewOut,
    InterviewStartRequest,
    LearningGoalCreate,
    LearningGoalOut,
    LearningProgressCreate,
    LoginRequest,
    MeetingCreate,
    MeetingOut,
    MemoryCreate,
    MemoryOut,
    MemorySearchResult,
    MemoryUpdate,
    MilestoneCreate,
    ModuleInfo,
    PreferenceOut,
    PreferenceUpsert,
    ProjectCreate,
    ProjectOut,
    RegisterRequest,
    ReminderCreate,
    ReminderOut,
    TaskCreate,
    TaskOut,
    UserOut,
    VoiceTokenRequest,
    VoiceTokenResponse,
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
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[MemoryOut]:
    items = await memory_service.list_memories(db, user.id, category=category)
    return [MemoryOut.model_validate(m) for m in items]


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
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[TaskOut]:
    tasks = await list_tasks(db=db, user_id=user.id, status=status)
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
    )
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
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ReminderOut]:
    items = await list_reminders(db, user.id)
    return [ReminderOut.model_validate(r) for r in items]


@router.post("/reminders", response_model=ReminderOut, status_code=201)
async def create_reminder_endpoint(
    payload: ReminderCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ReminderOut:
    item = await create_reminder(
        db,
        user.id,
        title=payload.title,
        due_at=payload.due_at,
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
