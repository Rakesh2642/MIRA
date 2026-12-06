# MIRA Exhaustive End-to-End API & Tool Timing Report

- **Generated:** 2026-12-06T10:03:17.881765+00:00
- **Total Timed Checks:** 184/184 passed (0 failed)
- **Total Measured Execution Time:** 24226.6 ms
- **Scope:** All FastAPI endpoints, all 18 Voice Agent tools, all 13 MCP tools, and 14 Orchestrator internal tools (`LLM_PROVIDER=local`, isolated SQLite `testing_suite.db` cleaned on exit).

## 1. Module Timing Summary

| Module | Passed / Total | Min (ms) | Avg (ms) | p95 (ms) | Max (ms) | Total (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| 0. Core & Auth | 20/20 | 1.14 | 37.97 | 263.69 | 263.69 | 759.35 |
| 1. AI Voice & Conversation | 39/39 | 0.01 | 291.85 | 250.22 | 10312.9 | 11382.07 |
| 2. Personal Memory & Knowledge | 33/33 | 5.08 | 19.29 | 74.91 | 82.73 | 636.62 |
| 3. Daily Activity, Productivity & MCP | 72/72 | 2.68 | 153.13 | 33.22 | 9926.72 | 11025.04 |
| 4. Career Intelligence & Mock Interview | 20/20 | 7.03 | 21.18 | 39.15 | 39.15 | 423.52 |

## 2. Complete Per-API & Per-Tool Timing Breakdown

| # | Module | Type | Endpoint / Tool | Description | Status | Duration (ms) | Detail |
| :---: | :--- | :--- | :--- | :--- | :---: | :---: | :--- |
| 1 | 0. Core & Auth | API | `GET /api/v1/health` | Backend & DB health check | PASS (200) | **144.09** | db=sqlite |
| 2 | 0. Core & Auth | API | `GET /api/v1/modules` | List all 10 PRD modules | PASS (200) | **4.59** | modules=10 |
| 3 | 0. Core & Auth | API | `POST /api/v1/auth/register` | Register primary user (Argon2 + JWT) | PASS (201) | **263.69** |  |
| 4 | 0. Core & Auth | API | `POST /api/v1/auth/register` | Register secondary isolation user | PASS (201) | **122.94** |  |
| 5 | 0. Core & Auth | API | `POST /api/v1/auth/login` | Login with email & Argon2 password | PASS (200) | **112.55** |  |
| 6 | 0. Core & Auth | API | `GET /api/v1/auth/me` | Inspect authenticated profile (/auth/me) | PASS (200) | **9.1** | suite.primary@mira.ai |
| 7 | 1. AI Voice & Conversation | API | `GET /api/v1/voice/health` | Voice pipeline health (ASR, TTS, LiveKit, Ollama, privacy) | PASS (200) | **250.22** | whisper=faster-whisper:base |
| 8 | 1. AI Voice & Conversation | API | `POST /api/v1/voice/token` | Request LiveKit JWT token | PASS (200) | **5.99** |  |
| 9 | 1. AI Voice & Conversation | API | `POST /api/v1/voice/session` | Initialize multilingual voice session | PASS (200) | **102.94** | persona=Leda |
| 10 | 1. AI Voice & Conversation | API | `POST /api/v1/voice/transcribe` | Ephemeral ASR endpoint validation check | PASS (400) | **8.51** | rejected empty audio cleanly |
| 11 | 1. AI Voice & Conversation | API | `GET /api/v1/preferences/voice` | Read voice & language preference | PASS (200) | **8.91** |  |
| 12 | 1. AI Voice & Conversation | API | `PATCH /api/v1/preferences/voice` | Update register=everyday & speed=1.05 | PASS (200) | **20.52** |  |
| 13 | 1. AI Voice & Conversation | API | `POST /api/v1/chat` | Chat turn: Tamil + English code-mix + urgent tone hint | PASS (200) | **101.4** | ta->ta |
| 14 | 1. AI Voice & Conversation | API | `POST /api/v1/chat` | Chat turn: Mid-session auto switch to Telugu | PASS (200) | **84.17** | te->te |
| 15 | 1. AI Voice & Conversation | API | `POST /api/v1/chat` | Chat turn: Romanized Tamil auto-detection | PASS (200) | **67.93** | roman->ta |
| 16 | 1. AI Voice & Conversation | API | `POST /api/v1/chat` | Chat turn: Manual persistent lock ('talk in Telugu') | PASS (200) | **85.5** | locked=te |
| 17 | 1. AI Voice & Conversation | API | `POST /api/v1/chat` | Chat turn: Manual restore Auto ('switch to auto') | PASS (200) | **76.35** |  |
| 18 | 1. AI Voice & Conversation | API | `POST /api/v1/chat` | Chat turn: One-turn Hindi override | PASS (200) | **63.67** | en->hi |
| 19 | 1. AI Voice & Conversation | API | `GET /api/v1/conversations` | List user conversations | PASS (200) | **7.25** |  |
| 20 | 1. AI Voice & Conversation | API | `GET /api/v1/conversations/d0f3f34d-aad1-40cf-be09-54160f506846/messages` | Fetch flat messages for conversation | PASS (200) | **10.54** |  |
| 21 | 1. AI Voice & Conversation | API | `GET /api/v1/conversations/d0f3f34d-aad1-40cf-be09-54160f506846` | Fetch Conversation detail + Turn & InferenceTrace latencies | PASS (200) | **16.22** | turns=12, traces=18 |
| 22 | 1. AI Voice & Conversation | API | `GET /api/v1/privacy/consent` | List user consent records | PASS (200) | **25.96** |  |
| 23 | 1. AI Voice & Conversation | API | `PUT /api/v1/privacy/consent` | Disable emotion_adaptation consent | PASS (200) | **34.91** |  |
| 24 | 1. AI Voice & Conversation | API | `POST /api/v1/chat` | Verify neutral tone fallback after emotion opt-out | PASS (200) | **66.05** | tone=neutral |
| 25 | 1. AI Voice & Conversation | Voice Tool | `voice.create_task` | Voice create_task tool | PASS (OK) | **2.11** |  |
| 26 | 1. AI Voice & Conversation | Voice Tool | `voice.list_pending_tasks` | Voice list_pending_tasks tool | PASS (OK) | **1.84** |  |
| 27 | 1. AI Voice & Conversation | Voice Tool | `voice.complete_task` | Voice complete_task tool | PASS (OK) | **3.13** |  |
| 28 | 1. AI Voice & Conversation | Voice Tool | `voice.log_activity` | Voice log_activity tool | PASS (OK) | **1.54** |  |
| 29 | 1. AI Voice & Conversation | Voice Tool | `voice.save_memory` | Voice save_memory tool | PASS (OK) | **1.55** |  |
| 30 | 1. AI Voice & Conversation | Voice Tool | `voice.search_memory` | Voice search_memory tool | PASS (OK) | **1.95** |  |
| 31 | 1. AI Voice & Conversation | Voice Tool | `voice.search_web` | Voice search_web tool | PASS (OK) | **0.01** |  |
| 32 | 1. AI Voice & Conversation | Voice Tool | `voice.browser_control` | Voice browser_control tool (ego lite) | PASS (OK) | **1.64** |  |
| 33 | 1. AI Voice & Conversation | Voice Tool | `voice.get_daily_summary` | Voice get_daily_summary tool | PASS (OK) | **1.63** |  |
| 34 | 1. AI Voice & Conversation | Voice Tool | `voice.create_learning_roadmap` | Voice create_learning_roadmap tool | PASS (OK) | **1.47** |  |
| 35 | 1. AI Voice & Conversation | Voice Tool | `voice.create_project` | Voice create_project tool | PASS (OK) | **1.48** |  |
| 36 | 1. AI Voice & Conversation | Voice Tool | `voice.list_projects` | Voice list_projects tool | PASS (OK) | **1.48** |  |
| 37 | 1. AI Voice & Conversation | Voice Tool | `voice.create_reminder` | Voice create_reminder tool (3:00 p.m. clock time) | PASS (OK) | **2.23** |  |
| 38 | 1. AI Voice & Conversation | Voice Tool | `voice.list_reminders` | Voice list_reminders tool | PASS (OK) | **1.96** |  |
| 39 | 1. AI Voice & Conversation | Voice Tool | `voice.delete_reminder` | Voice delete_reminder tool | PASS (OK) | **1.64** |  |
| 40 | 1. AI Voice & Conversation | Voice Tool | `voice.search_codebase` | Voice read-only search_codebase tool | PASS (OK) | **10312.9** |  |
| 41 | 1. AI Voice & Conversation | Voice Tool | `voice.read_code_file` | Voice read-only read_code_file tool | PASS (OK) | **1.42** |  |
| 42 | 1. AI Voice & Conversation | Voice Tool | `voice.start_mock_interview` | Voice start_mock_interview tool | PASS (OK) | **1.63** |  |
| 43 | 1. AI Voice & Conversation | Voice Tool | `voice.search_documents` | Voice search_documents tool | PASS (OK) | **1.64** |  |
| 44 | 1. AI Voice & Conversation | Voice Tool | `voice.set_language_mode` | Voice set_language_mode tool | PASS (OK) | **1.77** |  |
| 45 | 1. AI Voice & Conversation | Voice Tool | `voice.analyze_tone_cue` | Voice analyze_tone_cue tool | PASS (OK) | **0.01** |  |
| 46 | 2. Personal Memory & Knowledge | API | `POST /api/v1/memories` | Create active memory record | PASS (201) | **15.86** |  |
| 47 | 2. Personal Memory & Knowledge | API | `PATCH /api/v1/memories/5f9956fb-f94d-4464-9e0c-e145eebb62da` | Patch memory content | PASS (200) | **13.54** |  |
| 48 | 2. Personal Memory & Knowledge | API | `DELETE /api/v1/memories/5f9956fb-f94d-4464-9e0c-e145eebb62da` | Delete memory record | PASS (200) | **11.93** |  |
| 49 | 2. Personal Memory & Knowledge | API | `POST /api/v1/memory` | Create memory via Blueprint alias (/memory) | PASS (201) | **11.35** |  |
| 50 | 2. Personal Memory & Knowledge | API | `GET /api/v1/memory` | List memories via /memory alias | PASS (200) | **6.13** |  |
| 51 | 2. Personal Memory & Knowledge | API | `DELETE /api/v1/memory/a91e066b-ea15-4416-b823-5aca867f94a2` | Delete memory via /memory alias | PASS (200) | **11.93** |  |
| 52 | 2. Personal Memory & Knowledge | API | `PUT /api/v1/preferences` | Upsert KV preference | PASS (200) | **14.03** |  |
| 53 | 2. Personal Memory & Knowledge | API | `GET /api/v1/preferences` | List KV preferences | PASS (200) | **5.08** |  |
| 54 | 2. Personal Memory & Knowledge | API | `POST /api/v1/chat` | Sensitivity gate: hold secret as candidate | PASS (200) | **73.38** |  |
| 55 | 2. Personal Memory & Knowledge | API | `GET /api/v1/memories` | List candidate memories | PASS (200) | **7.24** | held=1 |
| 56 | 2. Personal Memory & Knowledge | API | `POST /api/v1/memories/37c4330e-e126-4eaa-ae4b-750e064d5947/approve` | Approve candidate -> active | PASS (200) | **19.13** |  |
| 57 | 2. Personal Memory & Knowledge | API | `POST /api/v1/memories/37c4330e-e126-4eaa-ae4b-750e064d5947/archive` | Archive memory -> archived | PASS (200) | **17.77** |  |
| 58 | 2. Personal Memory & Knowledge | API | `POST /api/v1/chat` | Auto-admit PostgreSQL stack fact | PASS (200) | **82.73** |  |
| 59 | 2. Personal Memory & Knowledge | API | `POST /api/v1/chat` | Trigger conflict (Actually I switched to SQLite) | PASS (200) | **74.91** |  |
| 60 | 2. Personal Memory & Knowledge | API | `GET /api/v1/memories/conflicts/open` | List open memory conflicts | PASS (200) | **9.02** |  |
| 61 | 2. Personal Memory & Knowledge | API | `POST /api/v1/memories/conflicts/3d33d7d9-b096-4129-9497-426a74c7b476/resolve` | Resolve conflict (resolved_use_new) | PASS (200) | **24.93** |  |
| 62 | 2. Personal Memory & Knowledge | API | `POST /api/v1/memories/42b9d01c-249f-48b2-ac2d-5088b2f78ccf/corrections` | Submit versioned correction | PASS (200) | **20.77** |  |
| 63 | 2. Personal Memory & Knowledge | API | `GET /api/v1/memories/42b9d01c-249f-48b2-ac2d-5088b2f78ccf` | Read memory detail & version history (User 1) | PASS (200) | **7.02** |  |
| 64 | 2. Personal Memory & Knowledge | API | `GET /api/v1/memories/42b9d01c-249f-48b2-ac2d-5088b2f78ccf` | Cross-user isolation check (User 2 -> 404) | PASS (404) | **5.14** |  |
| 65 | 2. Personal Memory & Knowledge | API | `GET /api/v1/memories/search` | Hybrid Lexical + RRF Memory Search | PASS (200) | **5.6** |  |
| 66 | 2. Personal Memory & Knowledge | API | `POST /api/v1/conversations` | Create explicit conversation | PASS (201) | **10.52** |  |
| 67 | 2. Personal Memory & Knowledge | API | `POST /api/v1/conversations/485df17e-64e9-4da6-b141-76c5073d8b64/messages` | Capture message + Outbox event | PASS (201) | **22.31** |  |
| 68 | 2. Personal Memory & Knowledge | API | `GET /api/v1/conversations/d0f3f34d-aad1-40cf-be09-54160f506846/context` | Inspect WorkingContext projection | PASS (200) | **5.22** |  |
| 69 | 2. Personal Memory & Knowledge | API | `GET /api/v1/episodes` | List episodic memories | PASS (200) | **5.82** |  |
| 70 | 2. Personal Memory & Knowledge | API | `GET /api/v1/routines` | List detected routine candidates | PASS (200) | **6.16** |  |
| 71 | 2. Personal Memory & Knowledge | API | `POST /api/v1/routines/nonexistent/confirm` | Routine confirm validation (404 guard) | PASS (404) | **5.66** |  |
| 72 | 2. Personal Memory & Knowledge | API | `POST /api/v1/consolidation/run` | Consolidate episodes into summary | PASS (200) | **5.46** |  |
| 73 | 2. Personal Memory & Knowledge | API | `POST /api/v1/research/jobs` | Ingest Research (Trust Tier A verification) | PASS (201) | **34.99** |  |
| 74 | 2. Personal Memory & Knowledge | API | `GET /api/v1/research/jobs` | List research jobs | PASS (200) | **6.04** |  |
| 75 | 2. Personal Memory & Knowledge | API | `GET /api/v1/research/jobs/6375a192-4c32-4725-ab2b-eb36b4078ea5` | Inspect research job claims & sources | PASS (200) | **9.26** |  |
| 76 | 2. Personal Memory & Knowledge | API | `POST /api/v1/privacy/export` | Privacy JSON Export (/privacy/export) | PASS (200) | **14.52** |  |
| 77 | 2. Personal Memory & Knowledge | API | `POST /api/v1/export` | Appendix A Export (/export) | PASS (200) | **10.54** |  |
| 78 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/projects` | Create Project | PASS (201) | **19.97** |  |
| 79 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/projects` | List Projects | PASS (200) | **7.68** |  |
| 80 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/projects/5b4a0b3f-0c81-40ee-9e25-54035985125d/milestones` | Add Project Milestone | PASS (201) | **16.75** |  |
| 81 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/projects/5b4a0b3f-0c81-40ee-9e25-54035985125d/milestones/6620472b-e6d1-4bbc-9a2f-f187d9f7ba49/toggle` | Toggle Project Milestone | PASS (200) | **16.93** |  |
| 82 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/captures` | Multi-item Capture (WORK+PERSONAL+UNCLASSIFIED) | PASS (201) | **85.5** |  |
| 83 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/tasks` | Create task directly | PASS (201) | **15.72** |  |
| 84 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/tasks` | List WORK tasks | PASS (200) | **7.22** |  |
| 85 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/tasks/8cb5e9ae-213b-4a25-a861-cd08fc032176/scope` | Change task scope -> PERSONAL | PASS (200) | **20.73** |  |
| 86 | 3. Daily Activity, Productivity & MCP | API | `PATCH /api/v1/tasks/8cb5e9ae-213b-4a25-a861-cd08fc032176` | Transition task status -> in_progress | PASS (200) | **16.86** |  |
| 87 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/tasks/e03f0bfb-55bd-4ef4-ab10-53be52b00c59/complete` | Complete task directly | PASS (200) | **12.89** |  |
| 88 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/projects/5b4a0b3f-0c81-40ee-9e25-54035985125d/state` | Compute Project State projection | PASS (200) | **11.79** |  |
| 89 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/notes` | Create PERSONAL note | PASS (201) | **17.13** |  |
| 90 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/notes` | Query scoped WORK notes | PASS (200) | **6.71** |  |
| 91 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/notes/37229e3e-76bb-4d82-939b-5d99554dc62b/to-tasks` | Convert PERSONAL note -> Tasks | PASS (200) | **22.3** |  |
| 92 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/plans/generate` | Generate constraint-based Daily Plan | PASS (200) | **30.32** |  |
| 93 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/plans/today` | Fetch today's schedule | PASS (200) | **7.02** |  |
| 94 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/plans/blocks/9d3474ea-5d0e-4f5a-8734-4be1a9005f1e/lock` | Lock schedule block | PASS (200) | **13.83** |  |
| 95 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/plans/c17ab7a4-3864-444b-b44b-d5d5cd70b1c1/accept` | Accept daily schedule | PASS (200) | **18.71** |  |
| 96 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/plans/missed` | Detect missed/unconfirmed plan blocks | PASS (200) | **7.66** |  |
| 97 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/activities` | Log activity record | PASS (201) | **12.75** |  |
| 98 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/activities` | List logged activities | PASS (200) | **6.98** |  |
| 99 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/activities/summary` | Compute 7-day activity summary | PASS (200) | **6.86** |  |
| 100 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/focus/start` | Start Focus Timer | PASS (201) | **15.92** |  |
| 101 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/focus/87e63b20-2fe5-488f-a5f5-d808784ab651/stop` | Stop Focus Timer | PASS (200) | **15.29** |  |
| 102 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/activity/events` | List append-only ActivityEvents | PASS (200) | **7.86** |  |
| 103 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/reports/daily` | Build WORK-scoped Daily Report | PASS (200) | **10.53** |  |
| 104 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/interviews` | Start Mock Interview | PASS (201) | **21.18** |  |
| 105 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/interviews` | List Mock Interviews | PASS (200) | **9.03** |  |
| 106 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/interviews/b982214b-509e-481f-a69b-62914c9f8353/answer` | Evaluate Interview Answer | PASS (200) | **33.22** |  |
| 107 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/interviews/b982214b-509e-481f-a69b-62914c9f8353` | Fetch Interview Detail | PASS (200) | **8.8** |  |
| 108 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/learning/goals` | Create Learning Goal | PASS (201) | **18.31** |  |
| 109 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/learning/goals` | List Learning Goals | PASS (200) | **8.35** |  |
| 110 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/learning/goals/a2772ef8-217f-4782-8f3c-eb0787d45bfe/progress` | Log Learning Progress | PASS (200) | **21.56** |  |
| 111 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/documents/upload` | Upload & extract document | PASS (201) | **14.38** |  |
| 112 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/documents` | List Documents | PASS (200) | **6.54** |  |
| 113 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/documents/search` | Search Documents | PASS (200) | **6.58** |  |
| 114 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/meetings` | Summarize Meeting & Action Items | PASS (201) | **20.78** |  |
| 115 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/meetings` | List Meetings | PASS (200) | **6.88** |  |
| 116 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/meetings/b008377b-82d8-4799-8175-473c42882c40/action-items/c238ee14-113e-4568-ba99-5a01db0f993d/toggle` | Toggle Meeting Action Item | PASS (200) | **16.14** |  |
| 117 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/reminders` | Schedule Reminder (in_minutes=0 immediate due) | PASS (201) | **15.4** |  |
| 118 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/reminders` | List Reminders | PASS (200) | **20.59** |  |
| 119 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/reminders/due` | Fetch Due / Triggered Reminders | PASS (200) | **7.02** | due=1 |
| 120 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/reminders/f9780e3f-3b01-4451-a7ab-9230345e9649/complete` | Complete Reminder | PASS (200) | **14.6** |  |
| 121 | 3. Daily Activity, Productivity & MCP | API | `DELETE /api/v1/reminders/f9780e3f-3b01-4451-a7ab-9230345e9649` | Delete Reminder permanently | PASS (200) | **13.78** |  |
| 122 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/diagnostics/search` | Read-only diagnostics codebase search | PASS (200) | **9926.72** |  |
| 123 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/diagnostics/read` | Read-only diagnostics source slice | PASS (200) | **10.5** |  |
| 124 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/diagnostics/inspect` | Read-only diagnostics full issue inspection | PASS (200) | **21.59** |  |
| 125 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/insights` | Generate Proactive Insights | PASS (200) | **27.82** |  |
| 126 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/google/connect-local` | Connect Personal Gmail (Zero-Cost) | PASS (200) | **24.19** |  |
| 127 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/integrations/connections` | List connected integrations | PASS (200) | **8.69** |  |
| 128 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/google/oauth/start` | Generate Google OAuth PKCE URL | PASS (200) | **6.35** |  |
| 129 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/integrations/google/callback` | OAuth callback state validation check | PASS (400) | **3.69** |  |
| 130 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/google/sync` | Sync Google Calendar / ICS feed | PASS (200) | **7.98** |  |
| 131 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/integrations/google/gmail/digest` | Fetch Gmail Inbox Digest | PASS (200) | **7.98** |  |
| 132 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/automation/browser/status` | Detect Citro Labs ego lite browser | PASS (200) | **3.11** | exists=True |
| 133 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/automation/execute` | Queue sensitive ego lite form action | PASS (200) | **18.49** |  |
| 134 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/automation/8a7e0d57-2906-4d41-9ec2-db29d31ef7b5/confirm` | Reject queued automation safely | PASS (200) | **23.13** |  |
| 135 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/automation/logs` | List browser automation logs | PASS (200) | **11.55** |  |
| 136 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/integrations/mcp/tools` | List all 13 MCP Server tools | PASS (200) | **2.68** | count=13 |
| 137 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/mcp/call` | [MCP 1/13] task_create | PASS (200) | **17.07** |  |
| 138 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/mcp/call` | [MCP 2/13] task_update | PASS (200) | **29.76** |  |
| 139 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/mcp/call` | [MCP 3/13] task_complete | PASS (200) | **20.44** |  |
| 140 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/mcp/call` | [MCP 4/13] note_create | PASS (200) | **21.21** |  |
| 141 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/mcp/call` | [MCP 5/13] note_search | PASS (200) | **6.79** |  |
| 142 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/mcp/call` | [MCP 6/13] capture_to_inbox | PASS (200) | **37.62** |  |
| 143 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/mcp/call` | [MCP 7/13] plan_generate | PASS (200) | **25.63** |  |
| 144 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/mcp/call` | [MCP 8/13] plan_preview | PASS (200) | **8.26** |  |
| 145 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/mcp/call` | [MCP 9/13] activity_log | PASS (200) | **14.7** |  |
| 146 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/mcp/call` | [MCP 10/13] daily_report | PASS (200) | **11.26** |  |
| 147 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/mcp/call` | [MCP 11/13] calendar_availability | PASS (200) | **6.32** |  |
| 148 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/mcp/call` | [MCP 12/13] gmail_inbox_digest | PASS (200) | **6.9** |  |
| 149 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/mcp/call` | [MCP 13/13] browser_action | PASS (200) | **19.56** |  |
| 150 | 4. Career Intelligence & Mock Interview | API | `POST /api/v1/career/resumes/import-text` | Ingest resume & run diagnostic audit | PASS (201) | **38.47** | audit_ok |
| 151 | 4. Career Intelligence & Mock Interview | API | `GET /api/v1/career/resumes` | List resume versions | PASS (200) | **9.11** |  |
| 152 | 4. Career Intelligence & Mock Interview | API | `POST /api/v1/career/resumes/b5dccab8-cd7c-49fb-b79b-4a8de6427a16/analyse` | Re-analyse resume audit | PASS (200) | **23.25** |  |
| 153 | 4. Career Intelligence & Mock Interview | API | `GET /api/v1/candidates/me/profile` | Fetch CandidateProfile | PASS (200) | **7.03** |  |
| 154 | 4. Career Intelligence & Mock Interview | API | `PATCH /api/v1/candidates/me/profile` | Update CandidateProfile target roles | PASS (200) | **16.48** |  |
| 155 | 4. Career Intelligence & Mock Interview | API | `POST /api/v1/career/job-descriptions` | Ingest target Job Description | PASS (201) | **18.31** |  |
| 156 | 4. Career Intelligence & Mock Interview | API | `GET /api/v1/career/job-descriptions` | List saved JDs | PASS (200) | **8.07** |  |
| 157 | 4. Career Intelligence & Mock Interview | API | `POST /api/v1/career/matches` | Run JD match assessment matrix | PASS (201) | **22.92** |  |
| 158 | 4. Career Intelligence & Mock Interview | API | `POST /api/v1/career/resumes/b5dccab8-cd7c-49fb-b79b-4a8de6427a16/tailor` | Propose anti-fabrication tailoring diffs | PASS (200) | **22.95** |  |
| 159 | 4. Career Intelligence & Mock Interview | API | `POST /api/v1/career/changes/7ebb36bd-031f-4265-b3cd-30ff6b10de90/decide` | Approve evidence-grounded ResumeChange diff | PASS (200) | **16.42** |  |
| 160 | 4. Career Intelligence & Mock Interview | API | `GET /api/v1/career/resumes/b5dccab8-cd7c-49fb-b79b-4a8de6427a16/changes` | List ResumeChange diffs | PASS (200) | **8.07** |  |
| 161 | 4. Career Intelligence & Mock Interview | API | `GET /api/v1/career/resumes/b5dccab8-cd7c-49fb-b79b-4a8de6427a16/export-docx` | Export tailored DOCX resume | PASS (200) | **39.15** |  |
| 162 | 4. Career Intelligence & Mock Interview | API | `POST /api/v1/career/company-prep` | Generate provenance-labeled Company Prep brief | PASS (200) | **37.19** |  |
| 163 | 4. Career Intelligence & Mock Interview | API | `POST /api/v1/interviews` | Start adaptive SQL Mock Interview (strict mode) | PASS (201) | **20.09** |  |
| 164 | 4. Career Intelligence & Mock Interview | API | `POST /api/v1/interviews/d34c528b-434b-4035-af18-eb3b0b9e4a03/answer` | Evaluate SQL answer & spawn adaptive tie-breaker follow-up | PASS (200) | **33.43** | followup_ok |
| 165 | 4. Career Intelligence & Mock Interview | API | `GET /api/v1/interviews/d34c528b-434b-4035-af18-eb3b0b9e4a03/report` | Fetch 7-day Coaching & 0-5 Rubric Report | PASS (200) | **11.18** | plan_7d |
| 166 | 4. Career Intelligence & Mock Interview | API | `GET /api/v1/progress/skills` | Fetch longitudinal skill progress | PASS (200) | **9.26** |  |
| 167 | 4. Career Intelligence & Mock Interview | API | `POST /api/v1/career/resumes/upload` | Upload native PDF resume (PyMuPDF) | PASS (201) | **29.81** | pdf_high |
| 168 | 4. Career Intelligence & Mock Interview | API | `POST /api/v1/career/resumes/upload` | Upload scanned/low-text PDF & flag OCR fallback | PASS (201) | **21.54** | ocr_flagged |
| 169 | 4. Career Intelligence & Mock Interview | API | `POST /api/v1/career/resumes/upload` | Upload DOCX resume (python-docx) | PASS (201) | **30.79** | docx_ok |
| 170 | 2. Personal Memory & Knowledge | API | `POST /api/v1/privacy/delete` | Wipe User 1 data (/privacy/delete scope=all) | PASS (200) | **62.63** |  |
| 171 | 0. Core & Auth | Orchestrator Tool | `orch.create_task` | Orchestrator internal tool 'create_task' | PASS (OK) | **7.23** |  |
| 172 | 0. Core & Auth | Orchestrator Tool | `orch.list_pending_tasks` | Orchestrator internal tool 'list_pending_tasks' | PASS (OK) | **2.34** |  |
| 173 | 0. Core & Auth | Orchestrator Tool | `orch.log_activity` | Orchestrator internal tool 'log_activity' | PASS (OK) | **8.78** |  |
| 174 | 0. Core & Auth | Orchestrator Tool | `orch.save_memory` | Orchestrator internal tool 'save_memory' | PASS (OK) | **7.32** |  |
| 175 | 0. Core & Auth | Orchestrator Tool | `orch.search_memory` | Orchestrator internal tool 'search_memory' | PASS (OK) | **1.44** |  |
| 176 | 0. Core & Auth | Orchestrator Tool | `orch.create_learning_roadmap` | Orchestrator internal tool 'create_learning_roadmap' | PASS (OK) | **10.98** |  |
| 177 | 0. Core & Auth | Orchestrator Tool | `orch.create_project` | Orchestrator internal tool 'create_project' | PASS (OK) | **11.84** |  |
| 178 | 0. Core & Auth | Orchestrator Tool | `orch.list_projects` | Orchestrator internal tool 'list_projects' | PASS (OK) | **2.35** |  |
| 179 | 0. Core & Auth | Orchestrator Tool | `orch.create_reminder` | Orchestrator internal tool 'create_reminder' | PASS (OK) | **7.39** |  |
| 180 | 0. Core & Auth | Orchestrator Tool | `orch.list_reminders` | Orchestrator internal tool 'list_reminders' | PASS (OK) | **2.97** |  |
| 181 | 0. Core & Auth | Orchestrator Tool | `orch.start_mock_interview` | Orchestrator internal tool 'start_mock_interview' | PASS (OK) | **12.28** |  |
| 182 | 0. Core & Auth | Orchestrator Tool | `orch.search_documents` | Orchestrator internal tool 'search_documents' | PASS (OK) | **1.14** |  |
| 183 | 0. Core & Auth | Orchestrator Tool | `orch.get_daily_summary` | Orchestrator internal tool 'get_daily_summary' | PASS (OK) | **17.18** |  |
| 184 | 0. Core & Auth | Orchestrator Tool | `orch.browser_control` | Orchestrator internal tool 'browser_control' | PASS (OK) | **9.15** |  |
