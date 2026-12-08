import uuid
from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


def new_uuid() -> str:
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(255), default="MIRA User")
    hashed_password: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(255), default="New Conversation")
    channel: Mapped[str] = mapped_column(String(32), default="text")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    messages: Mapped[list["Message"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan"
    )


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    conversation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("conversations.id"), index=True
    )
    role: Mapped[str] = mapped_column(String(32))
    content: Mapped[str] = mapped_column(Text)
    intent: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    conversation: Mapped["Conversation"] = relationship(back_populates="messages")


class MemoryRecord(Base):
    __tablename__ = "memories"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    content: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(64), default="general")
    source: Mapped[str] = mapped_column(String(64), default="user")
    embedding_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    # v2 Governed Memory metadata (Sections 7.2 & 8)
    memory_type: Mapped[str] = mapped_column(
        String(32), default="fact"
    )  # fact|episode|preference|decision|task|routine_candidate|emotional_context|knowledge_claim
    title: Mapped[str] = mapped_column(String(255), default="")
    status: Mapped[str] = mapped_column(
        String(32), default="active", index=True
    )  # candidate|active|superseded|archived|deleted
    confidence: Mapped[float] = mapped_column(Float, default=0.9)
    importance: Mapped[int] = mapped_column(Integer, default=50)
    sensitivity: Mapped[str] = mapped_column(
        String(32), default="personal"
    )  # public|personal|sensitive|restricted
    explicitness: Mapped[str] = mapped_column(String(32), default="explicit")  # explicit|inferred
    source_message_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    source_uri: Mapped[str | None] = mapped_column(String(512), nullable=True)
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    valid_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    supersedes_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    structured_payload_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    objectives: Mapped[str | None] = mapped_column(Text, nullable=True)
    business_outcome: Mapped[str | None] = mapped_column(Text, nullable=True)
    sprint_name: Mapped[str] = mapped_column(String(64), default="Sprint 1")
    start_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    deadline: Mapped[str | None] = mapped_column(String(32), nullable=True)
    health_status: Mapped[str] = mapped_column(String(32), default="on_track")  # on_track|at_risk|blocked
    risk_summary: Mapped[str] = mapped_column(Text, default="")
    budget_notes: Mapped[str] = mapped_column(String(255), default="")
    scope_changes_count: Mapped[int] = mapped_column(Integer, default=0)
    epics_json: Mapped[str] = mapped_column(Text, default="[]")
    tech_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    github_repo: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    milestones: Mapped[list["ProjectMilestone"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    github_events: Mapped[list["GitHubDeliveryEvent"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    recommendations: Mapped[list["AssignmentRecommendation"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )


class ProjectMilestone(Base):
    __tablename__ = "project_milestones"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id"), index=True)
    title: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(32), default="pending")
    due_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    project: Mapped["Project"] = relationship(back_populates="milestones")


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    project_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("projects.id"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="pending")
    priority: Mapped[str] = mapped_column(String(32), default="medium")
    due_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    source_message_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    completion_evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Daily Activity & Productivity Agent Blueprint fields (Sections 3, 6, 11)
    scope: Mapped[str] = mapped_column(
        String(32), default="UNCLASSIFIED", index=True
    )  # WORK|PERSONAL|SHARED|UNCLASSIFIED
    importance: Mapped[int] = mapped_column(Integer, default=3)  # 1..5
    urgency: Mapped[int] = mapped_column(Integer, default=3)  # 1..5
    estimated_minutes: Mapped[int] = mapped_column(Integer, default=30)
    remaining_minutes: Mapped[int] = mapped_column(Integer, default=30)
    flexibility: Mapped[str] = mapped_column(
        String(32), default="flexible"
    )  # fixed|flexible|anytime|locked
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_hard_deadline: Mapped[bool] = mapped_column(Boolean, default=False)
    parent_task_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    depends_on_task_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    # AI Delivery Copilot fields
    ticket_key: Mapped[str] = mapped_column(String(32), default="")
    task_type: Mapped[str] = mapped_column(String(32), default="task")  # epic|story|task|bug
    required_skills_json: Mapped[str] = mapped_column(Text, default="[]")
    assignee_name: Mapped[str] = mapped_column(String(128), default="")
    reviewer_name: Mapped[str] = mapped_column(String(128), default="")
    linked_branch: Mapped[str] = mapped_column(String(255), default="")
    linked_pr_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ci_status: Mapped[str] = mapped_column(String(32), default="none")  # none|passing|failing
    blocker_reason: Mapped[str] = mapped_column(Text, default="")
    actual_minutes: Mapped[int] = mapped_column(Integer, default=0)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Activity(Base):
    __tablename__ = "activities"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(255))
    category: Mapped[str] = mapped_column(String(64), default="general")
    duration_minutes: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LearningGoal(Base):
    __tablename__ = "learning_goals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    topic: Mapped[str] = mapped_column(String(255))
    target_days: Mapped[int] = mapped_column(Integer, default=30)
    target_outcome: Mapped[str] = mapped_column(String(64), default="practical_skill")
    current_level: Mapped[str] = mapped_column(String(32), default="beginner")
    daily_minutes: Mapped[int] = mapped_column(Integer, default=30)
    cost_preference: Mapped[str] = mapped_column(String(32), default="free_first")
    roadmap_markdown: Mapped[str | None] = mapped_column(Text, nullable=True)
    phases_json: Mapped[str] = mapped_column(Text, default="[]")
    roadmap_version: Mapped[int] = mapped_column(Integer, default=1)
    roadmap_approved: Mapped[bool] = mapped_column(Boolean, default=False)
    current_topic: Mapped[str] = mapped_column(String(255), default="")
    last_completed_step: Mapped[str] = mapped_column(String(255), default="")
    next_step: Mapped[str] = mapped_column(String(255), default="")
    blocker_note: Mapped[str] = mapped_column(Text, default="")
    reminder_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    progress_percent: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(32), default="active")
    last_studied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    progress_entries: Mapped[list["LearningProgress"]] = relationship(
        back_populates="goal", cascade="all, delete-orphan"
    )
    resources: Mapped[list["LearningResource"]] = relationship(
        back_populates="goal", cascade="all, delete-orphan"
    )
    skill_states: Mapped[list["LearnerSkillState"]] = relationship(
        back_populates="goal", cascade="all, delete-orphan"
    )


class LearningProgress(Base):
    __tablename__ = "learning_progress"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    goal_id: Mapped[str] = mapped_column(String(36), ForeignKey("learning_goals.id"), index=True)
    note: Mapped[str] = mapped_column(Text)
    evidence_type: Mapped[str] = mapped_column(String(32), default="note")  # note|lab|quiz|project|confirmation
    milestone_step: Mapped[str] = mapped_column(String(255), default="")
    minutes_spent: Mapped[int] = mapped_column(Integer, default=30)
    progress_delta: Mapped[int] = mapped_column(Integer, default=10)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    goal: Mapped["LearningGoal"] = relationship(back_populates="progress_entries")


class Interview(Base):
    __tablename__ = "interviews"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    topic: Mapped[str] = mapped_column(String(255))
    difficulty: Mapped[str] = mapped_column(String(32), default="intermediate")
    status: Mapped[str] = mapped_column(String(32), default="in_progress")
    overall_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    feedback_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    mode: Mapped[str] = mapped_column(String(32), default="realistic")
    experience_years: Mapped[int] = mapped_column(Integer, default=2)
    target_role: Mapped[str] = mapped_column(String(255), default="")
    company_name: Mapped[str] = mapped_column(String(255), default="")
    feedback_timing: Mapped[str] = mapped_column(String(32), default="end_of_session")
    practice_plan_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    questions: Mapped[list["InterviewQuestion"]] = relationship(
        back_populates="interview", cascade="all, delete-orphan"
    )


class InterviewQuestion(Base):
    __tablename__ = "interview_questions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    interview_id: Mapped[str] = mapped_column(String(36), ForeignKey("interviews.id"), index=True)
    order_index: Mapped[int] = mapped_column(Integer, default=1)
    question_text: Mapped[str] = mapped_column(Text)
    expected_focus: Mapped[str | None] = mapped_column(Text, nullable=True)
    skill: Mapped[str] = mapped_column(String(128), default="general")
    source_type: Mapped[str] = mapped_column(String(32), default="general_practice")
    source_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    is_follow_up: Mapped[bool] = mapped_column(Boolean, default=False)
    parent_question_id: Mapped[str | None] = mapped_column(String(36), nullable=True)

    interview: Mapped["Interview"] = relationship(back_populates="questions")
    answer: Mapped["InterviewAnswer | None"] = relationship(
        back_populates="question", uselist=False, cascade="all, delete-orphan"
    )


class InterviewAnswer(Base):
    __tablename__ = "interview_answers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    question_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("interview_questions.id"), unique=True, index=True
    )
    user_answer: Mapped[str] = mapped_column(Text)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    evaluation: Mapped[str] = mapped_column(Text)
    strengths: Mapped[str | None] = mapped_column(Text, nullable=True)
    improvements: Mapped[str | None] = mapped_column(Text, nullable=True)
    dimension_scores_json: Mapped[str] = mapped_column(Text, default="{}")
    evidence_quote: Mapped[str] = mapped_column(Text, default="")
    mistakes_json: Mapped[str] = mapped_column(Text, default="[]")
    improved_answer: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    question: Mapped["InterviewQuestion"] = relationship(back_populates="answer")


class Meeting(Base):
    __tablename__ = "meetings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(255))
    transcript: Mapped[str] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    decisions: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    action_items: Mapped[list["MeetingActionItem"]] = relationship(
        back_populates="meeting", cascade="all, delete-orphan"
    )


class MeetingActionItem(Base):
    __tablename__ = "meeting_action_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    meeting_id: Mapped[str] = mapped_column(String(36), ForeignKey("meetings.id"), index=True)
    description: Mapped[str] = mapped_column(Text)
    owner: Mapped[str | None] = mapped_column(String(128), nullable=True)
    completed: Mapped[bool] = mapped_column(Boolean, default=False)

    meeting: Mapped["Meeting"] = relationship(back_populates="action_items")


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(128), default="text/plain")
    extracted_text: Mapped[str] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Reminder(Base):
    __tablename__ = "reminders"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(255))
    reminder_type: Mapped[str] = mapped_column(String(32), default="time")  # time|task_deadline|event_relative|recurring|condition
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    timezone_iana: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata")
    local_wall_time: Mapped[str] = mapped_column(String(16), default="")
    recurrence: Mapped[str] = mapped_column(String(32), default="once")  # once | daily | weekly | custom
    rrule: Mapped[str] = mapped_column(String(255), default="")
    priority: Mapped[str] = mapped_column(String(16), default="medium")  # low|medium|high|critical
    related_task_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    related_event_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    channels_json: Mapped[str] = mapped_column(Text, default='["IN_APP","PUSH"]')
    completion_condition: Mapped[str] = mapped_column(String(32), default="MANUAL_COMPLETE")
    escalation_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    max_escalations: Mapped[int] = mapped_column(Integer, default=2)
    escalation_interval_minutes: Mapped[int] = mapped_column(Integer, default=30)
    escalation_count: Mapped[int] = mapped_column(Integer, default=0)
    snoozed_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    suppress_reason: Mapped[str] = mapped_column(String(255), default="")
    status: Mapped[str] = mapped_column(String(32), default="scheduled")  # scheduled|triggered|snoozed|suppressed|completed|cancelled
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    occurrences: Mapped[list["ReminderOccurrence"]] = relationship(
        back_populates="reminder", cascade="all, delete-orphan"
    )


