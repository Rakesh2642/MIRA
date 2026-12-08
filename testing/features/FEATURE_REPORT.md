# MIRA Feature-by-Feature Verification Report

- **Generated At**: 2026-12-07 18:41:17 India Standard Time
- **Features Passed**: `35/35`
- **Total Cumulative Feature Execution Time**: `46996.86 ms` (`47.00 s`)
- **Suite Location**: `testing/features/`

## Summary Matrix

| ID | Feature Name | Module | Status | Checks | Time Consumed (ms) | What It Does | How User Can Trigger / Use It |
| :--- | :--- | :--- | :---: | :---: | ---: | :--- | :--- |
| F01 | System Health & Active Module Registry | Core Platform | PASS | 2/2 | 3.33 | Reports backend readiness, database backend, LiveKit/Gemini configuration, and all 10 active MIRA PRD modules. | **UI:** Open MIRA Overview -> Live status pill at top bar & 'About MIRA' showcase modal. <br> **Chat/Voice:** Ask: 'What modules are active?' or check system readiness banner. <br> **API:** GET /api/v1/health, GET /api/v1/modules |
| F02 | User Registration, Login & JWT Session | Auth & Security | PASS | 3/3 | 150.18 | Creates isolated user accounts hashed with Argon2 and issues Bearer JWT tokens scoped per user across all APIs. | **UI:** Sidebar -> Settings -> Account, Gmail, MCP & Privacy -> Sign In / Register card. <br> **Chat/Voice:** N/A (authenticates Chat & Voice sessions via Bearer JWT). <br> **API:** POST /api/v1/auth/register, POST /api/v1/auth/login, GET /api/v1/auth/me |
| F03 | Read-Only Source Code Diagnostics | Diagnostics | PASS | 3/3 | 6850.44 | Searches and reads MIRA source code to diagnose bugs (e.g., missed reminders) with strict read-only guardrails—never modifies files. | **UI:** Sidebar -> Voice -> Chat panel -> ask MIRA why an issue happened in source code. <br> **Chat/Voice:** Ask or say "Hey MIRA, inspect the codebase for why my 3pm reminder failed without modifying files." (Voice: diagnose_codebase_issue / search_codebase / read_code_file) <br> **API:** POST /api/v1/diagnostics/search, POST /api/v1/diagnostics/read, POST /api/v1/diagnostics/inspect |
| F04 | Natural Chat & Orchestrator Tool Execution | AI Voice & Conversation | PASS | 4/4 | 140.28 | Runs conversational AI with intent routing, persistent turn history, inference traces, and tool calling. | **UI:** Sidebar -> Voice -> Chat panel (right column) or Overview -> Voice Hub -> Chat. <br> **Chat/Voice:** Type or say "Hey MIRA, create a high priority task to review Databricks pipeline." <br> **API:** POST /api/v1/chat, GET /api/v1/conversations, GET /api/v1/conversations/{id} |
| F05 | Multilingual & Code-Mixed Switching (EN/TA/TE/HI) | AI Voice & Conversation | PASS | 5/5 | 603.75 | Detects script and Romanized Tamil/Telugu/Hindi code-mixing per turn, adapts reply language, and supports manual locks/overrides. | **UI:** Sidebar -> Voice -> Language selector pill or Chat input in EN/TA/TE/HI. <br> **Chat/Voice:** Speak or type naturally in Tamil/Telugu/Hindi, or say "talk in Telugu" / "switch to auto". <br> **API:** POST /api/v1/chat, PATCH /api/v1/preferences/voice |
| F06 | Emotion-Aware Tone Adaptation & Opt-Out Gate | AI Voice & Conversation | PASS | 3/3 | 229.04 | Detects urgent/stressed/celebratory tone cues to tailor empathy and enforces instant neutral fallback when emotion_adaptation consent is disabled. | **UI:** Sidebar -> Settings -> Account, Gmail, MCP & Privacy -> Emotion Adaptation toggle. <br> **Chat/Voice:** Say "I am overwhelmed with deadlines" or trigger via Voice tool analyze_tone_cue. <br> **API:** PUT /api/v1/privacy/consent, POST /api/v1/chat |
| F07 | LiveKit Voice Companion, "Hey MIRA" Wake & Voice Tools | AI Voice & Conversation | PASS | 5/5 | 166.60 | Provides real-time LiveKit WebRTC voice sessions, ephemeral Whisper fallback transcription, voice persona settings, background 'Hey MIRA' wake word, and 27 hands-free function tools. | **UI:** Top header "Hey MIRA" button or Sidebar -> Voice -> Connect Live Voice / Voice Preferences. <br> **Chat/Voice:** Say "Hey MIRA" aloud followed by any command (or click the floating Agent popup). <br> **API:** POST /api/v1/voice/session, POST /api/v1/voice/token, POST /api/v1/voice/transcribe, GET /api/v1/voice/health, PATCH /api/v1/preferences/voice |
| F08 | Governed Memory CRUD & Hybrid Semantic Search | Personal Memory & Knowledge | PASS | 5/5 | 79.77 | Stores, searches (hybrid lexical + RRF), updates, and deletes structured personal/technical memories and key-value preferences. | **UI:** Sidebar -> Memory -> Search bar / Add Memory card / Key-Value Preferences. <br> **Chat/Voice:** Say "Hey MIRA, remember that I prefer pgvector" or "What do I remember about pgvector?" <br> **API:** POST /api/v1/memories, GET /api/v1/memories/search, PATCH/DELETE /api/v1/memories/{id}, PUT /api/v1/preferences |
| F09 | Sensitivity Gate, Candidate Approval & Archive | Personal Memory & Knowledge | PASS | 3/3 | 157.79 | Automatically holds secrets/tokens as 'candidate' memories until the user explicitly approves or archives them. | **UI:** Sidebar -> Memory -> Candidate Queue -> Approve or Archive button. <br> **Chat/Voice:** Mention any sensitive token in chat; review pending candidates in Memory Vault. <br> **API:** GET /api/v1/memories?status=candidate, POST /api/v1/memories/{id}/approve, POST /api/v1/memories/{id}/archive |
| F10 | Memory Conflict Detection, Revision Ledger & Isolation | Personal Memory & Knowledge | PASS | 4/4 | 249.17 | Detects contradicting facts, queues conflict resolution, preserves append-only version history on edits, and isolates records per user. | **UI:** Sidebar -> Memory -> Open Conflicts panel -> Choose Old / Use New -> Correction Form. <br> **Chat/Voice:** Tell MIRA an updated fact (e.g., "Actually I switched to SQLite") to open a conflict. <br> **API:** GET /api/v1/memories/conflicts/open, POST /api/v1/memories/conflicts/{id}/resolve, POST /api/v1/memories/{id}/corrections |
| F11 | Episodic Memory, Routine Detection & Consolidation | Personal Memory & Knowledge | PASS | 4/4 | 47.08 | Projects live WorkingContext per conversation, records timestamped episodic highlights, detects repeated routines, and consolidates episodes. | **UI:** Sidebar -> Memory -> Episodic & Consolidation cards -> Run Consolidation. <br> **Chat/Voice:** Maintained automatically during chat turns and surfaced into WorkingContext. <br> **API:** GET /api/v1/episodes, GET /api/v1/routines, GET /api/v1/conversations/{id}/context, POST /api/v1/consolidation/run |
| F12 | Trust-Tiered Deep Research Jobs | Personal Memory & Knowledge | PASS | 3/3 | 68.83 | Runs web/source-backed research jobs, scores source trust tiers, and stores verified claims linked to citations. | **UI:** Sidebar -> Memory -> Deep Research card -> Submit topic/question. <br> **Chat/Voice:** Ask "Hey MIRA, search the web for pgvector indexing best practices." (Voice: search_web) <br> **API:** POST /api/v1/research/jobs, GET /api/v1/research/jobs, GET /api/v1/research/jobs/{id} |
| F13 | Privacy Consent, JSON Export & Full Data Deletion | Privacy & Governance | PASS | 3/3 | 115.65 | Manages granular privacy consents, exports full structured JSON archives of user data, and performs cascading deletion across all user tables. | **UI:** Sidebar -> Settings -> Account, Gmail, MCP & Privacy -> Export My Data / Delete All Data. <br> **Chat/Voice:** Triggered through Settings privacy controls. <br> **API:** GET/PUT /api/v1/privacy/consent, POST /api/v1/privacy/export, POST /api/v1/export, POST /api/v1/privacy/delete |
| F14 | Multi-Item Capture & Work/Personal Scope Classification | Daily Activity & Productivity | PASS | 2/2 | 66.95 | Splits compound natural-language dumps into scoped WORK/PERSONAL/UNCLASSIFIED tasks with clarification prompts and audited re-scoping. | **UI:** Sidebar -> Timeline -> Activities & Planner -> Quick Capture / Work vs Personal Inbox. <br> **Chat/Voice:** Say "Hey MIRA, finish the client report and buy groceries; groceries are personal." (MCP: capture_to_inbox) <br> **API:** POST /api/v1/captures, POST /api/v1/tasks/{task_id}/scope |
| F15 | Scoped Task Lifecycle & Note-to-Task Extraction | Daily Activity & Productivity | PASS | 3/3 | 84.46 | Creates/updates/completes Work & Personal tasks and splits line-by-line scoped notes directly into executable tasks. | **UI:** Sidebar -> Timeline -> Activities & Planner -> Tasks list & Notes -> Convert to Tasks. <br> **Chat/Voice:** Say "Hey MIRA, create a task..." or "Complete task..." (Voice: create_task, complete_task; MCP: task_create, note_create) <br> **API:** POST/GET /api/v1/tasks, PATCH /api/v1/tasks/{id}, POST /api/v1/tasks/{id}/complete, POST /api/v1/notes/{id}/to-tasks |
| F16 | Constraint-Based Daily Planner & Block Locking | Daily Activity & Productivity | PASS | 4/4 | 86.81 | Builds time-blocked daily schedules inside configured work hours, supports locking time blocks, accepting plans, and flagging missed blocks. | **UI:** Sidebar -> Timeline -> Activities & Planner -> Generate Daily Plan / Lock Block / Accept Plan. <br> **Chat/Voice:** Ask MIRA in chat or invoke MCP tool plan_generate / plan_preview. <br> **API:** POST /api/v1/plans/generate, GET /api/v1/plans/today, POST /api/v1/plans/blocks/{id}/lock, POST /api/v1/plans/{id}/accept, GET /api/v1/plans/missed |
| F17 | Deep Focus Timer & Activity Tracking | Daily Activity & Productivity | PASS | 3/3 | 60.62 | Tracks live start/stop focus sessions, logs categorized daily activities, computes 7-day summaries, and records append-only activity events. | **UI:** Sidebar -> Timeline -> Activities & Planner -> Focus Timer Start/Stop & Activity Logger. <br> **Chat/Voice:** Say "Hey MIRA, log 45 minutes of coding" (Voice: log_activity; MCP: activity_log). <br> **API:** POST/GET /api/v1/activities, GET /api/v1/activities/summary, POST /api/v1/focus/start, POST /api/v1/focus/{id}/stop, GET /api/v1/activity/events |
| F18 | Scoped Daily Productivity Report | Daily Activity & Productivity | PASS | 1/1 | 21.72 | Aggregates tasks, focus time, and activity events isolated cleanly by WORK or PERSONAL scope for any date. | **UI:** Sidebar -> Timeline -> Activities & Planner -> Daily Report viewer (Work / Personal filter). <br> **Chat/Voice:** Say "Hey MIRA, give me my daily summary" (Voice: get_daily_summary; MCP: daily_report). <br> **API:** GET /api/v1/reports/daily?scope=WORK\|PERSONAL |
| F19 | Google Workspace Local Sync, OAuth & Gmail Digest | Integrations | PASS | 4/4 | 36.19 | Connects personal Gmail/Calendar via zero-cost local sync or OAuth PKCE, syncs calendar events, and summarizes prioritized inbox digests. | **UI:** Sidebar -> Settings -> Account, Gmail, MCP & Privacy -> Google Workspace / Gmail card. <br> **Chat/Voice:** Ask MIRA for Gmail inbox digest or invoke MCP tool gmail_inbox_digest. <br> **API:** POST /api/v1/integrations/google/connect-local, POST /oauth/start, POST /sync, GET /gmail/digest |
| F20 | 13-Tool Model Context Protocol (MCP) Gateway | Integrations & MCP | PASS | 14/14 | 191.95 | Exposes 13 standardized MCP tools (tasks, notes, capture, planning, focus activity, daily report, calendar, Gmail digest, supervised browser action). | **UI:** Sidebar -> Settings -> Account, Gmail, MCP & Privacy -> MCP Server Inspector. <br> **Chat/Voice:** Callable by external MCP clients (e.g., Antigravity / Claude Desktop) via backend/app/modules/mcp/server.py. <br> **API:** GET /api/v1/integrations/mcp/tools, POST /api/v1/integrations/mcp/call |
| F21 | Meeting Summaries & Document Intelligence | Meeting & Document Intelligence | PASS | 4/4 | 69.07 | Extracts searchable text from PDF/DOCX/TXT uploads and generates structured meeting summaries with toggleable action items. | **UI:** Sidebar -> Settings -> Meetings & Docs -> Upload Document / Summarize Meeting. <br> **Chat/Voice:** Say "Hey MIRA, search my documents for pgvector" (Voice: search_documents). <br> **API:** POST /api/v1/documents/upload, GET /api/v1/documents/search, POST /api/v1/meetings, POST /api/v1/meetings/{id}/action-items/{aid}/toggle |
| F22 | Multi-Format Resume Ingestion (PDF/DOCX/Text) & Diagnostic Audit | Career Intelligence | PASS | 4/4 | 142.97 | Extracts PDFs (with low-text OCR warning), DOCX, and pasted resumes, builds CandidateProfile, and audits section structure with honest scoring disclaimers. | **UI:** Sidebar -> Career -> Master Resume Studio -> Upload PDF/DOCX or Paste Resume. <br> **Chat/Voice:** Upload or paste resume directly in Career studio. <br> **API:** POST /api/v1/career/resumes/upload, POST /api/v1/career/resumes/import-text, POST /api/v1/career/resumes/{id}/analyse, PATCH /api/v1/candidates/me/profile |
| F23 | Job Description Matching, Truthful Tailoring & DOCX Export | Career Intelligence | PASS | 4/4 | 94.44 | Scores skill matches and gaps against JDs, proposes anti-fabrication resume diffs requiring explicit user approval, and exports tailored .docx files. | **UI:** Sidebar -> Career -> JD Match & Tailoring -> Paste JD -> Match -> Tailor -> Approve Diffs -> Download DOCX. <br> **Chat/Voice:** Operated inside Career studio workflow. <br> **API:** POST /api/v1/career/job-descriptions, POST /api/v1/career/matches, POST /api/v1/career/resumes/{id}/tailor, POST /api/v1/career/changes/{id}/decide, GET /api/v1/career/resumes/{id}/export-docx |
| F24 | Company-Specific Provenance Interview Prep | Career Intelligence | PASS | 1/1 | 22.53 | Builds tailored company & role preparation briefs with separated verified company sources vs. community forum reports. | **UI:** Sidebar -> Career -> Company Prep tab -> Enter company & role -> Generate Prep. <br> **Chat/Voice:** Also asks live web research sources when available. <br> **API:** POST /api/v1/career/company-prep |
| F25 | Adaptive AI Mock Interview & 7-Day Coaching Rubric | AI Mock Interview | PASS | 3/3 | 70.31 | Conducts strict/coaching technical interviews with tie-breaker follow-ups, 0-5 rubric scoring, 7-day improvement plan, and longitudinal skill tracking. | **UI:** Sidebar -> Career -> Mock Interview tab -> Choose topic, mode & start session. <br> **Chat/Voice:** Say "Hey MIRA, start a mock interview on SQL" (Voice: start_mock_interview). <br> **API:** POST /api/v1/interviews, POST /api/v1/interviews/{id}/answer, GET /api/v1/interviews/{id}/report, GET /api/v1/progress/skills |
| F26 | Personalized Learning Roadmaps & Resource Research | Learning & Skill Development | PASS | 4/4 | 143.40 | Generates role-tailored step-by-step roadmaps and fetches official docs, tutorials, labs, certifications, workshops, and upcoming events. | **UI:** Sidebar -> Timeline -> Learning -> Learner Profile & New Goal Roadmap -> Research Resources. <br> **Chat/Voice:** Say "Hey MIRA, I want to learn Amazon Cloud" (Voice: create_learning_roadmap). <br> **API:** PUT /api/v1/learning/profile, POST /api/v1/learning/goals, POST /learning/goals/{id}/approve, POST /learning/goals/{id}/research |
| F27 | Work-Context Explanations, Guided Labs & Friendly Companion | Learning & Skill Development | PASS | 4/4 | 83.71 | Explains technical concepts grounded in the user's real stack/projects, builds hands-on labs, stores checkpoints in memory, and checks reminders/calls for daily study recommendations. | **UI:** Sidebar -> Timeline -> Learning -> Concept Explainer, Hands-On Lab Generator & Companion Check-In. <br> **Chat/Voice:** Say "Hey MIRA, explain IAM roles for my daily Databricks work" (Voice: explain_learning_concept, log_learning_checkpoint, get_learning_companion_update). <br> **API:** POST /api/v1/learning/goals/{id}/explain, POST /lab, POST /checkpoint, GET /api/v1/learning/companion |
| F28 | AI Delivery Copilot (GitHub Sync, Assignment, Docs & Code Assist) | Project & Delivery Management | PASS | 5/5 | 16858.34 | Links tasks, milestones, team capacity/skills, GitHub commits/PRs, repo-grounded docs, code debugging, executive status reports, and approval audit logs. | **UI:** Sidebar -> Timeline -> Projects -> Delivery Intelligence, Assignment, GitHub Sync, Docs & Code Assist tabs. <br> **Chat/Voice:** Say "Hey MIRA, give me a delivery update on Checkout Revamp" (Voice: get_project_delivery_update, ask_delivery_copilot). <br> **API:** POST/GET /api/v1/projects, /github/events, /tasks/{id}/recommend-assignee, /status-update, /docs/generate, /code-assist, /ask, /audit |
| F29 | Supervised Smart Browser Automation (ego lite & Approval Gates) | Smart Automation & Browser Control | PASS | 5/5 | 198.68 | Generates policy-checked browser plans, pauses on sensitive submits/logins for exact-payload SHA-256 fingerprint approval, masks PII artifacts, and logs full audit trails. | **UI:** Sidebar -> Settings -> ego lite Automation -> Domain Permissions, Workflow Builder & Pending Approvals. <br> **Chat/Voice:** Say "Hey MIRA, open supplier portal and prepare quote form" (Voice: browser_control, run_supervised_browser_workflow). <br> **API:** GET /api/v1/automation/browser/status, PUT /permissions/domains, POST /tasks, /plan, /runs, /approvals/{id}/decision, GET /audit |
| F30 | IST Clock Scheduling, RRULE Recurrence & Reminder Lifecycle | Personal Scheduling & Reminders | PASS | 4/4 | 114.59 | Parses IST natural-language dates/times (e.g., 3:00 p.m.) and RFC 5545 RRULE recurrences, with snooze, completion, and clean deletion. | **UI:** Sidebar -> Timeline -> Reminders -> NL Scheduler box, Snooze/Done/Delete buttons. <br> **Chat/Voice:** Say "Hey MIRA, remind me for Teams call at 3:00 p.m." (Voice: create_reminder, snooze_reminder_tool, complete_reminder, delete_reminder). <br> **API:** POST /api/v1/assistant/interpret, POST/GET/PATCH/DELETE /api/v1/reminders, POST /reminders/{id}/snooze\|complete |
| F31 | Calendar Availability, Event Proposals & Follow-Up Rules | Personal Scheduling & Reminders | PASS | 4/4 | 109.60 | Finds conflict-free calendar slots respecting quiet hours, drafts event proposals & business-day follow-up emails queued for user approval, and tracks delivery metrics. | **UI:** Sidebar -> Timeline -> Reminders -> Quiet Hours / Availability & Approvals sub-panels. <br> **Chat/Voice:** Ask "Hey MIRA, check my calendar availability for 30 minutes" (Voice: check_calendar_availability). <br> **API:** PUT /api/v1/scheduling/preferences, POST /calendar/availability, POST /calendar/events/proposals, POST /followups, GET /scheduling/approvals, GET /scheduling/metrics |
| F32 | Evidence-First Work Capture & Daily Confirmation | AI Insights & Proactive Assistant | PASS | 3/3 | 43.36 | Captures voice/manual work updates with SHA-256 content hashes and evidence classes A-E, auto-detects blockers, and requires user confirmation. | **UI:** Sidebar -> Timeline -> AI Insights -> Work Capture & Review tab. <br> **Chat/Voice:** Say "Hey MIRA, log my work update: fixed SQLite timeout; blocked on DevOps secret" (Voice: capture_work_update). <br> **API:** POST /api/v1/work-activities, GET /api/v1/work-activities, PATCH /api/v1/work-activities/{id} |
| F33 | Explicit Blocker Lifecycle & Weighted Ranked Proactive Insights | AI Insights & Proactive Assistant | PASS | 4/4 | 89.98 | Separates true blockers (owner/ETA/cause/impact) from stale tasks, scores insights (0.35U + 0.30I + 0.20G + 0.15A), and learns from accept/dismiss/snooze feedback. | **UI:** Sidebar -> Timeline -> AI Insights -> Ranked Insights & Blockers tab. <br> **Chat/Voice:** Ask "Hey MIRA, what are my ranked proactive insights and blockers?" <br> **API:** GET /api/v1/blockers, PATCH /api/v1/blockers/{id}, GET /api/v1/insights/ranked, POST /insights/{id}/feedback, GET /api/v1/insights |
| F34 | Grounded Achievement Claims & Weekly/Appraisal DOCX Reports | AI Insights & Proactive Assistant | PASS | 4/4 | 149.73 | Blocks fabricated percentage/metric claims without baseline+observed evidence, builds versioned Weekly & Quarterly/Annual Appraisal reports, and exports Word (.docx). | **UI:** Sidebar -> Timeline -> AI Insights -> Weekly & Appraisal Reports / Achievement Claim Ledger tabs. <br> **Chat/Voice:** Say "Hey MIRA, generate my weekly work summary report" (Voice: generate_weekly_summary_report). <br> **API:** POST/PATCH /api/v1/claims, POST /api/v1/reports/weekly/generate, POST /reports/appraisal/generate, POST /reports/{id}/confirm, GET /reports/{id}/export-docx |
| F35 | Full-Stack Dashboard UI & Interactive Views (Live Browser) | Frontend UI (Next.js) | PASS | 4/4 | 19395.54 | Renders Overview, Voice, Memory, Timeline (5 modules + AI Insights 4 studio tabs), Career Studio, and Settings (Account/Gmail/MCP/Docs/ego lite) with zero console or runtime errors. | **UI:** Open http://localhost:3000 -> Navigate via Left Sidebar (or Mobile Bottom Bar) across all 6 sections and sub-tabs. <br> **Chat/Voice:** Quick Command Bar at top of Overview or Sidebar -> Voice triggers live UI state updates. <br> **API:** Next.js App Router at / connected to FastAPI /api/v1/* |

