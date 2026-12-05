from dataclasses import dataclass


@dataclass(frozen=True)
class ModuleDefinition:
    id: str
    number: int
    name: str
    phase: str
    status: str  # active | planned
    description: str


PRD_MODULES: list[ModuleDefinition] = [
    ModuleDefinition(
        id="voice_conversation",
        number=1,
        name="Voice Assistant & Natural Conversation",
        phase="Phase 1: Foundation",
        status="active",
        description="Real-time voice & vision (LiveKit + Gemini Live) and text conversations with function calling.",
    ),
    ModuleDefinition(
        id="memory_knowledge",
        number=2,
        name="Personal Memory & Knowledge Management",
        phase="Phase 2: Memory & Database",
        status="active",
        description="Long-term persistent memory, semantic search, preferences, and user edit/delete controls.",
    ),
    ModuleDefinition(
        id="daily_activity",
        number=3,
        name="Daily Activity & Productivity Tracking",
        phase="Phase 3: Core Modules",
        status="active",
        description="Daily activity logging, category tracking, and weekly productivity summaries.",
    ),
    ModuleDefinition(
        id="mock_interview",
        number=4,
        name="AI Mock Interview & Career Preparation",
        phase="Phase 3: Core Modules",
        status="active",
        description="Technical mock interviews, answer evaluation, scores, and improvement feedback.",
    ),
    ModuleDefinition(
        id="learning_skills",
        number=5,
        name="Learning & Skill Development",
        phase="Phase 3: Core Modules",
        status="active",
        description="Personalized learning roadmaps, daily goals, and progress tracking.",
    ),
    ModuleDefinition(
        id="project_management",
        number=6,
        name="Project & Work Management",
        phase="Phase 3: Core Modules",
        status="active",
        description="Project tracking, milestones, technical notes, and pending task management.",
    ),
    ModuleDefinition(
        id="meeting_document",
        number=7,
        name="Meeting & Document Intelligence",
        phase="Phase 3+: Expansion",
        status="active",
        description="PDF/Word processing (PyMuPDF, python-docx), search, meeting summaries & action items.",
    ),
    ModuleDefinition(
        id="smart_automation",
        number=8,
        name="Smart Automation & Browser Control",
        phase="Phase 4: Automation & Finalization",
        status="active",
        description="Playwright browser automation with mandatory confirmation gates and audit logs.",
    ),
    ModuleDefinition(
        id="scheduling_reminders",
        number=9,
        name="Personal Scheduling & Reminder Management",
        phase="Phase 4: Automation & Finalization",
        status="active",
        description="APScheduler-backed one-shot and recurring reminders with completion tracking.",
    ),
    ModuleDefinition(
        id="ai_insights",
        number=10,
        name="AI Insights & Proactive Personal Assistant",
        phase="Phase 4: Automation & Finalization",
        status="active",
        description="Daily/weekly productivity reports, learning analysis, and personalized focus guidance.",
    ),
]