class AutomationLog(Base):
    __tablename__ = "automation_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    action: Mapped[str] = mapped_column(String(64))
    target_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    parameters_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    requires_confirmation: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(32), default="completed")
    result_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Preference(Base):
    __tablename__ = "preferences"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    key: Mapped[str] = mapped_column(String(128), index=True)
    value: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class VoiceProfile(Base):
    __tablename__ = "voice_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    persona_name: Mapped[str] = mapped_column(String(128), unique=True)
    per_language_voice_ids_json: Mapped[str] = mapped_column(Text, default="{}")
    pace: Mapped[float] = mapped_column(Float, default=1.0)
    style_params_json: Mapped[str] = mapped_column(Text, default="{}")
    model_version: Mapped[str] = mapped_column(String(128), default="v1")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class UserVoicePreference(Base):
    __tablename__ = "user_voice_preferences"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), unique=True, index=True)
    input_mode: Mapped[str] = mapped_column(String(32), default="auto")  # auto | preferred
    preferred_response_language: Mapped[str] = mapped_column(String(16), default="en")  # en|ta|te|hi
    script: Mapped[str] = mapped_column(String(32), default="native")  # native | roman
    register: Mapped[str] = mapped_column(String(32), default="everyday")  # everyday | polite
    dialect: Mapped[str | None] = mapped_column(String(64), nullable=True)
    voice_profile_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    speed: Mapped[float] = mapped_column(Float, default=1.0)
    emotion_adaptation_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    llm_provider: Mapped[str] = mapped_column(String(32), default="auto")  # auto|gemini|ollama|local
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Turn(Base):
    __tablename__ = "turns"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    conversation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("conversations.id"), index=True
    )
    speaker: Mapped[str] = mapped_column(String(32))  # user | assistant
    transcript_raw: Mapped[str] = mapped_column(Text)
    transcript_normalized: Mapped[str] = mapped_column(Text)
    detected_language: Mapped[str] = mapped_column(String(16), default="en")
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    response_language: Mapped[str] = mapped_column(String(16), default="en")
    tone_hint: Mapped[str] = mapped_column(String(64), default="neutral")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class InferenceTrace(Base):
    __tablename__ = "inference_traces"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    turn_id: Mapped[str] = mapped_column(String(36), ForeignKey("turns.id"), index=True)
    stage: Mapped[str] = mapped_column(String(64))  # asr | language_policy | emotion | llm | tts
    model_id: Mapped[str] = mapped_column(String(128))
    model_version: Mapped[str] = mapped_column(String(64), default="v1")
    language: Mapped[str] = mapped_column(String(16), default="en")
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    start_ms: Mapped[int] = mapped_column(Integer, default=0)
    end_ms: Mapped[int] = mapped_column(Integer, default=0)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(32), default="ok")
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ConsentRecord(Base):
    __tablename__ = "consent_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    purpose: Mapped[str] = mapped_column(String(64), index=True)
    granted: Mapped[bool] = mapped_column(Boolean, default=False)
    granted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    policy_version: Mapped[str] = mapped_column(String(32), default="v1.0")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# ---------------------------------------------------------------------------
