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


class TaskOut(BaseModel):
    id: str
    project_id: str | None
    title: str
    description: str | None
    status: str
    priority: str
    created_at: datetime

    model_config = {"from_attributes": True}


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


class InterviewAnswerSubmit(BaseModel):
    question_id: str
    answer: str = Field(..., min_length=1, max_length=8000)


class InterviewAnswerOut(BaseModel):
    id: str
    user_answer: str
    score: float
    evaluation: str
    strengths: str | None
    improvements: str | None

    model_config = {"from_attributes": True}


class InterviewQuestionOut(BaseModel):
    id: str
    order_index: int
    question_text: str
    expected_focus: str | None
    answer: InterviewAnswerOut | None = None

    model_config = {"from_attributes": True}


class InterviewOut(BaseModel):
    id: str
    topic: str
    difficulty: str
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
    due_at: datetime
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
