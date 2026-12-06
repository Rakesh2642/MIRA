from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)
    full_name: str = Field(default="MIRA User", max_length=255)


class LoginRequest(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=8000)
    conversation_id: str | None = None
    channel: str = "text"


class ToolCallRecord(BaseModel):
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    result: Any = None


class ChatResponse(BaseModel):
    conversation_id: str
    reply: str
    intent: str
    module: str
    provider: str
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    detected_language: str = "en"
    response_language: str = "en"
    is_code_mixed: bool = False
    tone_hint: str = "neutral"
    latency_ms: int = 0


class ConversationOut(BaseModel):
    id: str
    title: str
    channel: str
    created_at: datetime

    model_config = {"from_attributes": True}


class VoiceTokenRequest(BaseModel):
    room_name: str | None = None
    participant_name: str = "user"


class VoiceTokenResponse(BaseModel):
    configured: bool
    livekit_url: str
    room_name: str
    token: str | None = None
    message: str


class MemoryCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=4000)
    category: str = "general"


class MemoryUpdate(BaseModel):
    content: str = Field(..., min_length=1, max_length=4000)
    category: str | None = None


class MemoryOut(BaseModel):
    id: str
    content: str
    category: str
    source: str
    memory_type: str = "fact"
    title: str = ""
    status: str = "active"
    confidence: float = 0.9
    importance: int = 50
    sensitivity: str = "personal"
    explicitness: str = "explicit"
    source_message_id: str | None = None
    source_uri: str | None = None
    valid_from: datetime | None = None
    valid_to: datetime | None = None
    supersedes_id: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class MemorySearchResult(BaseModel):
    id: str
    content: str
    category: str
    score: float


class PreferenceUpsert(BaseModel):
    key: str = Field(..., min_length=1, max_length=128)
    value: str = Field(..., max_length=4000)


class PreferenceOut(BaseModel):
    id: str
    key: str
    value: str
    updated_at: datetime

    model_config = {"from_attributes": True}


class TaskCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    priority: str = "medium"
    project_id: str | None = None
    scope: str = "UNCLASSIFIED"
    importance: int = Field(default=3, ge=1, le=5)
    urgency: int = Field(default=3, ge=1, le=5)
    estimated_minutes: int = Field(default=30, ge=5, le=480)
    deadline_at: datetime | None = None
    is_hard_deadline: bool = False
    depends_on_task_id: str | None = None


class TaskOut(BaseModel):
    id: str
    project_id: str | None
    title: str
    description: str | None
    status: str
    priority: str
    scope: str = "UNCLASSIFIED"
    importance: int = 3
    urgency: int = 3
    estimated_minutes: int = 30
    remaining_minutes: int = 30
    flexibility: str = "flexible"
    deadline_at: datetime | None = None
    is_hard_deadline: bool = False
    version: int = 1
    source_message_id: str | None = None
    completion_evidence: str | None = None
    completed_at: datetime | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class TaskPatchRequest(BaseModel):
    status: str | None = None
    priority: str | None = None
    title: str | None = None
    description: str | None = None
    completion_evidence: str | None = None
    explicit_reopen: bool = False


class ActivityCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    category: str = "general"
    duration_minutes: int = Field(default=0, ge=0)
    notes: str | None = None


class ActivityOut(BaseModel):
    id: str
    title: str
    category: str
    duration_minutes: int
    notes: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ActivitySummaryOut(BaseModel):
    days: int
    total_activities: int
    total_minutes: int
    by_category: dict[str, int]


class InterviewStartRequest(BaseModel):
    topic: str = Field(..., min_length=1, max_length=255)
    difficulty: str = "intermediate"
    num_questions: int = Field(default=3, ge=1, le=10)
    mode: str = "realistic"  # friendly | realistic | strict | drill
    experience_years: int = Field(default=2, ge=0, le=35)
    target_role: str = ""
    company_name: str = ""
    feedback_timing: str = "end_of_session"  # immediate | end_of_session


class InterviewAnswerSubmit(BaseModel):
    question_id: str
    answer: str = Field(..., min_length=1, max_length=8000)
    allow_follow_up: bool = True