# Personal Memory & Knowledge System v2.0 Canonical Entities
# ---------------------------------------------------------------------------


class WorkingContext(Base):
    __tablename__ = "working_contexts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    conversation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("conversations.id"), unique=True, index=True
    )
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    current_goal: Mapped[str] = mapped_column(Text, default="")
    active_entities_json: Mapped[str] = mapped_column(Text, default="[]")
    current_project_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    decisions_json: Mapped[str] = mapped_column(Text, default="[]")
    unresolved_questions_json: Mapped[str] = mapped_column(Text, default="[]")
    pending_actions_json: Mapped[str] = mapped_column(Text, default="[]")
    last_confirmed_state: Mapped[str] = mapped_column(Text, default="")
    relevant_memory_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    source_message_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MemoryVersion(Base):
    __tablename__ = "memory_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    memory_id: Mapped[str] = mapped_column(String(36), ForeignKey("memories.id"), index=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    previous_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    new_value: Mapped[str] = mapped_column(Text)
    reason: Mapped[str] = mapped_column(String(255), default="initial_commit")
    actor: Mapped[str] = mapped_column(String(64), default="system")  # user|system|consolidation
    source_message_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MemoryConflict(Base):
    __tablename__ = "memory_conflicts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    candidate_memory_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("memories.id"), index=True
    )
    existing_memory_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("memories.id"), index=True
    )
    conflict_type: Mapped[str] = mapped_column(String(64), default="contradiction")
    resolution_status: Mapped[str] = mapped_column(
        String(32), default="open", index=True
    )  # open|resolved_keep_existing|resolved_use_new|resolved_both_temporal
    resolution_actor: Mapped[str | None] = mapped_column(String(64), nullable=True)
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_memory_version_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Episode(Base):
    __tablename__ = "episodes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    conversation_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(255))
    context: Mapped[str] = mapped_column(Text, default="")
    participants_json: Mapped[str] = mapped_column(Text, default="[]")
    actions_json: Mapped[str] = mapped_column(Text, default="[]")
    outcome: Mapped[str] = mapped_column(Text, default="")
    open_questions_json: Mapped[str] = mapped_column(Text, default="[]")
    sentiment_label: Mapped[str] = mapped_column(String(64), default="neutral")
    source_message_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    consolidated: Mapped[bool] = mapped_column(Boolean, default=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ProceduralRoutine(Base):
    __tablename__ = "procedural_routines"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(255))
    trigger_condition: Mapped[str] = mapped_column(String(255))
    steps_json: Mapped[str] = mapped_column(Text, default="[]")
    preconditions: Mapped[str] = mapped_column(Text, default="")
    expected_output: Mapped[str] = mapped_column(Text, default="")
    observation_count: Mapped[int] = mapped_column(Integer, default=1)
    confirmation_status: Mapped[str] = mapped_column(
        String(32), default="candidate"
    )  # candidate|confirmed|rejected
    last_observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class KnowledgeSource(Base):
    __tablename__ = "knowledge_sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    uri: Mapped[str] = mapped_column(String(512))
    title: Mapped[str] = mapped_column(String(255), default="")
    source_type: Mapped[str] = mapped_column(String(32), default="url")
    trust_tier: Mapped[str] = mapped_column(String(8), default="C")  # A|B|C|D
    publisher: Mapped[str] = mapped_column(String(255), default="")
    checksum: Mapped[str] = mapped_column(String(64), default="")
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class KnowledgeClaim(Base):
    __tablename__ = "knowledge_claims"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    topic: Mapped[str] = mapped_column(String(255), index=True)
    claim_text: Mapped[str] = mapped_column(Text)
    source_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("knowledge_sources.id"), index=True
    )
    evidence_locator: Mapped[str] = mapped_column(String(255), default="snippet")
    verification_status: Mapped[str] = mapped_column(
        String(32), default="partial"
    )  # verified|partial|disputed|unverified
    confidence: Mapped[float] = mapped_column(Float, default=0.7)
    freshness_class: Mapped[str] = mapped_column(
        String(32), default="versioned"
    )  # stable|versioned|volatile|user_specific
    next_review_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    supersedes_claim_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ResearchJob(Base):
    __tablename__ = "research_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    topic: Mapped[str] = mapped_column(String(255))
    question: Mapped[str] = mapped_column(Text)
    depth: Mapped[str] = mapped_column(String(32), default="standard")
    language: Mapped[str] = mapped_column(String(16), default="en")
    status: Mapped[str] = mapped_column(String(32), default="completed")
    summary: Mapped[str] = mapped_column(Text, default="")
    claim_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class OutboxEvent(Base):
    __tablename__ = "outbox_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    event_type: Mapped[str] = mapped_column(String(64), index=True)
    payload_json: Mapped[str] = mapped_column(Text, default="{}")
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(32), default="pending", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# ---------------------------------------------------------------------------
# Daily Activity & Productivity Agent Blueprint Entities (v1.0)
# ---------------------------------------------------------------------------