## Detailed Feature Breakdown & Usage Guide

### F01. System Health & Active Module Registry (PASS — 3.33 ms)
- **Module**: Core Platform
- **What It Does**: Reports backend readiness, database backend, LiveKit/Gemini configuration, and all 10 active MIRA PRD modules.
- **Time Consumed**: `3.33 ms` (2/2 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Open MIRA Overview -> Live status pill at top bar & 'About MIRA' showcase modal.
  - **Chat / "Hey MIRA" Voice**: Ask: 'What modules are active?' or check system readiness banner.
  - **API Endpoints**: `GET /api/v1/health, GET /api/v1/modules`
- **Observed Output**: db=sqlite, active_modules=10

### F02. User Registration, Login & JWT Session (PASS — 150.18 ms)
- **Module**: Auth & Security
- **What It Does**: Creates isolated user accounts hashed with Argon2 and issues Bearer JWT tokens scoped per user across all APIs.
- **Time Consumed**: `150.18 ms` (3/3 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Settings -> Account, Gmail, MCP & Privacy -> Sign In / Register card.
  - **Chat / "Hey MIRA" Voice**: N/A (authenticates Chat & Voice sessions via Bearer JWT).
  - **API Endpoints**: `POST /api/v1/auth/register, POST /api/v1/auth/login, GET /api/v1/auth/me`
- **Observed Output**: registered+logged in feature.auth@mira.ai via JWT + Argon2

### F03. Read-Only Source Code Diagnostics (PASS — 6850.44 ms)
- **Module**: Diagnostics
- **What It Does**: Searches and reads MIRA source code to diagnose bugs (e.g., missed reminders) with strict read-only guardrails—never modifies files.
- **Time Consumed**: `6850.44 ms` (3/3 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Voice -> Chat panel -> ask MIRA why an issue happened in source code.
  - **Chat / "Hey MIRA" Voice**: Ask or say "Hey MIRA, inspect the codebase for why my 3pm reminder failed without modifying files." (Voice: diagnose_codebase_issue / search_codebase / read_code_file)
  - **API Endpoints**: `POST /api/v1/diagnostics/search, POST /api/v1/diagnostics/read, POST /api/v1/diagnostics/inspect`
- **Observed Output**: matches=4, read_only=True

### F04. Natural Chat & Orchestrator Tool Execution (PASS — 140.28 ms)
- **Module**: AI Voice & Conversation
- **What It Does**: Runs conversational AI with intent routing, persistent turn history, inference traces, and tool calling.
- **Time Consumed**: `140.28 ms` (4/4 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Voice -> Chat panel (right column) or Overview -> Voice Hub -> Chat.
  - **Chat / "Hey MIRA" Voice**: Type or say "Hey MIRA, create a high priority task to review Databricks pipeline."
  - **API Endpoints**: `POST /api/v1/chat, GET /api/v1/conversations, GET /api/v1/conversations/{id}`
- **Observed Output**: conv_id=6a276d3b..., traces=3

### F05. Multilingual & Code-Mixed Switching (EN/TA/TE/HI) (PASS — 603.75 ms)
- **Module**: AI Voice & Conversation
- **What It Does**: Detects script and Romanized Tamil/Telugu/Hindi code-mixing per turn, adapts reply language, and supports manual locks/overrides.
- **Time Consumed**: `603.75 ms` (5/5 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Voice -> Language selector pill or Chat input in EN/TA/TE/HI.
  - **Chat / "Hey MIRA" Voice**: Speak or type naturally in Tamil/Telugu/Hindi, or say "talk in Telugu" / "switch to auto".
  - **API Endpoints**: `POST /api/v1/chat, PATCH /api/v1/preferences/voice`
- **Observed Output**: Verified EN, Tamil (native+Roman), Telugu (native+lock), and Hindi one-turn override

### F06. Emotion-Aware Tone Adaptation & Opt-Out Gate (PASS — 229.04 ms)
- **Module**: AI Voice & Conversation
- **What It Does**: Detects urgent/stressed/celebratory tone cues to tailor empathy and enforces instant neutral fallback when emotion_adaptation consent is disabled.
- **Time Consumed**: `229.04 ms` (3/3 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Settings -> Account, Gmail, MCP & Privacy -> Emotion Adaptation toggle.
  - **Chat / "Hey MIRA" Voice**: Say "I am overwhelmed with deadlines" or trigger via Voice tool analyze_tone_cue.
  - **API Endpoints**: `PUT /api/v1/privacy/consent, POST /api/v1/chat`
- **Observed Output**: stressed->calm_and_supportive, opted_out->neutral

### F07. LiveKit Voice Companion, "Hey MIRA" Wake & Voice Tools (PASS — 166.60 ms)
- **Module**: AI Voice & Conversation
- **What It Does**: Provides real-time LiveKit WebRTC voice sessions, ephemeral Whisper fallback transcription, voice persona settings, background 'Hey MIRA' wake word, and 27 hands-free function tools.
- **Time Consumed**: `166.60 ms` (5/5 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Top header "Hey MIRA" button or Sidebar -> Voice -> Connect Live Voice / Voice Preferences.
  - **Chat / "Hey MIRA" Voice**: Say "Hey MIRA" aloud followed by any command (or click the floating Agent popup).
  - **API Endpoints**: `POST /api/v1/voice/session, POST /api/v1/voice/token, POST /api/v1/voice/transcribe, GET /api/v1/voice/health, PATCH /api/v1/preferences/voice`
- **Observed Output**: whisper=faster-whisper:base, voice_tools_ok=True

### F08. Governed Memory CRUD & Hybrid Semantic Search (PASS — 79.77 ms)
- **Module**: Personal Memory & Knowledge
- **What It Does**: Stores, searches (hybrid lexical + RRF), updates, and deletes structured personal/technical memories and key-value preferences.
- **Time Consumed**: `79.77 ms` (5/5 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Memory -> Search bar / Add Memory card / Key-Value Preferences.
  - **Chat / "Hey MIRA" Voice**: Say "Hey MIRA, remember that I prefer pgvector" or "What do I remember about pgvector?"
  - **API Endpoints**: `POST /api/v1/memories, GET /api/v1/memories/search, PATCH/DELETE /api/v1/memories/{id}, PUT /api/v1/preferences`
- **Observed Output**: Created, patched, RRF-searched, saved KV preference, and deleted memory

### F09. Sensitivity Gate, Candidate Approval & Archive (PASS — 157.79 ms)
- **Module**: Personal Memory & Knowledge
- **What It Does**: Automatically holds secrets/tokens as 'candidate' memories until the user explicitly approves or archives them.
- **Time Consumed**: `157.79 ms` (3/3 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Memory -> Candidate Queue -> Approve or Archive button.
  - **Chat / "Hey MIRA" Voice**: Mention any sensitive token in chat; review pending candidates in Memory Vault.
  - **API Endpoints**: `GET /api/v1/memories?status=candidate, POST /api/v1/memories/{id}/approve, POST /api/v1/memories/{id}/archive`
- **Observed Output**: Sensitive secret held -> approved -> archived (12ab6390...)

### F10. Memory Conflict Detection, Revision Ledger & Isolation (PASS — 249.17 ms)
- **Module**: Personal Memory & Knowledge
- **What It Does**: Detects contradicting facts, queues conflict resolution, preserves append-only version history on edits, and isolates records per user.
- **Time Consumed**: `249.17 ms` (4/4 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Memory -> Open Conflicts panel -> Choose Old / Use New -> Correction Form.
  - **Chat / "Hey MIRA" Voice**: Tell MIRA an updated fact (e.g., "Actually I switched to SQLite") to open a conflict.
  - **API Endpoints**: `GET /api/v1/memories/conflicts/open, POST /api/v1/memories/conflicts/{id}/resolve, POST /api/v1/memories/{id}/corrections`
- **Observed Output**: Detected contradiction -> resolved -> created version correction -> enforced 404 cross-user isolation

### F11. Episodic Memory, Routine Detection & Consolidation (PASS — 47.08 ms)
- **Module**: Personal Memory & Knowledge
- **What It Does**: Projects live WorkingContext per conversation, records timestamped episodic highlights, detects repeated routines, and consolidates episodes.
- **Time Consumed**: `47.08 ms` (4/4 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Memory -> Episodic & Consolidation cards -> Run Consolidation.
  - **Chat / "Hey MIRA" Voice**: Maintained automatically during chat turns and surfaced into WorkingContext.
  - **API Endpoints**: `GET /api/v1/episodes, GET /api/v1/routines, GET /api/v1/conversations/{id}/context, POST /api/v1/consolidation/run`
- **Observed Output**: episodes=1, routines=0, consolidation=ok

### F12. Trust-Tiered Deep Research Jobs (PASS — 68.83 ms)
- **Module**: Personal Memory & Knowledge
- **What It Does**: Runs web/source-backed research jobs, scores source trust tiers, and stores verified claims linked to citations.
- **Time Consumed**: `68.83 ms` (3/3 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Memory -> Deep Research card -> Submit topic/question.
  - **Chat / "Hey MIRA" Voice**: Ask "Hey MIRA, search the web for pgvector indexing best practices." (Voice: search_web)
  - **API Endpoints**: `POST /api/v1/research/jobs, GET /api/v1/research/jobs, GET /api/v1/research/jobs/{id}`
- **Observed Output**: research_job=2ce04ad3..., sources=1

### F13. Privacy Consent, JSON Export & Full Data Deletion (PASS — 115.65 ms)
- **Module**: Privacy & Governance
- **What It Does**: Manages granular privacy consents, exports full structured JSON archives of user data, and performs cascading deletion across all user tables.
- **Time Consumed**: `115.65 ms` (3/3 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Settings -> Account, Gmail, MCP & Privacy -> Export My Data / Delete All Data.
  - **Chat / "Hey MIRA" Voice**: Triggered through Settings privacy controls.
  - **API Endpoints**: `GET/PUT /api/v1/privacy/consent, POST /api/v1/privacy/export, POST /api/v1/export, POST /api/v1/privacy/delete`
- **Observed Output**: Verified full JSON export and complete privacy data wipe on isolated account

### F14. Multi-Item Capture & Work/Personal Scope Classification (PASS — 66.95 ms)
- **Module**: Daily Activity & Productivity
- **What It Does**: Splits compound natural-language dumps into scoped WORK/PERSONAL/UNCLASSIFIED tasks with clarification prompts and audited re-scoping.
- **Time Consumed**: `66.95 ms` (2/2 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Timeline -> Activities & Planner -> Quick Capture / Work vs Personal Inbox.
  - **Chat / "Hey MIRA" Voice**: Say "Hey MIRA, finish the client report and buy groceries; groceries are personal." (MCP: capture_to_inbox)
  - **API Endpoints**: `POST /api/v1/captures, POST /api/v1/tasks/{task_id}/scope`
- **Observed Output**: Split 3 tasks + 1 clarification, re-scoped clinic -> PERSONAL

### F15. Scoped Task Lifecycle & Note-to-Task Extraction (PASS — 84.46 ms)
- **Module**: Daily Activity & Productivity
- **What It Does**: Creates/updates/completes Work & Personal tasks and splits line-by-line scoped notes directly into executable tasks.
- **Time Consumed**: `84.46 ms` (3/3 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Timeline -> Activities & Planner -> Tasks list & Notes -> Convert to Tasks.
  - **Chat / "Hey MIRA" Voice**: Say "Hey MIRA, create a task..." or "Complete task..." (Voice: create_task, complete_task; MCP: task_create, note_create)
  - **API Endpoints**: `POST/GET /api/v1/tasks, PATCH /api/v1/tasks/{id}, POST /api/v1/tasks/{id}/complete, POST /api/v1/notes/{id}/to-tasks`
- **Observed Output**: Completed WORK task and converted PERSONAL note into 2 scoped tasks

### F16. Constraint-Based Daily Planner & Block Locking (PASS — 86.81 ms)
- **Module**: Daily Activity & Productivity
- **What It Does**: Builds time-blocked daily schedules inside configured work hours, supports locking time blocks, accepting plans, and flagging missed blocks.
- **Time Consumed**: `86.81 ms` (4/4 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Timeline -> Activities & Planner -> Generate Daily Plan / Lock Block / Accept Plan.
  - **Chat / "Hey MIRA" Voice**: Ask MIRA in chat or invoke MCP tool plan_generate / plan_preview.
  - **API Endpoints**: `POST /api/v1/plans/generate, GET /api/v1/plans/today, POST /api/v1/plans/blocks/{id}/lock, POST /api/v1/plans/{id}/accept, GET /api/v1/plans/missed`
- **Observed Output**: Generated plan with 5 blocks, locked & accepted

### F17. Deep Focus Timer & Activity Tracking (PASS — 60.62 ms)
- **Module**: Daily Activity & Productivity
- **What It Does**: Tracks live start/stop focus sessions, logs categorized daily activities, computes 7-day summaries, and records append-only activity events.
- **Time Consumed**: `60.62 ms` (3/3 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Timeline -> Activities & Planner -> Focus Timer Start/Stop & Activity Logger.
  - **Chat / "Hey MIRA" Voice**: Say "Hey MIRA, log 45 minutes of coding" (Voice: log_activity; MCP: activity_log).
  - **API Endpoints**: `POST/GET /api/v1/activities, GET /api/v1/activities/summary, POST /api/v1/focus/start, POST /api/v1/focus/{id}/stop, GET /api/v1/activity/events`
- **Observed Output**: Logged 45m activity, ran focus session, events=9

### F18. Scoped Daily Productivity Report (PASS — 21.72 ms)
- **Module**: Daily Activity & Productivity
- **What It Does**: Aggregates tasks, focus time, and activity events isolated cleanly by WORK or PERSONAL scope for any date.
- **Time Consumed**: `21.72 ms` (1/1 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Timeline -> Activities & Planner -> Daily Report viewer (Work / Personal filter).
  - **Chat / "Hey MIRA" Voice**: Say "Hey MIRA, give me my daily summary" (Voice: get_daily_summary; MCP: daily_report).
  - **API Endpoints**: `GET /api/v1/reports/daily?scope=WORK|PERSONAL`
- **Observed Output**: WORK keys=['date', 'scope_filter', 'completed_count', 'open_count']

### F19. Google Workspace Local Sync, OAuth & Gmail Digest (PASS — 36.19 ms)
- **Module**: Integrations
- **What It Does**: Connects personal Gmail/Calendar via zero-cost local sync or OAuth PKCE, syncs calendar events, and summarizes prioritized inbox digests.
- **Time Consumed**: `36.19 ms` (4/4 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Settings -> Account, Gmail, MCP & Privacy -> Google Workspace / Gmail card.
  - **Chat / "Hey MIRA" Voice**: Ask MIRA for Gmail inbox digest or invoke MCP tool gmail_inbox_digest.
  - **API Endpoints**: `POST /api/v1/integrations/google/connect-local, POST /oauth/start, POST /sync, GET /gmail/digest`
- **Observed Output**: connected=rakesh.feature@gmail.com, sync & gmail digest ok

### F20. 13-Tool Model Context Protocol (MCP) Gateway (PASS — 191.95 ms)
- **Module**: Integrations & MCP
- **What It Does**: Exposes 13 standardized MCP tools (tasks, notes, capture, planning, focus activity, daily report, calendar, Gmail digest, supervised browser action).
- **Time Consumed**: `191.95 ms` (14/14 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Settings -> Account, Gmail, MCP & Privacy -> MCP Server Inspector.
  - **Chat / "Hey MIRA" Voice**: Callable by external MCP clients (e.g., Antigravity / Claude Desktop) via backend/app/modules/mcp/server.py.
  - **API Endpoints**: `GET /api/v1/integrations/mcp/tools, POST /api/v1/integrations/mcp/call`
- **Observed Output**: Listed & verified all 13 MCP Server tools end-to-end

### F21. Meeting Summaries & Document Intelligence (PASS — 69.07 ms)
- **Module**: Meeting & Document Intelligence
- **What It Does**: Extracts searchable text from PDF/DOCX/TXT uploads and generates structured meeting summaries with toggleable action items.
- **Time Consumed**: `69.07 ms` (4/4 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Settings -> Meetings & Docs -> Upload Document / Summarize Meeting.
  - **Chat / "Hey MIRA" Voice**: Say "Hey MIRA, search my documents for pgvector" (Voice: search_documents).
  - **API Endpoints**: `POST /api/v1/documents/upload, GET /api/v1/documents/search, POST /api/v1/meetings, POST /api/v1/meetings/{id}/action-items/{aid}/toggle`
- **Observed Output**: Uploaded & searched document, extracted meeting summary & toggled action item

### F22. Multi-Format Resume Ingestion (PDF/DOCX/Text) & Diagnostic Audit (PASS — 142.97 ms)
- **Module**: Career Intelligence
- **What It Does**: Extracts PDFs (with low-text OCR warning), DOCX, and pasted resumes, builds CandidateProfile, and audits section structure with honest scoring disclaimers.
- **Time Consumed**: `142.97 ms` (4/4 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Career -> Master Resume Studio -> Upload PDF/DOCX or Paste Resume.
  - **Chat / "Hey MIRA" Voice**: Upload or paste resume directly in Career studio.
  - **API Endpoints**: `POST /api/v1/career/resumes/upload, POST /api/v1/career/resumes/import-text, POST /api/v1/career/resumes/{id}/analyse, PATCH /api/v1/candidates/me/profile`
- **Observed Output**: Verified Text, Native PDF (PyMuPDF), Scanned OCR detection, and DOCX resume ingestion + audit

### F23. Job Description Matching, Truthful Tailoring & DOCX Export (PASS — 94.44 ms)
- **Module**: Career Intelligence
- **What It Does**: Scores skill matches and gaps against JDs, proposes anti-fabrication resume diffs requiring explicit user approval, and exports tailored .docx files.
- **Time Consumed**: `94.44 ms` (4/4 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Career -> JD Match & Tailoring -> Paste JD -> Match -> Tailor -> Approve Diffs -> Download DOCX.
  - **Chat / "Hey MIRA" Voice**: Operated inside Career studio workflow.
  - **API Endpoints**: `POST /api/v1/career/job-descriptions, POST /api/v1/career/matches, POST /api/v1/career/resumes/{id}/tailor, POST /api/v1/career/changes/{id}/decide, GET /api/v1/career/resumes/{id}/export-docx`
- **Observed Output**: Matched JD, generated 1 verified diff(s), exported DOCX (36706 bytes)

### F24. Company-Specific Provenance Interview Prep (PASS — 22.53 ms)
- **Module**: Career Intelligence
- **What It Does**: Builds tailored company & role preparation briefs with separated verified company sources vs. community forum reports.
- **Time Consumed**: `22.53 ms` (1/1 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Career -> Company Prep tab -> Enter company & role -> Generate Prep.
  - **Chat / "Hey MIRA" Voice**: Also asks live web research sources when available.
  - **API Endpoints**: `POST /api/v1/career/company-prep`
- **Observed Output**: Generated provenance-labeled Databricks company interview prep brief

### F25. Adaptive AI Mock Interview & 7-Day Coaching Rubric (PASS — 70.31 ms)
- **Module**: AI Mock Interview
- **What It Does**: Conducts strict/coaching technical interviews with tie-breaker follow-ups, 0-5 rubric scoring, 7-day improvement plan, and longitudinal skill tracking.
- **Time Consumed**: `70.31 ms` (3/3 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Career -> Mock Interview tab -> Choose topic, mode & start session.
  - **Chat / "Hey MIRA" Voice**: Say "Hey MIRA, start a mock interview on SQL" (Voice: start_mock_interview).
  - **API Endpoints**: `POST /api/v1/interviews, POST /api/v1/interviews/{id}/answer, GET /api/v1/interviews/{id}/report, GET /api/v1/progress/skills`
- **Observed Output**: Ran adaptive strict mock interview, generated 7-day plan & skill progress

### F26. Personalized Learning Roadmaps & Resource Research (PASS — 143.40 ms)
- **Module**: Learning & Skill Development
- **What It Does**: Generates role-tailored step-by-step roadmaps and fetches official docs, tutorials, labs, certifications, workshops, and upcoming events.
- **Time Consumed**: `143.40 ms` (4/4 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Timeline -> Learning -> Learner Profile & New Goal Roadmap -> Research Resources.
  - **Chat / "Hey MIRA" Voice**: Say "Hey MIRA, I want to learn Amazon Cloud" (Voice: create_learning_roadmap).
  - **API Endpoints**: `PUT /api/v1/learning/profile, POST /api/v1/learning/goals, POST /learning/goals/{id}/approve, POST /learning/goals/{id}/research`
- **Observed Output**: Created AWS roadmap + curated 7 resources/certifications/events

### F27. Work-Context Explanations, Guided Labs & Friendly Companion (PASS — 83.71 ms)
- **Module**: Learning & Skill Development
- **What It Does**: Explains technical concepts grounded in the user's real stack/projects, builds hands-on labs, stores checkpoints in memory, and checks reminders/calls for daily study recommendations.
- **Time Consumed**: `83.71 ms` (4/4 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Timeline -> Learning -> Concept Explainer, Hands-On Lab Generator & Companion Check-In.
  - **Chat / "Hey MIRA" Voice**: Say "Hey MIRA, explain IAM roles for my daily Databricks work" (Voice: explain_learning_concept, log_learning_checkpoint, get_learning_companion_update).
  - **API Endpoints**: `POST /api/v1/learning/goals/{id}/explain, POST /lab, POST /checkpoint, GET /api/v1/learning/companion`
- **Observed Output**: Explained in DE context, generated lab, checkpoint progress=25%

### F28. AI Delivery Copilot (GitHub Sync, Assignment, Docs & Code Assist) (PASS — 16858.34 ms)
- **Module**: Project & Delivery Management
- **What It Does**: Links tasks, milestones, team capacity/skills, GitHub commits/PRs, repo-grounded docs, code debugging, executive status reports, and approval audit logs.
- **Time Consumed**: `16858.34 ms` (5/5 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Timeline -> Projects -> Delivery Intelligence, Assignment, GitHub Sync, Docs & Code Assist tabs.
  - **Chat / "Hey MIRA" Voice**: Say "Hey MIRA, give me a delivery update on Checkout Revamp" (Voice: get_project_delivery_update, ask_delivery_copilot).
  - **API Endpoints**: `POST/GET /api/v1/projects, /github/events, /tasks/{id}/recommend-assignee, /status-update, /docs/generate, /code-assist, /ask, /audit`
- **Observed Output**: Verified Project, Milestone, Team Assignment Approval, GitHub PR Sync, Status Update, Docs, Code Assist & Audit

### F29. Supervised Smart Browser Automation (ego lite & Approval Gates) (PASS — 198.68 ms)
- **Module**: Smart Automation & Browser Control
- **What It Does**: Generates policy-checked browser plans, pauses on sensitive submits/logins for exact-payload SHA-256 fingerprint approval, masks PII artifacts, and logs full audit trails.
- **Time Consumed**: `198.68 ms` (5/5 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Settings -> ego lite Automation -> Domain Permissions, Workflow Builder & Pending Approvals.
  - **Chat / "Hey MIRA" Voice**: Say "Hey MIRA, open supplier portal and prepare quote form" (Voice: browser_control, run_supervised_browser_workflow).
  - **API Endpoints**: `GET /api/v1/automation/browser/status, PUT /permissions/domains, POST /tasks, /plan, /runs, /approvals/{id}/decision, GET /audit`
- **Observed Output**: ego_lite_exists=True, approved hashed fingerprint & captured audit/artifacts

### F30. IST Clock Scheduling, RRULE Recurrence & Reminder Lifecycle (PASS — 114.59 ms)
- **Module**: Personal Scheduling & Reminders
- **What It Does**: Parses IST natural-language dates/times (e.g., 3:00 p.m.) and RFC 5545 RRULE recurrences, with snooze, completion, and clean deletion.
- **Time Consumed**: `114.59 ms` (4/4 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Timeline -> Reminders -> NL Scheduler box, Snooze/Done/Delete buttons.
  - **Chat / "Hey MIRA" Voice**: Say "Hey MIRA, remind me for Teams call at 3:00 p.m." (Voice: create_reminder, snooze_reminder_tool, complete_reminder, delete_reminder).
  - **API Endpoints**: `POST /api/v1/assistant/interpret, POST/GET/PATCH/DELETE /api/v1/reminders, POST /reminders/{id}/snooze|complete`
- **Observed Output**: Parsed RRULE=FREQ=WEEKLY;BYDAY=MO,WE, scheduled IST reminder, snoozed, completed & deleted

### F31. Calendar Availability, Event Proposals & Follow-Up Rules (PASS — 109.60 ms)
- **Module**: Personal Scheduling & Reminders
- **What It Does**: Finds conflict-free calendar slots respecting quiet hours, drafts event proposals & business-day follow-up emails queued for user approval, and tracks delivery metrics.
- **Time Consumed**: `109.60 ms` (4/4 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Timeline -> Reminders -> Quiet Hours / Availability & Approvals sub-panels.
  - **Chat / "Hey MIRA" Voice**: Ask "Hey MIRA, check my calendar availability for 30 minutes" (Voice: check_calendar_availability).
  - **API Endpoints**: `PUT /api/v1/scheduling/preferences, POST /calendar/availability, POST /calendar/events/proposals, POST /followups, GET /scheduling/approvals, GET /scheduling/metrics`
- **Observed Output**: Checked free/busy slots, drafted calendar proposal, evaluated follow-up & checked metrics

### F32. Evidence-First Work Capture & Daily Confirmation (PASS — 43.36 ms)
- **Module**: AI Insights & Proactive Assistant
- **What It Does**: Captures voice/manual work updates with SHA-256 content hashes and evidence classes A-E, auto-detects blockers, and requires user confirmation.
- **Time Consumed**: `43.36 ms` (3/3 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Timeline -> AI Insights -> Work Capture & Review tab.
  - **Chat / "Hey MIRA" Voice**: Say "Hey MIRA, log my work update: fixed SQLite timeout; blocked on DevOps secret" (Voice: capture_work_update).
  - **API Endpoints**: `POST /api/v1/work-activities, GET /api/v1/work-activities, PATCH /api/v1/work-activities/{id}`
- **Observed Output**: Captured evidence-hashed work item & confirmed (blocker_id=477e7ec1...)

### F33. Explicit Blocker Lifecycle & Weighted Ranked Proactive Insights (PASS — 89.98 ms)
- **Module**: AI Insights & Proactive Assistant
- **What It Does**: Separates true blockers (owner/ETA/cause/impact) from stale tasks, scores insights (0.35U + 0.30I + 0.20G + 0.15A), and learns from accept/dismiss/snooze feedback.
- **Time Consumed**: `89.98 ms` (4/4 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Timeline -> AI Insights -> Ranked Insights & Blockers tab.
  - **Chat / "Hey MIRA" Voice**: Ask "Hey MIRA, what are my ranked proactive insights and blockers?"
  - **API Endpoints**: `GET /api/v1/blockers, PATCH /api/v1/blockers/{id}, GET /api/v1/insights/ranked, POST /insights/{id}/feedback, GET /api/v1/insights`
- **Observed Output**: Ranked 1 insights (top score=76.25), accepted & resolved blocker

### F34. Grounded Achievement Claims & Weekly/Appraisal DOCX Reports (PASS — 149.73 ms)
- **Module**: AI Insights & Proactive Assistant
- **What It Does**: Blocks fabricated percentage/metric claims without baseline+observed evidence, builds versioned Weekly & Quarterly/Annual Appraisal reports, and exports Word (.docx).
- **Time Consumed**: `149.73 ms` (4/4 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Sidebar -> Timeline -> AI Insights -> Weekly & Appraisal Reports / Achievement Claim Ledger tabs.
  - **Chat / "Hey MIRA" Voice**: Say "Hey MIRA, generate my weekly work summary report" (Voice: generate_weekly_summary_report).
  - **API Endpoints**: `POST/PATCH /api/v1/claims, POST /api/v1/reports/weekly/generate, POST /reports/appraisal/generate, POST /reports/{id}/confirm, GET /reports/{id}/export-docx`
- **Observed Output**: Rejected ungrounded metric, confirmed grounded claim, generated & exported Weekly DOCX (37473 bytes) + Appraisal report

### F35. Full-Stack Dashboard UI & Interactive Views (Live Browser) (PASS — 19395.54 ms)
- **Module**: Frontend UI (Next.js)
- **What It Does**: Renders Overview, Voice, Memory, Timeline (5 modules + AI Insights 4 studio tabs), Career Studio, and Settings (Account/Gmail/MCP/Docs/ego lite) with zero console or runtime errors.
- **Time Consumed**: `19395.54 ms` (4/4 assertions verified)
- **How User Can Trigger or Use It**:
  - **UI Path**: Open http://localhost:3000 -> Navigate via Left Sidebar (or Mobile Bottom Bar) across all 6 sections and sub-tabs.
  - **Chat / "Hey MIRA" Voice**: Quick Command Bar at top of Overview or Sidebar -> Voice triggers live UI state updates.
  - **API Endpoints**: `Next.js App Router at / connected to FastAPI /api/v1/*`
- **Observed Output**: Verified all 6 Sidebar sections & sub-tabs in Citro Labs ego lite (0 console/page errors)