class InterviewAnswerOut(BaseModel):
    id: str
    user_answer: str
    score: float
    evaluation: str
    strengths: str | None
    improvements: str | None
    dimension_scores_json: str = "{}"
    evidence_quote: str | None = None
    mistakes_json: str = "[]"
    improved_answer: str | None = None

    model_config = {"from_attributes": True}


class InterviewQuestionOut(BaseModel):
    id: str
    order_index: int
    question_text: str
    expected_focus: str | None
    skill: str = "general"
    source_type: str = "role_inferred"
    source_url: str | None = None
    is_follow_up: bool = False
    answer: InterviewAnswerOut | None = None

    model_config = {"from_attributes": True}


class InterviewOut(BaseModel):
    id: str
    topic: str
    difficulty: str
    mode: str = "realistic"
    experience_years: int = 2
    target_role: str | None = None
    company_name: str | None = None
    feedback_timing: str = "end_of_session"
    status: str
    overall_score: float | None
    feedback_summary: str | None
    created_at: datetime
    questions: list[InterviewQuestionOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class LearningGoalCreate(BaseModel):
    topic: str = Field(..., min_length=1, max_length=255)
    target_days: int = Field(default=30, ge=1, le=365)


class LearningProgressCreate(BaseModel):
    note: str = Field(..., min_length=1, max_length=2000)
    minutes_spent: int = Field(default=30, ge=0)
    progress_delta: int = Field(default=10, ge=0, le=100)


class LearningProgressOut(BaseModel):
    id: str
    note: str
    minutes_spent: int
    progress_delta: int
    created_at: datetime

    model_config = {"from_attributes": True}


class LearningGoalOut(BaseModel):
    id: str
    topic: str
    target_days: int
    roadmap_markdown: str | None
    progress_percent: int
    status: str
    created_at: datetime
    progress_entries: list[LearningProgressOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    objectives: str | None = None
    tech_notes: str | None = None
    github_repo: str | None = None


class MilestoneCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)


class ProjectMilestoneOut(BaseModel):
    id: str
    title: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ProjectOut(BaseModel):
    id: str
    name: str
    description: str | None
    objectives: str | None
    tech_notes: str | None
    github_repo: str | None
    status: str
    created_at: datetime
    milestones: list[ProjectMilestoneOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class DocumentOut(BaseModel):
    id: str
    filename: str
    content_type: str
    summary: str | None
    extracted_text: str
    created_at: datetime

    model_config = {"from_attributes": True}


class MeetingCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    transcript: str = Field(..., min_length=1, max_length=50000)


class MeetingActionItemOut(BaseModel):
    id: str
    description: str
    owner: str | None
    completed: bool

    model_config = {"from_attributes": True}


class MeetingOut(BaseModel):
    id: str
    title: str
    transcript: str
    summary: str | None
    decisions: str | None
    created_at: datetime
    action_items: list[MeetingActionItemOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class AutomationRequest(BaseModel):
    action: str = Field(..., min_length=1, max_length=64)
    target_url: str | None = None
    parameters: dict[str, Any] = Field(default_factory=dict)
    require_confirmation: bool | None = None


class AutomationConfirmRequest(BaseModel):
    approved: bool = True


class AutomationLogOut(BaseModel):
    id: str
    action: str
    target_url: str | None
    requires_confirmation: bool
    status: str
    result_summary: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ReminderCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    due_at: datetime | None = None
    due_text: str | None = None
    in_minutes: int | None = None
    in_hours: float | None = None
    recurrence: str = "once"


class ReminderOut(BaseModel):
    id: str
    title: str
    due_at: datetime
    recurrence: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class InsightsOut(BaseModel):
    pending_tasks: int
    completed_tasks: int
    weekly_activity_minutes: int
    weekly_activities_count: int
    activity_by_category: dict[str, int]
    active_projects: int
    learning_goals_count: int
    avg_learning_progress: float
    avg_interview_score: float | None
    upcoming_reminders: int
    narrative: str
    recommendations: list[str]


class ModuleInfo(BaseModel):
    id: str
    number: int
    name: str
    phase: str
    status: str
    description: str


class VoiceSessionRequest(BaseModel):
    room_name: str | None = None
    participant_name: str = "user"
    conversation_id: str | None = None
    language_mode: str | None = None


class VoiceSessionResponse(BaseModel):
    configured: bool
    livekit_url: str
    room_name: str
    token: str | None = None
    conversation_id: str
    preferred_language: str
    input_mode: str
    voice_persona: str = "MIRA"
    message: str


class VoicePreferenceOut(BaseModel):
    id: str
    user_id: str
    input_mode: str
    preferred_response_language: str
    script: str
    register: str
    dialect: str | None = None
    speed: float
    emotion_adaptation_enabled: bool
    llm_provider: str
    updated_at: datetime

    model_config = {"from_attributes": True}


class VoicePreferenceUpdate(BaseModel):
    input_mode: str | None = None
    preferred_response_language: str | None = None
    script: str | None = None
    register: str | None = None
    dialect: str | None = None
    speed: float | None = Field(default=None, ge=0.7, le=1.5)
    emotion_adaptation_enabled: bool | None = None
    llm_provider: str | None = None


class TurnOut(BaseModel):
    id: str
    conversation_id: str
    speaker: str
    transcript_raw: str
    transcript_normalized: str
    detected_language: str
    confidence: float
    response_language: str
    tone_hint: str
    created_at: datetime

    model_config = {"from_attributes": True}


class InferenceTraceOut(BaseModel):
    id: str
    turn_id: str
    stage: str
    model_id: str
    model_version: str
    language: str
    confidence: float
    start_ms: int
    end_ms: int
    latency_ms: int
    status: str
    error_code: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationMessageOut(BaseModel):
    id: str
    role: str
    content: str
    intent: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationDetailOut(BaseModel):
    conversation: ConversationOut
    messages: list[ConversationMessageOut]
    turns: list[TurnOut]
    traces: list[InferenceTraceOut]


class VoiceHealthOut(BaseModel):
    livekit: dict[str, Any]
    llm: dict[str, Any]
    asr: dict[str, Any]
    tts: dict[str, Any]
    privacy: dict[str, Any]
    supported_languages: dict[str, str]


class ConsentOut(BaseModel):
    id: str
    purpose: str
    granted: bool
    granted_at: datetime | None = None
    revoked_at: datetime | None = None
    policy_version: str
    updated_at: datetime

    model_config = {"from_attributes": True}


class ConsentUpdateRequest(BaseModel):
    purpose: str = Field(..., min_length=2, max_length=64)
    granted: bool


class PrivacyDeleteRequest(BaseModel):
    scope: str = "conversations_and_memory"


# ---------------------------------------------------------------------------
# Personal Memory & Knowledge System v2.0 Schemas (Appendix A)
# ---------------------------------------------------------------------------


class ConversationCreateRequest(BaseModel):
    title: str = Field(default="New Conversation", max_length=255)
    channel: str = "text"


class ConversationMessageCreateRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=8000)


class WorkingContextOut(BaseModel):
    id: str
    conversation_id: str
    current_goal: str
    active_entities: list[str]
    current_project_id: str | None = None
    decisions: list[str]
    unresolved_questions: list[str]
    pending_actions: list[str]
    last_confirmed_state: str
    relevant_memory_ids: list[str]
    source_message_ids: list[str]
    updated_at: datetime


class MemoryVersionOut(BaseModel):
    id: str
    memory_id: str
    version: int
    previous_value: str | None = None
    new_value: str
    reason: str
    actor: str
    source_message_id: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class MemoryConflictSummaryOut(BaseModel):
    id: str
    conflict_type: str
    resolution_status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class MemoryDetailOut(BaseModel):
    memory: MemoryOut
    versions: list[MemoryVersionOut]
    conflicts: list[MemoryConflictSummaryOut]


class MemoryCorrectionRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=4000)
    reason: str = "user_correction"
    category: str | None = None
    valid_to: datetime | None = None


class ConflictResolveRequest(BaseModel):
    resolution: str = Field(
        ...,
        description="resolved_keep_existing | resolved_use_new | resolved_both_temporal",
    )
    note: str | None = None


class EpisodeOut(BaseModel):
    id: str
    conversation_id: str | None = None
    title: str
    context: str
    outcome: str
    sentiment_label: str
    consolidated: bool
    occurred_at: datetime

    model_config = {"from_attributes": True}


class RoutineOut(BaseModel):
    id: str
    name: str
    trigger_condition: str
    steps_json: str
    observation_count: int
    confirmation_status: str
    last_observed_at: datetime

    model_config = {"from_attributes": True}


class RoutineConfirmRequest(BaseModel):
    approved: bool = True


class ProjectStateOut(BaseModel):
    project_id: str
    name: str
    goal: str
    current_phase: str
    completed_milestones: list[str]
    pending_milestones: list[str]
    pending_tasks: list[dict[str, Any]]
    blocked_tasks: list[dict[str, Any]]
    completed_tasks_count: int
    key_decisions: list[str]
    next_action: str
    last_updated_at: datetime


class ResearchJobCreateRequest(BaseModel):
    topic: str = Field(..., min_length=2, max_length=255)
    question: str = Field(..., min_length=3, max_length=2000)
    depth: str = "standard"
    language: str = "en"
    supplied_sources: list[dict[str, str]] | None = None


class KnowledgeSourceOut(BaseModel):
    id: str
    uri: str
    title: str
    source_type: str
    trust_tier: str
    publisher: str
    checksum: str
    retrieved_at: datetime

    model_config = {"from_attributes": True}


class KnowledgeClaimOut(BaseModel):
    id: str
    topic: str
    claim_text: str
    source_id: str
    evidence_locator: str
    verification_status: str
    confidence: float
    freshness_class: str
    next_review_at: datetime | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ResearchJobOut(BaseModel):
    id: str
    topic: str
    question: str
    depth: str
    language: str
    status: str
    summary: str
    error: str | None = None
    created_at: datetime
    completed_at: datetime | None = None

    model_config = {"from_attributes": True}


class ResearchJobDetailOut(BaseModel):
    job: ResearchJobOut
    claims: list[KnowledgeClaimOut]
    sources: list[KnowledgeSourceOut]


# ---------------------------------------------------------------------------
# Daily Activity & Productivity Agent + Free MCP / Gmail Schemas
# ---------------------------------------------------------------------------


class CaptureRequest(BaseModel):
    raw_text: str = Field(..., min_length=2, max_length=4000)
    channel: str = "text"
    scope: str | None = None


class NoteCreateRequest(BaseModel):
    body: str = Field(..., min_length=1, max_length=8000)
    title: str = ""
    scope: str = "UNCLASSIFIED"
    tags: list[str] = Field(default_factory=list)
    linked_task_id: str | None = None
    linked_project_id: str | None = None


class NoteOut(BaseModel):
    id: str
    title: str
    body: str
    scope: str
    tags_json: str
    linked_task_id: str | None = None
    linked_project_id: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CaptureOut(BaseModel):
    capture_id: str
    created_tasks: list[TaskOut]
    created_notes: list[NoteOut]
    clarifications: list[str]


class TaskScopePatchRequest(BaseModel):
    scope: str
    reason: str = "user_scope_update"


class PlanGenerateRequest(BaseModel):
    plan_date: str | None = None
    work_start_hour: int = Field(default=9, ge=0, le=22)
    work_end_hour: int = Field(default=18, ge=1, le=23)
    scope: str | None = None


class PlanBlockOut(BaseModel):
    id: str
    plan_id: str
    task_id: str | None = None
    title: str
    scope: str
    start_at: datetime
    end_at: datetime
    locked: bool
    status: str
    score_explanation: str

    model_config = {"from_attributes": True}


class DailyPlanOut(BaseModel):
    id: str
    plan_date: str
    version: int
    state: str
    work_start_hour: int
    work_end_hour: int
    unscheduled_json: str
    rationale_summary: str
    created_at: datetime
    blocks: list[PlanBlockOut]

    model_config = {"from_attributes": True}


class BlockLockRequest(BaseModel):
    locked: bool = True


class FocusStartRequest(BaseModel):
    title: str = Field(default="Focus Session", max_length=255)
    task_id: str | None = None
    scope: str = "UNCLASSIFIED"


class FocusSessionOut(BaseModel):
    id: str
    task_id: str | None = None
    title: str
    scope: str
    status: str
    started_at: datetime
    ended_at: datetime | None = None
    accumulated_seconds: int

    model_config = {"from_attributes": True}


class ActivityEventOut(BaseModel):
    id: str
    event_type: str
    entity_type: str
    entity_id: str | None = None
    scope: str
    source_type: str
    actor: str
    duration_seconds: int
    outcome: str
    reason: str
    occurred_at: datetime

    model_config = {"from_attributes": True}


class GoogleLocalConnectRequest(BaseModel):
    account_email: str = Field(..., min_length=3, max_length=255)
    ics_url: str | None = None


class IntegrationConnectionOut(BaseModel):
    id: str
    provider: str
    account_email: str
    scopes_json: str
    ics_url: str | None = None
    status: str
    last_synced_at: datetime | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class MCPCallRequest(BaseModel):
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Career Intelligence & Resume Tailoring (v1.0)
# ---------------------------------------------------------------------------


class CandidateProfileOut(BaseModel):
    id: str
    display_name: str
    headline: str
    summary: str
    target_roles_json: str
    skills_json: str
    experience_json: str
    projects_json: str
    education_json: str
    warnings_json: str
    updated_at: datetime

    model_config = {"from_attributes": True}


class CandidateProfilePatch(BaseModel):
    display_name: str | None = None
    headline: str | None = None
    summary: str | None = None
    target_roles: list[str] | None = None


class ResumeVersionOut(BaseModel):
    id: str
    filename: str
    checksum: str
    parser_version: str
    version: int
    title: str
    raw_text: str
    structured_profile_json: str
    audit_report_json: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ResumeImportTextRequest(BaseModel):
    filename: str = Field(default="resume.txt", max_length=255)
    title: str | None = None
    raw_text: str = Field(..., min_length=20)


class JDCreateRequest(BaseModel):
    company: str = Field(default="", max_length=255)
    role: str = Field(..., min_length=2, max_length=255)
    location: str = Field(default="", max_length=128)
    seniority: str = Field(default="mid", max_length=64)
    raw_text: str = Field(..., min_length=20)


class JDOut(BaseModel):
    id: str
    company: str
    role: str
    location: str
    seniority: str
    raw_text: str
    required_skills_json: str
    preferred_skills_json: str
    responsibilities_json: str
    created_at: datetime

    model_config = {"from_attributes": True}


class MatchRequest(BaseModel):
    resume_version_id: str
    jd_id: str


class MatchOut(BaseModel):
    id: str
    resume_version_id: str
    jd_id: str
    overall_score: float
    matrix_json: str
    gaps_summary: str
    created_at: datetime

    model_config = {"from_attributes": True}


class TailorRequest(BaseModel):
    jd_id: str


class ResumeChangeOut(BaseModel):
    id: str
    resume_version_id: str
    jd_id: str | None
    section: str
    original_text: str
    proposed_text: str
    rationale: str
    evidence_span: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ChangeDecisionRequest(BaseModel):
    approved: bool


class CompanyPrepRequest(BaseModel):
    company: str = Field(..., min_length=1, max_length=255)
    role: str = Field(..., min_length=1, max_length=255)
    jd_text: str = ""
    supplied_sources: list[dict[str, str]] | None = None


class DiagnosticsSearchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=255)
    folder: str = ""


class DiagnosticsReadRequest(BaseModel):
    path: str = Field(..., min_length=1, max_length=512)
    start_line: int = Field(default=1, ge=1)
    end_line: int = Field(default=80, ge=1)


class DiagnosticsInspectRequest(BaseModel):
    issue: str = Field(..., min_length=2, max_length=1000)