class CaptureRecord(Base):
    __tablename__ = "capture_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    raw_text: Mapped[str] = mapped_column(Text)
    channel: Mapped[str] = mapped_column(String(32), default="text")
    parsed_items_json: Mapped[str] = mapped_column(Text, default="[]")
    status: Mapped[str] = mapped_column(String(32), default="committed")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Note(Base):
    __tablename__ = "notes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(255), default="")
    body: Mapped[str] = mapped_column(Text)
    scope: Mapped[str] = mapped_column(
        String(32), default="UNCLASSIFIED", index=True
    )  # WORK|PERSONAL|SHARED|UNCLASSIFIED
    tags_json: Mapped[str] = mapped_column(Text, default="[]")
    linked_task_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    linked_project_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    source_capture_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class DailyPlan(Base):
    __tablename__ = "daily_plans"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    plan_date: Mapped[str] = mapped_column(String(16), index=True)  # YYYY-MM-DD
    version: Mapped[int] = mapped_column(Integer, default=1)
    state: Mapped[str] = mapped_column(String(32), default="draft")  # draft|accepted
    work_start_hour: Mapped[int] = mapped_column(Integer, default=9)
    work_end_hour: Mapped[int] = mapped_column(Integer, default=18)
    unscheduled_json: Mapped[str] = mapped_column(Text, default="[]")
    rationale_summary: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    blocks: Mapped[list["PlanBlock"]] = relationship(
        back_populates="plan", cascade="all, delete-orphan"
    )


class PlanBlock(Base):
    __tablename__ = "plan_blocks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    plan_id: Mapped[str] = mapped_column(String(36), ForeignKey("daily_plans.id"), index=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    task_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(255))
    scope: Mapped[str] = mapped_column(String(32), default="UNCLASSIFIED")
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    locked: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(
        String(32), default="scheduled"
    )  # scheduled|completed|missed|cancelled
    provider_event_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    score_explanation: Mapped[str] = mapped_column(Text, default="")

    plan: Mapped["DailyPlan"] = relationship(back_populates="blocks")


class ActivityEvent(Base):
    __tablename__ = "activity_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    event_type: Mapped[str] = mapped_column(String(64), index=True)
    entity_type: Mapped[str] = mapped_column(String(32), default="task")
    entity_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    scope: Mapped[str] = mapped_column(String(32), default="UNCLASSIFIED", index=True)
    source_type: Mapped[str] = mapped_column(String(32), default="user")
    actor: Mapped[str] = mapped_column(String(64), default="user")
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0)
    outcome: Mapped[str] = mapped_column(String(128), default="")
    reason: Mapped[str] = mapped_column(Text, default="")
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")
    correlation_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class FocusSession(Base):
    __tablename__ = "focus_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    task_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(255), default="Focus Session")
    scope: Mapped[str] = mapped_column(String(32), default="UNCLASSIFIED")
    status: Mapped[str] = mapped_column(String(32), default="running")  # running|paused|stopped
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    accumulated_seconds: Mapped[int] = mapped_column(Integer, default=0)


class IntegrationConnection(Base):
    __tablename__ = "integration_connections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    provider: Mapped[str] = mapped_column(String(64), index=True)  # google_personal | mcp_external
    account_email: Mapped[str] = mapped_column(String(255), default="")
    scopes_json: Mapped[str] = mapped_column(Text, default="[]")
    access_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    refresh_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    ics_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    sync_cursor: Mapped[str | None] = mapped_column(String(512), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="connected")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ProductivityAuditRecord(Base):
    __tablename__ = "productivity_audit_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    entity_type: Mapped[str] = mapped_column(String(32))
    entity_id: Mapped[str] = mapped_column(String(36), index=True)
    operation: Mapped[str] = mapped_column(String(64))
    actor: Mapped[str] = mapped_column(String(64), default="user")
    before_json: Mapped[str] = mapped_column(Text, default="{}")
    after_json: Mapped[str] = mapped_column(Text, default="{}")
    reason: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# ---------------------------------------------------------------------------
# Career Intelligence & Mock Interview Blueprint Entities (v1.0)
# ---------------------------------------------------------------------------


class CandidateProfile(Base):
    __tablename__ = "candidate_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(255), default="Candidate")
    headline: Mapped[str] = mapped_column(String(255), default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    target_roles_json: Mapped[str] = mapped_column(Text, default="[]")
    skills_json: Mapped[str] = mapped_column(Text, default="[]")
    experience_json: Mapped[str] = mapped_column(Text, default="[]")
    projects_json: Mapped[str] = mapped_column(Text, default="[]")
    education_json: Mapped[str] = mapped_column(Text, default="[]")
    warnings_json: Mapped[str] = mapped_column(Text, default="[]")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ResumeVersion(Base):
    __tablename__ = "resume_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    document_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    filename: Mapped[str] = mapped_column(String(255), default="resume.txt")
    checksum: Mapped[str] = mapped_column(String(64), default="")
    parser_version: Mapped[str] = mapped_column(String(32), default="v1.0")
    version: Mapped[int] = mapped_column(Integer, default=1)
    title: Mapped[str] = mapped_column(String(255), default="Baseline Resume")
    raw_text: Mapped[str] = mapped_column(Text)
    structured_profile_json: Mapped[str] = mapped_column(Text, default="{}")
    audit_report_json: Mapped[str] = mapped_column(Text, default="{}")
    status: Mapped[str] = mapped_column(String(32), default="baseline")  # baseline|proposed|approved
    parent_version_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class JobDescription(Base):
    __tablename__ = "job_descriptions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    company: Mapped[str] = mapped_column(String(255), default="")
    role: Mapped[str] = mapped_column(String(255))
    location: Mapped[str] = mapped_column(String(128), default="")
    seniority: Mapped[str] = mapped_column(String(64), default="mid")
    raw_text: Mapped[str] = mapped_column(Text)
    required_skills_json: Mapped[str] = mapped_column(Text, default="[]")
    preferred_skills_json: Mapped[str] = mapped_column(Text, default="[]")
    responsibilities_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MatchAssessment(Base):
    __tablename__ = "match_assessments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    resume_version_id: Mapped[str] = mapped_column(String(36), ForeignKey("resume_versions.id"), index=True)
    jd_id: Mapped[str] = mapped_column(String(36), ForeignKey("job_descriptions.id"), index=True)
    overall_score: Mapped[float] = mapped_column(Float, default=0.0)
    matrix_json: Mapped[str] = mapped_column(Text, default="[]")
    gaps_summary: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ResumeChange(Base):
    __tablename__ = "resume_changes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    resume_version_id: Mapped[str] = mapped_column(String(36), ForeignKey("resume_versions.id"), index=True)
    jd_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    section: Mapped[str] = mapped_column(String(64), default="summary")
    original_text: Mapped[str] = mapped_column(Text, default="")
    proposed_text: Mapped[str] = mapped_column(Text)
    rationale: Mapped[str] = mapped_column(Text, default="")
    evidence_span: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(32), default="proposed")  # proposed|approved|rejected
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# ---------------------------------------------------------------------------
# Learning & Skill Development Module Entities (v1.0 Plan)
# ---------------------------------------------------------------------------


class LearnerProfile(Base):
    __tablename__ = "learner_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), unique=True, index=True)
    role: Mapped[str] = mapped_column(String(128), default="Software & Data Engineer")
    experience_years: Mapped[int] = mapped_column(Integer, default=2)
    primary_tools_json: Mapped[str] = mapped_column(Text, default='["Python", "SQL", "FastAPI"]')
    preferred_style: Mapped[str] = mapped_column(String(64), default="hands_on_with_work_examples")
    daily_study_minutes: Mapped[int] = mapped_column(Integer, default=30)
    cost_preference: Mapped[str] = mapped_column(String(32), default="free_first")
    quiet_hours: Mapped[str] = mapped_column(String(32), default="22:00-07:00")
    consent_calendar: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LearningResource(Base):
    __tablename__ = "learning_resources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    goal_id: Mapped[str] = mapped_column(String(36), ForeignKey("learning_goals.id"), index=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(255))
    provider: Mapped[str] = mapped_column(String(128), default="Official Docs")
    resource_type: Mapped[str] = mapped_column(String(32), default="doc")  # doc|course|lab|certification|workshop|event
    url: Mapped[str] = mapped_column(String(512), default="")
    level: Mapped[str] = mapped_column(String(32), default="beginner")
    cost_notes: Mapped[str] = mapped_column(String(128), default="Free")
    prerequisites: Mapped[str] = mapped_column(String(255), default="None")
    duration_notes: Mapped[str] = mapped_column(String(64), default="Self-paced")
    relevance_reason: Mapped[str] = mapped_column(Text, default="")
    verified_status: Mapped[str] = mapped_column(String(32), default="verified_official")
    event_date: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    goal: Mapped["LearningGoal"] = relationship(back_populates="resources")


class LearnerSkillState(Base):
    __tablename__ = "learner_skill_states"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    goal_id: Mapped[str] = mapped_column(String(36), ForeignKey("learning_goals.id"), index=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    skill_name: Mapped[str] = mapped_column(String(128))
    mastery_state: Mapped[str] = mapped_column(String(32), default="introduced")  # introduced|practising|demonstrated|retained|needs_review
    confidence: Mapped[float] = mapped_column(Float, default=0.5)
    evidence_summary: Mapped[str] = mapped_column(Text, default="")
    last_assessed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_review_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    goal: Mapped["LearningGoal"] = relationship(back_populates="skill_states")


# ---------------------------------------------------------------------------
# AI Delivery Copilot Entities (Projects, GitHub Events, Assignments, Audit)
# ---------------------------------------------------------------------------


class TeamMember(Base):
    __tablename__ = "team_members"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(128))
    role: Mapped[str] = mapped_column(String(128), default="Full-Stack Engineer")
    skills_json: Mapped[str] = mapped_column(Text, default="[]")
    experience_level: Mapped[str] = mapped_column(String(32), default="senior")  # junior|mid|senior|lead
    sprint_capacity_hours: Mapped[int] = mapped_column(Integer, default=32)
    assigned_hours: Mapped[int] = mapped_column(Integer, default=0)
    availability_status: Mapped[str] = mapped_column(String(32), default="available")  # available|limited|on_leave
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata")
    domain_tags_json: Mapped[str] = mapped_column(Text, default="[]")
    past_performance_notes: Mapped[str] = mapped_column(Text, default="")
    github_username: Mapped[str] = mapped_column(String(128), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class GitHubDeliveryEvent(Base):
    __tablename__ = "github_delivery_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id"), index=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    event_type: Mapped[str] = mapped_column(String(64))
    repo_name: Mapped[str] = mapped_column(String(255), default="")
    actor: Mapped[str] = mapped_column(String(128), default="developer")
    branch_name: Mapped[str] = mapped_column(String(255), default="")
    commit_sha: Mapped[str] = mapped_column(String(64), default="")
    pr_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    title: Mapped[str] = mapped_column(String(255), default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    linked_ticket_key: Mapped[str] = mapped_column(String(32), default="")
    ci_status: Mapped[str] = mapped_column(String(32), default="none")
    files_changed_count: Mapped[int] = mapped_column(Integer, default=0)
    raw_payload_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    project: Mapped["Project"] = relationship(back_populates="github_events")


class AssignmentRecommendation(Base):
    __tablename__ = "assignment_recommendations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id"), index=True)
    task_id: Mapped[str] = mapped_column(String(36), ForeignKey("tasks.id"), index=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    recommended_assignee: Mapped[str] = mapped_column(String(128))
    recommended_reviewer: Mapped[str] = mapped_column(String(128), default="")
    rationale: Mapped[str] = mapped_column(Text, default="")
    score_breakdown_json: Mapped[str] = mapped_column(Text, default="{}")
    status: Mapped[str] = mapped_column(String(32), default="pending")  # pending|approved|rejected
    decided_by: Mapped[str] = mapped_column(String(128), default="")
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    project: Mapped["Project"] = relationship(back_populates="recommendations")


class DeliveryAuditLog(Base):
    __tablename__ = "delivery_audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id"), index=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    action: Mapped[str] = mapped_column(String(64))
    actor: Mapped[str] = mapped_column(String(128), default="ai_copilot")
    fact_vs_suggestion: Mapped[str] = mapped_column(String(32), default="fact")  # fact|suggestion|human_decision
    detail: Mapped[str] = mapped_column(Text, default="")
    citations_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# ---------------------------------------------------------------------------
# Smart Automation & Supervised Browser Control (v1.0 Implementation)
# ---------------------------------------------------------------------------


class BrowserDomainPermission(Base):
    __tablename__ = "browser_domain_permissions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    domain: Mapped[str] = mapped_column(String(255), index=True)
    permission_level: Mapped[str] = mapped_column(String(32), default="read_only")  # read_only|prepare_only|supervised
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AutomationTask(Base):
    __tablename__ = "automation_tasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(255))
    prompt: Mapped[str] = mapped_column(Text)
    mode: Mapped[str] = mapped_column(String(32), default="read_only")  # read_only|prepare_only|supervised
    allowed_domains_json: Mapped[str] = mapped_column(Text, default="[]")
    output_schema: Mapped[str] = mapped_column(String(64), default="generic_extract_v1")
    limits_json: Mapped[str] = mapped_column(Text, default="{}")
    status: Mapped[str] = mapped_column(String(32), default="created")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AutomationPlan(Base):
    __tablename__ = "automation_plans"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    task_id: Mapped[str] = mapped_column(String(36), ForeignKey("automation_tasks.id"), index=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    plan_json: Mapped[str] = mapped_column(Text, default="{}")
    policy_result: Mapped[str] = mapped_column(String(32), default="allow")  # allow|deny|requires_review
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AutomationRun(Base):
    __tablename__ = "automation_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    task_id: Mapped[str] = mapped_column(String(36), ForeignKey("automation_tasks.id"), index=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    plan_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("automation_plans.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="created")
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True)
    current_step: Mapped[int] = mapped_column(Integer, default=0)
    extracted_data_json: Mapped[str] = mapped_column(Text, default="[]")
    warnings_json: Mapped[str] = mapped_column(Text, default="[]")
    report_summary: Mapped[str] = mapped_column(Text, default="")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AutomationStep(Base):
    __tablename__ = "automation_steps"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("automation_runs.id"), index=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    step_no: Mapped[int] = mapped_column(Integer, default=1)
    step_id: Mapped[str] = mapped_column(String(32), default="s1")
    action_type: Mapped[str] = mapped_column(String(64))
    target_domain: Mapped[str] = mapped_column(String(255), default="")
    input_redacted_json: Mapped[str] = mapped_column(Text, default="{}")
    output_ref: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(32), default="pending")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AutomationApprovalRequest(Base):
    __tablename__ = "automation_approval_requests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("automation_runs.id"), index=True)
    step_id: Mapped[str] = mapped_column(String(32), default="s1")
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    action: Mapped[str] = mapped_column(String(64))
    destination: Mapped[str] = mapped_column(String(512))
    summary: Mapped[str] = mapped_column(Text, default="")
    fields_redacted_json: Mapped[str] = mapped_column(Text, default="[]")
    attachments_json: Mapped[str] = mapped_column(Text, default="[]")
    risk_tier: Mapped[str] = mapped_column(String(16), default="R2")
    action_fingerprint: Mapped[str] = mapped_column(String(128), index=True)
    status: Mapped[str] = mapped_column(String(32), default="pending")  # pending|approved|rejected|expired|consumed
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    decided_by: Mapped[str] = mapped_column(String(128), default="")
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decision_comment: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AutomationArtifact(Base):
    __tablename__ = "automation_artifacts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("automation_runs.id"), index=True)
    step_id: Mapped[str] = mapped_column(String(32), default="s1")
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    artifact_type: Mapped[str] = mapped_column(String(32), default="extracted_json")  # screenshot|extracted_json|snapshot
    object_key: Mapped[str] = mapped_column(String(512), default="")
    sha256: Mapped[str] = mapped_column(String(128), default="")
    sensitivity: Mapped[str] = mapped_column(String(32), default="internal")
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AutomationAuditEvent(Base):
    __tablename__ = "automation_audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    task_id: Mapped[str] = mapped_column(String(36), default="", index=True)
    run_id: Mapped[str] = mapped_column(String(36), default="", index=True)
    step_id: Mapped[str] = mapped_column(String(32), default="")
    event_type: Mapped[str] = mapped_column(String(64))
    domain: Mapped[str] = mapped_column(String(255), default="")
    action: Mapped[str] = mapped_column(String(64), default="")
    result: Mapped[str] = mapped_column(String(32), default="success")
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    policy_decision: Mapped[str] = mapped_column(String(32), default="allow")
    redaction_applied: Mapped[bool] = mapped_column(Boolean, default=True)
    metadata_redacted_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AutomationTemplate(Base):
    __tablename__ = "automation_templates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(128))
    version: Mapped[int] = mapped_column(Integer, default=1)
    mode: Mapped[str] = mapped_column(String(32), default="read_only")
    allowed_domains_json: Mapped[str] = mapped_column(Text, default="[]")
    inputs_json: Mapped[str] = mapped_column(Text, default="[]")
    extract_schema: Mapped[str] = mapped_column(String(64), default="supplier_quote_v1")
    plan_template_json: Mapped[str] = mapped_column(Text, default="{}")
    limits_json: Mapped[str] = mapped_column(Text, default="{}")
    schedule_cron: Mapped[str] = mapped_column(String(64), default="")
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata")
    schedule_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# ---------------------------------------------------------------------------
# Scheduling & Reminder Production Spec Entities (Occurrences, Follow-ups, Proposals)
# ---------------------------------------------------------------------------


class ReminderOccurrence(Base):
    __tablename__ = "reminder_occurrences"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    reminder_id: Mapped[str] = mapped_column(String(36), ForeignKey("reminders.id"), index=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    occurrence_key: Mapped[str] = mapped_column(String(128), index=True)
    fire_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    status: Mapped[str] = mapped_column(String(32), default="scheduled")  # scheduled|due|sent|snoozed|suppressed|completed|cancelled
    snoozed_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    reminder: Mapped["Reminder"] = relationship(back_populates="occurrences")


class NotificationDelivery(Base):
    __tablename__ = "notification_deliveries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    occurrence_id: Mapped[str] = mapped_column(String(36), ForeignKey("reminder_occurrences.id"), index=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    channel: Mapped[str] = mapped_column(String(32), default="IN_APP")  # IN_APP|PUSH|EMAIL
    idempotency_key: Mapped[str] = mapped_column(String(160), unique=True)
    provider_message_id: Mapped[str] = mapped_column(String(128), default="")
    status: Mapped[str] = mapped_column(String(32), default="sent")  # queued|sent|suppressed|failed
    attempt_count: Mapped[int] = mapped_column(Integer, default=1)
    error_code: Mapped[str] = mapped_column(String(64), default="")
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class FollowupRule(Base):
    __tablename__ = "followup_rules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(255))
    trigger_type: Mapped[str] = mapped_column(String(64), default="no_email_response")  # no_email_response|invite_unanswered|task_overdue|interview_completed|application_submitted|invoice_overdue
    provider_ref: Mapped[str] = mapped_column(String(255), default="")
    recipient: Mapped[str] = mapped_column(String(255), default="")
    wait_business_days: Mapped[int] = mapped_column(Integer, default=3)
    deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    condition_json: Mapped[str] = mapped_column(Text, default="{}")
    draft_message: Mapped[str] = mapped_column(Text, default="")
    action_hash: Mapped[str] = mapped_column(String(128), default="")
    status: Mapped[str] = mapped_column(String(32), default="waiting")  # waiting|reply_detected|draft_ready|approval_pending|sent|paused|cancelled
    auto_reply_detected: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SchedulingPreference(Base):
    __tablename__ = "scheduling_preferences"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), unique=True, index=True)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata")
    work_start: Mapped[str] = mapped_column(String(8), default="09:00")
    work_end: Mapped[str] = mapped_column(String(8), default="18:00")
    weekends_available: Mapped[bool] = mapped_column(Boolean, default=False)
    quiet_hours_start: Mapped[str] = mapped_column(String(8), default="22:00")
    quiet_hours_end: Mapped[str] = mapped_column(String(8), default="07:00")
    no_meetings_before: Mapped[str] = mapped_column(String(8), default="10:00")
    lunch_window_json: Mapped[str] = mapped_column(Text, default='{"start":"13:00","end":"14:00"}')
    focus_blocks_json: Mapped[str] = mapped_column(Text, default='[{"start":"09:00","end":"11:00"}]')
    max_meetings_per_day: Mapped[int] = mapped_column(Integer, default=3)
    meeting_buffer_minutes: Mapped[int] = mapped_column(Integer, default=15)
    holidays_json: Mapped[str] = mapped_column(Text, default="[]")
    allow_auto_calendar_writes: Mapped[bool] = mapped_column(Boolean, default=False)
    global_paused: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CalendarEventProposal(Base):
    __tablename__ = "calendar_event_proposals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(255))
    starts_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata")
    participants_json: Mapped[str] = mapped_column(Text, default="[]")
    conflict_detected: Mapped[bool] = mapped_column(Boolean, default=False)
    conflict_details: Mapped[str] = mapped_column(Text, default="")
    action_hash: Mapped[str] = mapped_column(String(128), default="")
    status: Mapped[str] = mapped_column(String(32), default="pending_approval")  # pending_approval|approved|rejected|cancelled
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SchedulingAuditEvent(Base):
    __tablename__ = "scheduling_audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    actor: Mapped[str] = mapped_column(String(64), default="system")
    action: Mapped[str] = mapped_column(String(64))
    entity_type: Mapped[str] = mapped_column(String(64))
    entity_id: Mapped[str] = mapped_column(String(36), index=True)
    before_json: Mapped[str] = mapped_column(Text, default="{}")
    after_json: Mapped[str] = mapped_column(Text, default="{}")
    correlation_id: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# ---------------------------------------------------------------------------
# AI Insights & Proactive Assistance Production Spec Entities (v1.0)
# ---------------------------------------------------------------------------


class WorkSourceEvent(Base):
    __tablename__ = "work_source_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    source_type: Mapped[str] = mapped_column(String(32), default="manual")  # jira|github|calendar|manual|document
    external_object_id: Mapped[str] = mapped_column(String(128), default="")
    source_url: Mapped[str] = mapped_column(String(512), default="")
    captured_by: Mapped[str] = mapped_column(String(32), default="user")  # connector|user|voice
    verification_status: Mapped[str] = mapped_column(String(32), default="unverified")  # unverified|confirmed|rejected|inferred
    content_hash: Mapped[str] = mapped_column(String(128), index=True)
    normalized_payload_json: Mapped[str] = mapped_column(Text, default="{}")
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class WorkActivityRecord(Base):
    __tablename__ = "work_activities"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    source_event_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("work_source_events.id"), nullable=True)
    project_ref: Mapped[str] = mapped_column(String(128), default="")
    work_item_ref: Mapped[str] = mapped_column(String(128), default="")
    summary: Mapped[str] = mapped_column(Text)
    actions_json: Mapped[str] = mapped_column(Text, default="[]")
    outcome: Mapped[str] = mapped_column(Text, default="")
    blocker_text: Mapped[str] = mapped_column(Text, default="")
    evidence_class: Mapped[str] = mapped_column(String(8), default="B")  # A|B|C|D|E
    verification_status: Mapped[str] = mapped_column(String(32), default="unverified")  # unverified|confirmed|rejected
    confidence: Mapped[float] = mapped_column(Float, default=0.85)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata")
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class WorkBlocker(Base):
    __tablename__ = "work_blockers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    project_ref: Mapped[str] = mapped_column(String(128), default="")
    title: Mapped[str] = mapped_column(String(255))
    cause: Mapped[str] = mapped_column(Text, default="")
    impact: Mapped[str] = mapped_column(Text, default="")
    owner: Mapped[str] = mapped_column(String(128), default="unknown")
    eta: Mapped[str] = mapped_column(String(64), default="unknown")
    severity: Mapped[str] = mapped_column(String(16), default="medium")  # low|medium|high|critical
    status: Mapped[str] = mapped_column(String(32), default="active")  # active|resolved|dismissed
    evidence_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AchievementClaim(Base):
    __tablename__ = "achievement_claims"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    project_ref: Mapped[str] = mapped_column(String(128), default="")
    title: Mapped[str] = mapped_column(String(255))
    claim_text: Mapped[str] = mapped_column(Text)
    claim_type: Mapped[str] = mapped_column(String(32), default="delivery")  # delivery|reliability|efficiency|quality|ownership|collaboration|learning|customer_impact
    competency_tags_json: Mapped[str] = mapped_column(Text, default="[]")
    evidence_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    impact_metric_json: Mapped[str] = mapped_column(Text, default="{}")
    period_start: Mapped[str] = mapped_column(String(32), default="")
    period_end: Mapped[str] = mapped_column(String(32), default="")
    verification_status: Mapped[str] = mapped_column(String(32), default="needs_confirmation")  # draft|needs_confirmation|confirmed|disputed|rejected
    grounding_warnings_json: Mapped[str] = mapped_column(Text, default="[]")
    user_approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ProactiveInsightRecord(Base):
    __tablename__ = "proactive_insights"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    insight_type: Mapped[str] = mapped_column(String(32))  # blocker|deadline_risk|achievement_candidate|follow_up|pattern
    title: Mapped[str] = mapped_column(String(255))
    summary: Mapped[str] = mapped_column(Text)
    why_it_matters: Mapped[str] = mapped_column(Text, default="")
    evidence_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    confidence: Mapped[float] = mapped_column(Float, default=0.85)
    severity: Mapped[str] = mapped_column(String(16), default="medium")
    priority_score: Mapped[float] = mapped_column(Float, default=50.0)
    recommended_action_json: Mapped[str] = mapped_column(Text, default="{}")
    status: Mapped[str] = mapped_column(String(32), default="new")  # new|accepted|snoozed|dismissed|incorrect
    dedupe_key: Mapped[str] = mapped_column(String(160), index=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class WorkReport(Base):
    __tablename__ = "work_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    report_type: Mapped[str] = mapped_column(String(32), default="weekly")  # weekly|quarterly|annual
    period_start: Mapped[str] = mapped_column(String(32))
    period_end: Mapped[str] = mapped_column(String(32))
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata")
    status: Mapped[str] = mapped_column(String(32), default="draft")  # draft|confirmed
    version: Mapped[int] = mapped_column(Integer, default=1)
    sections_json: Mapped[str] = mapped_column(Text, default="[]")
    data_quality_json: Mapped[str] = mapped_column(Text, default="{}")
    model_version: Mapped[str] = mapped_column(String(64), default="deterministic-evidence-v1")
    prompt_version: Mapped[str] = mapped_column(String(64), default="weekly-summary-v1")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# ---------------------------------------------------------------------------
# Desktop Perception, Native Control & Browser Extension Active-Tab Bridge
# ---------------------------------------------------------------------------


class DesktopActionApproval(Base):
    __tablename__ = "desktop_action_approvals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    action: Mapped[str] = mapped_column(String(32))  # click|invoke|set_value|focus|type_text|scroll
    window_title: Mapped[str] = mapped_column(String(255), default="")
    process_name: Mapped[str] = mapped_column(String(128), default="")
    target_name: Mapped[str] = mapped_column(String(255), default="")
    target_role: Mapped[str] = mapped_column(String(64), default="control")
    target_source: Mapped[str] = mapped_column(String(32), default="accessibility")  # accessibility|ocr|vision
    bounds_json: Mapped[str] = mapped_column(Text, default="[0, 0, 0, 0]")
    value_masked: Mapped[str] = mapped_column(String(255), default="")
    payload_json: Mapped[str] = mapped_column(Text, default="{}")
    action_fingerprint: Mapped[str] = mapped_column(String(128), index=True)
    status: Mapped[str] = mapped_column(String(32), default="pending")  # pending|consumed|rejected|cancelled|failed
    after_state_json: Mapped[str] = mapped_column(Text, default="{}")
    error_code: Mapped[str] = mapped_column(String(64), default="")
    error_message: Mapped[str] = mapped_column(Text, default="")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class DesktopAuditEvent(Base):
    __tablename__ = "desktop_audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    event_type: Mapped[str] = mapped_column(String(64))
    app_name: Mapped[str] = mapped_column(String(128), default="")
    window_title: Mapped[str] = mapped_column(String(255), default="")
    action: Mapped[str] = mapped_column(String(64), default="")
    policy_decision: Mapped[str] = mapped_column(String(32), default="allow")  # allow|ask|block
    result: Mapped[str] = mapped_column(String(32), default="success")
    target_source: Mapped[str] = mapped_column(String(32), default="")
    redaction_applied: Mapped[bool] = mapped_column(Boolean, default=True)
    metadata_redacted_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class BrowserExtensionTabSnapshot(Base):
    __tablename__ = "browser_extension_tab_snapshots"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    browser_name: Mapped[str] = mapped_column(String(64), default="ego_lite")
    tab_url: Mapped[str] = mapped_column(String(1024))
    domain: Mapped[str] = mapped_column(String(255), default="")
    title: Mapped[str] = mapped_column(String(255), default="")
    selected_text: Mapped[str] = mapped_column(Text, default="")
    controls_json: Mapped[str] = mapped_column(Text, default="[]")
    tabs_json: Mapped[str] = mapped_column(Text, default="[]")
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ExtensionCommand(Base):
    __tablename__ = "extension_commands"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    command_type: Mapped[str] = mapped_column(String(64), default="open_url")
    payload_json: Mapped[str] = mapped_column(Text, default="{}")
    status: Mapped[str] = mapped_column(String(32), default="pending", index=True)
    result_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
