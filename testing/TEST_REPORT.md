# MIRA Exhaustive End-to-End API & Tool Timing Report

- **Generated:** 2026-12-07T12:58:53.812300+00:00
- **Total Timed Checks:** 227/227 passed (0 failed)
- **Total Measured Execution Time:** 34418.35 ms
- **Scope:** All FastAPI endpoints, all 18 Voice Agent tools, all 13 MCP tools, and 14 Orchestrator internal tools (`LLM_PROVIDER=local`, isolated SQLite `testing_suite.db` cleaned on exit).

## 1. Module Timing Summary

| Module | Passed / Total | Min (ms) | Avg (ms) | p95 (ms) | Max (ms) | Total (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| 0. Core & Auth | 20/20 | 0.93 | 39.21 | 306.12 | 306.12 | 784.18 |
| 1. AI Voice & Conversation | 39/39 | 0.01 | 214.15 | 125.56 | 7625.25 | 8351.8 |
| 2. Personal Memory & Knowledge | 33/33 | 4.86 | 19.26 | 74.98 | 78.76 | 635.62 |
| 3. Daily Activity, Productivity & MCP | 115/115 | 2.01 | 211.48 | 63.89 | 7528.78 | 24319.63 |
| 4. Career Intelligence & Mock Interview | 20/20 | 5.01 | 16.36 | 40.57 | 40.57 | 327.12 |

## 2. Complete Per-API & Per-Tool Timing Breakdown

| # | Module | Type | Endpoint / Tool | Description | Status | Duration (ms) | Detail |
| :---: | :--- | :--- | :--- | :--- | :---: | :---: | :--- |
| 1 | 0. Core & Auth | API | `GET /api/v1/health` | Backend & DB health check | PASS (200) | **133.63** | db=sqlite |
| 2 | 0. Core & Auth | API | `GET /api/v1/modules` | List all 10 PRD modules | PASS (200) | **3.38** | modules=10 |
| 3 | 0. Core & Auth | API | `POST /api/v1/auth/register` | Register primary user (Argon2 + JWT) | PASS (201) | **306.12** |  |
| 4 | 0. Core & Auth | API | `POST /api/v1/auth/register` | Register secondary isolation user | PASS (201) | **91.4** |  |
| 5 | 0. Core & Auth | API | `POST /api/v1/auth/login` | Login with email & Argon2 password | PASS (200) | **87.94** |  |
| 6 | 0. Core & Auth | API | `GET /api/v1/auth/me` | Inspect authenticated profile (/auth/me) | PASS (200) | **5.38** | suite.primary@mira.ai |
| 7 | 1. AI Voice & Conversation | API | `GET /api/v1/voice/health` | Voice pipeline health (ASR, TTS, LiveKit, Ollama, privacy) | PASS (200) | **125.56** | whisper=faster-whisper:base |
| 8 | 1. AI Voice & Conversation | API | `POST /api/v1/voice/token` | Request LiveKit JWT token | PASS (200) | **3.2** |  |
| 9 | 1. AI Voice & Conversation | API | `POST /api/v1/voice/session` | Initialize multilingual voice session | PASS (200) | **41.66** | persona=Leda |
| 10 | 1. AI Voice & Conversation | API | `POST /api/v1/voice/transcribe` | Ephemeral ASR endpoint validation check | PASS (400) | **5.99** | rejected empty audio cleanly |
| 11 | 1. AI Voice & Conversation | API | `GET /api/v1/preferences/voice` | Read voice & language preference | PASS (200) | **5.8** |  |
| 12 | 1. AI Voice & Conversation | API | `PATCH /api/v1/preferences/voice` | Update register=everyday & speed=1.05 | PASS (200) | **14.54** |  |
| 13 | 1. AI Voice & Conversation | API | `POST /api/v1/chat` | Chat turn: Tamil + English code-mix + urgent tone hint | PASS (200) | **74.89** | ta->ta |
| 14 | 1. AI Voice & Conversation | API | `POST /api/v1/chat` | Chat turn: Mid-session auto switch to Telugu | PASS (200) | **61.76** | te->te |
| 15 | 1. AI Voice & Conversation | API | `POST /api/v1/chat` | Chat turn: Romanized Tamil auto-detection | PASS (200) | **54.53** | roman->ta |
| 16 | 1. AI Voice & Conversation | API | `POST /api/v1/chat` | Chat turn: Manual persistent lock ('talk in Telugu') | PASS (200) | **75.61** | locked=te |
| 17 | 1. AI Voice & Conversation | API | `POST /api/v1/chat` | Chat turn: Manual restore Auto ('switch to auto') | PASS (200) | **64.37** |  |
| 18 | 1. AI Voice & Conversation | API | `POST /api/v1/chat` | Chat turn: One-turn Hindi override | PASS (200) | **53.4** | en->hi |
| 19 | 1. AI Voice & Conversation | API | `GET /api/v1/conversations` | List user conversations | PASS (200) | **6.96** |  |
| 20 | 1. AI Voice & Conversation | API | `GET /api/v1/conversations/a7572378-7ca4-4b74-b2e3-61e19f397c55/messages` | Fetch flat messages for conversation | PASS (200) | **7.89** |  |
| 21 | 1. AI Voice & Conversation | API | `GET /api/v1/conversations/a7572378-7ca4-4b74-b2e3-61e19f397c55` | Fetch Conversation detail + Turn & InferenceTrace latencies | PASS (200) | **10.86** | turns=12, traces=18 |
| 22 | 1. AI Voice & Conversation | API | `GET /api/v1/privacy/consent` | List user consent records | PASS (200) | **16.62** |  |
| 23 | 1. AI Voice & Conversation | API | `PUT /api/v1/privacy/consent` | Disable emotion_adaptation consent | PASS (200) | **23.95** |  |
| 24 | 1. AI Voice & Conversation | API | `POST /api/v1/chat` | Verify neutral tone fallback after emotion opt-out | PASS (200) | **53.2** | tone=neutral |
| 25 | 1. AI Voice & Conversation | Voice Tool | `voice.create_task` | Voice create_task tool | PASS (OK) | **1.45** |  |
| 26 | 1. AI Voice & Conversation | Voice Tool | `voice.list_pending_tasks` | Voice list_pending_tasks tool | PASS (OK) | **1.22** |  |
| 27 | 1. AI Voice & Conversation | Voice Tool | `voice.complete_task` | Voice complete_task tool | PASS (OK) | **3.42** |  |
| 28 | 1. AI Voice & Conversation | Voice Tool | `voice.log_activity` | Voice log_activity tool | PASS (OK) | **1.45** |  |
| 29 | 1. AI Voice & Conversation | Voice Tool | `voice.save_memory` | Voice save_memory tool | PASS (OK) | **1.27** |  |
| 30 | 1. AI Voice & Conversation | Voice Tool | `voice.search_memory` | Voice search_memory tool | PASS (OK) | **1.33** |  |
| 31 | 1. AI Voice & Conversation | Voice Tool | `voice.search_web` | Voice search_web tool | PASS (OK) | **0.01** |  |
| 32 | 1. AI Voice & Conversation | Voice Tool | `voice.browser_control` | Voice browser_control tool (ego lite) | PASS (OK) | **1.08** |  |
| 33 | 1. AI Voice & Conversation | Voice Tool | `voice.get_daily_summary` | Voice get_daily_summary tool | PASS (OK) | **1.02** |  |
| 34 | 1. AI Voice & Conversation | Voice Tool | `voice.create_learning_roadmap` | Voice create_learning_roadmap tool | PASS (OK) | **1.1** |  |
| 35 | 1. AI Voice & Conversation | Voice Tool | `voice.create_project` | Voice create_project tool | PASS (OK) | **1.03** |  |
| 36 | 1. AI Voice & Conversation | Voice Tool | `voice.list_projects` | Voice list_projects tool | PASS (OK) | **1.45** |  |
| 37 | 1. AI Voice & Conversation | Voice Tool | `voice.create_reminder` | Voice create_reminder tool (3:00 p.m. clock time) | PASS (OK) | **1.74** |  |
| 38 | 1. AI Voice & Conversation | Voice Tool | `voice.list_reminders` | Voice list_reminders tool | PASS (OK) | **1.53** |  |
| 39 | 1. AI Voice & Conversation | Voice Tool | `voice.delete_reminder` | Voice delete_reminder tool | PASS (OK) | **1.19** |  |
| 40 | 1. AI Voice & Conversation | Voice Tool | `voice.search_codebase` | Voice read-only search_codebase tool | PASS (OK) | **7625.25** |  |
| 41 | 1. AI Voice & Conversation | Voice Tool | `voice.read_code_file` | Voice read-only read_code_file tool | PASS (OK) | **1.35** |  |
| 42 | 1. AI Voice & Conversation | Voice Tool | `voice.start_mock_interview` | Voice start_mock_interview tool | PASS (OK) | **1.44** |  |
| 43 | 1. AI Voice & Conversation | Voice Tool | `voice.search_documents` | Voice search_documents tool | PASS (OK) | **1.4** |  |
| 44 | 1. AI Voice & Conversation | Voice Tool | `voice.set_language_mode` | Voice set_language_mode tool | PASS (OK) | **1.27** |  |
| 45 | 1. AI Voice & Conversation | Voice Tool | `voice.analyze_tone_cue` | Voice analyze_tone_cue tool | PASS (OK) | **0.01** |  |
| 46 | 2. Personal Memory & Knowledge | API | `POST /api/v1/memories` | Create active memory record | PASS (201) | **16.44** |  |
| 47 | 2. Personal Memory & Knowledge | API | `PATCH /api/v1/memories/1f5e08e4-c347-41c0-b405-2ca25c0e3873` | Patch memory content | PASS (200) | **16.95** |  |
| 48 | 2. Personal Memory & Knowledge | API | `DELETE /api/v1/memories/1f5e08e4-c347-41c0-b405-2ca25c0e3873` | Delete memory record | PASS (200) | **12.43** |  |
| 49 | 2. Personal Memory & Knowledge | API | `POST /api/v1/memory` | Create memory via Blueprint alias (/memory) | PASS (201) | **13.29** |  |
| 50 | 2. Personal Memory & Knowledge | API | `GET /api/v1/memory` | List memories via /memory alias | PASS (200) | **6.12** |  |
| 51 | 2. Personal Memory & Knowledge | API | `DELETE /api/v1/memory/66116a0c-f4f1-497a-970f-8b557827598d` | Delete memory via /memory alias | PASS (200) | **12.97** |  |
| 52 | 2. Personal Memory & Knowledge | API | `PUT /api/v1/preferences` | Upsert KV preference | PASS (200) | **17.34** |  |
| 53 | 2. Personal Memory & Knowledge | API | `GET /api/v1/preferences` | List KV preferences | PASS (200) | **5.48** |  |
| 54 | 2. Personal Memory & Knowledge | API | `POST /api/v1/chat` | Sensitivity gate: hold secret as candidate | PASS (200) | **74.98** |  |
| 55 | 2. Personal Memory & Knowledge | API | `GET /api/v1/memories` | List candidate memories | PASS (200) | **5.6** | held=1 |
| 56 | 2. Personal Memory & Knowledge | API | `POST /api/v1/memories/afebdcee-a00b-47a8-ad4b-d7560734f8e1/approve` | Approve candidate -> active | PASS (200) | **17.47** |  |
| 57 | 2. Personal Memory & Knowledge | API | `POST /api/v1/memories/afebdcee-a00b-47a8-ad4b-d7560734f8e1/archive` | Archive memory -> archived | PASS (200) | **15.46** |  |
| 58 | 2. Personal Memory & Knowledge | API | `POST /api/v1/chat` | Auto-admit PostgreSQL stack fact | PASS (200) | **59.82** |  |
| 59 | 2. Personal Memory & Knowledge | API | `POST /api/v1/chat` | Trigger conflict (Actually I switched to SQLite) | PASS (200) | **78.76** |  |
| 60 | 2. Personal Memory & Knowledge | API | `GET /api/v1/memories/conflicts/open` | List open memory conflicts | PASS (200) | **12.94** |  |
| 61 | 2. Personal Memory & Knowledge | API | `POST /api/v1/memories/conflicts/3a53a109-210d-496c-9499-1dad1961c9db/resolve` | Resolve conflict (resolved_use_new) | PASS (200) | **20.88** |  |
| 62 | 2. Personal Memory & Knowledge | API | `POST /api/v1/memories/a7065979-8d13-4c46-b04f-4a21f8553b92/corrections` | Submit versioned correction | PASS (200) | **20.7** |  |
| 63 | 2. Personal Memory & Knowledge | API | `GET /api/v1/memories/a7065979-8d13-4c46-b04f-4a21f8553b92` | Read memory detail & version history (User 1) | PASS (200) | **7.15** |  |
| 64 | 2. Personal Memory & Knowledge | API | `GET /api/v1/memories/a7065979-8d13-4c46-b04f-4a21f8553b92` | Cross-user isolation check (User 2 -> 404) | PASS (404) | **4.86** |  |
| 65 | 2. Personal Memory & Knowledge | API | `GET /api/v1/memories/search` | Hybrid Lexical + RRF Memory Search | PASS (200) | **5.65** |  |
| 66 | 2. Personal Memory & Knowledge | API | `POST /api/v1/conversations` | Create explicit conversation | PASS (201) | **11.88** |  |
| 67 | 2. Personal Memory & Knowledge | API | `POST /api/v1/conversations/c310ae3e-af2e-4796-8270-cc33ad454b7a/messages` | Capture message + Outbox event | PASS (201) | **23.67** |  |
| 68 | 2. Personal Memory & Knowledge | API | `GET /api/v1/conversations/a7572378-7ca4-4b74-b2e3-61e19f397c55/context` | Inspect WorkingContext projection | PASS (200) | **6.06** |  |
| 69 | 2. Personal Memory & Knowledge | API | `GET /api/v1/episodes` | List episodic memories | PASS (200) | **7.75** |  |
| 70 | 2. Personal Memory & Knowledge | API | `GET /api/v1/routines` | List detected routine candidates | PASS (200) | **6.58** |  |
| 71 | 2. Personal Memory & Knowledge | API | `POST /api/v1/routines/nonexistent/confirm` | Routine confirm validation (404 guard) | PASS (404) | **7.26** |  |
| 72 | 2. Personal Memory & Knowledge | API | `POST /api/v1/consolidation/run` | Consolidate episodes into summary | PASS (200) | **6.24** |  |
| 73 | 2. Personal Memory & Knowledge | API | `POST /api/v1/research/jobs` | Ingest Research (Trust Tier A verification) | PASS (201) | **27.98** |  |
| 74 | 2. Personal Memory & Knowledge | API | `GET /api/v1/research/jobs` | List research jobs | PASS (200) | **6.38** |  |
| 75 | 2. Personal Memory & Knowledge | API | `GET /api/v1/research/jobs/a412ed7f-ff4d-416a-b713-e172b260c5c2` | Inspect research job claims & sources | PASS (200) | **12.08** |  |
| 76 | 2. Personal Memory & Knowledge | API | `POST /api/v1/privacy/export` | Privacy JSON Export (/privacy/export) | PASS (200) | **16.75** |  |
| 77 | 2. Personal Memory & Knowledge | API | `POST /api/v1/export` | Appendix A Export (/export) | PASS (200) | **12.73** |  |
| 78 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/projects` | Create Project | PASS (201) | **18.96** |  |
| 79 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/projects` | List Projects | PASS (200) | **6.4** |  |
| 80 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/projects/b4714c60-7e1c-49c5-91c9-f7ce996590cb/milestones` | Add Project Milestone | PASS (201) | **17.16** |  |
| 81 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/projects/b4714c60-7e1c-49c5-91c9-f7ce996590cb/milestones/5b3c92bb-15dd-4fdf-b7ec-6e8b121e4d0e/toggle` | Toggle Project Milestone | PASS (200) | **36.86** |  |
| 82 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/captures` | Multi-item Capture (WORK+PERSONAL+UNCLASSIFIED) | PASS (201) | **86.92** |  |
| 83 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/tasks` | Create task directly | PASS (201) | **12.05** |  |
| 84 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/tasks` | List WORK tasks | PASS (200) | **9.67** |  |
| 85 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/tasks/5521561c-ecc8-4946-ae9b-d0b21cfca740/scope` | Change task scope -> PERSONAL | PASS (200) | **18.5** |  |
| 86 | 3. Daily Activity, Productivity & MCP | API | `PATCH /api/v1/tasks/5521561c-ecc8-4946-ae9b-d0b21cfca740` | Transition task status -> in_progress | PASS (200) | **15.21** |  |
| 87 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/tasks/57c7348e-e203-4d11-8bfd-935fd3330146/complete` | Complete task directly | PASS (200) | **17.49** |  |
| 88 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/projects/b4714c60-7e1c-49c5-91c9-f7ce996590cb/state` | Compute Project State projection | PASS (200) | **13.96** |  |
| 89 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/projects/team` | List Delivery Team Skills & Capacity | PASS (200) | **19.3** |  |
| 90 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/projects/b4714c60-7e1c-49c5-91c9-f7ce996590cb/tasks/57c7348e-e203-4d11-8bfd-935fd3330146/recommend-assignee` | AI Recommend Task Assignee & Reviewer | PASS (200) | **21.65** |  |
| 91 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/projects/recommendations/753ee420-c47a-44fa-9c42-1f1e72d0ac12/decide` | Human Approve Task Assignment | PASS (200) | **23.36** |  |
| 92 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/projects/b4714c60-7e1c-49c5-91c9-f7ce996590cb/github/events` | Ingest GitHub PR Merge Event | PASS (200) | **20.69** |  |
| 93 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/projects/b4714c60-7e1c-49c5-91c9-f7ce996590cb/intelligence` | Compute Live Delivery Intelligence & Metrics | PASS (200) | **11.95** |  |
| 94 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/projects/b4714c60-7e1c-49c5-91c9-f7ce996590cb/status-update` | Generate Executive Audience Status Update | PASS (200) | **17.36** |  |
| 95 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/projects/b4714c60-7e1c-49c5-91c9-f7ce996590cb/docs/generate` | Generate Repo-Cited Technical Documentation | PASS (200) | **7528.78** |  |
| 96 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/projects/b4714c60-7e1c-49c5-91c9-f7ce996590cb/code-assist` | Run Repo-Contextual Code Assist (Debug) | PASS (200) | **7377.66** |  |
| 97 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/projects/b4714c60-7e1c-49c5-91c9-f7ce996590cb/ask` | Ask AI Delivery Copilot Q&A | PASS (200) | **12.76** |  |
| 98 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/projects/b4714c60-7e1c-49c5-91c9-f7ce996590cb/audit` | Fetch Delivery Copilot Audit Trail | PASS (200) | **7.48** |  |
| 99 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/notes` | Create PERSONAL note | PASS (201) | **17.43** |  |
| 100 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/notes` | Query scoped WORK notes | PASS (200) | **7.82** |  |
| 101 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/notes/23bca762-5a79-44b5-8e94-0439b88aa4ab/to-tasks` | Convert PERSONAL note -> Tasks | PASS (200) | **23.13** |  |
| 102 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/plans/generate` | Generate constraint-based Daily Plan | PASS (200) | **30.53** |  |
| 103 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/plans/today` | Fetch today's schedule | PASS (200) | **8.62** |  |
| 104 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/plans/blocks/4fe17d78-2bba-4517-8246-8f3b1a780f43/lock` | Lock schedule block | PASS (200) | **18.45** |  |
| 105 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/plans/c4fc65ea-0393-43fb-a2f8-26cfc0c8fd5d/accept` | Accept daily schedule | PASS (200) | **17.39** |  |
| 106 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/plans/missed` | Detect missed/unconfirmed plan blocks | PASS (200) | **6.83** |  |
| 107 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/activities` | Log activity record | PASS (201) | **13.83** |  |
| 108 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/activities` | List logged activities | PASS (200) | **5.7** |  |
| 109 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/activities/summary` | Compute 7-day activity summary | PASS (200) | **8.73** |  |
| 110 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/focus/start` | Start Focus Timer | PASS (201) | **17.05** |  |
| 111 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/focus/64c5635d-93ba-4384-bc68-d91bedb393c1/stop` | Stop Focus Timer | PASS (200) | **15.99** |  |
| 112 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/activity/events` | List append-only ActivityEvents | PASS (200) | **7.19** |  |
| 113 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/reports/daily` | Build WORK-scoped Daily Report | PASS (200) | **11.18** |  |
| 114 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/interviews` | Start Mock Interview | PASS (201) | **19.8** |  |
| 115 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/interviews` | List Mock Interviews | PASS (200) | **10.78** |  |
| 116 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/interviews/3f4ce673-f20b-4f9c-bd1f-7f45f6635516/answer` | Evaluate Interview Answer | PASS (200) | **35.98** |  |
| 117 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/interviews/3f4ce673-f20b-4f9c-bd1f-7f45f6635516` | Fetch Interview Detail | PASS (200) | **10.0** |  |
| 118 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/learning/profile` | Get Learner Profile | PASS (200) | **26.97** |  |
| 119 | 3. Daily Activity, Productivity & MCP | API | `PUT /api/v1/learning/profile` | Update Learner Profile stack | PASS (200) | **16.6** |  |
| 120 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/learning/goals` | Create Learning Goal & Roadmap | PASS (201) | **63.89** |  |
| 121 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/learning/goals` | List Learning Goals | PASS (200) | **10.29** |  |
| 122 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/learning/goals/6cdea269-66db-4c92-a93f-57723584fea3/approve` | Approve Learning Roadmap | PASS (200) | **21.66** |  |
| 123 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/learning/goals/6cdea269-66db-4c92-a93f-57723584fea3/explain` | Explain Concept in User Work Context | PASS (200) | **13.69** |  |
| 124 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/learning/goals/6cdea269-66db-4c92-a93f-57723584fea3/lab` | Generate Guided Hands-On Lab | PASS (200) | **13.53** |  |
| 125 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/learning/goals/6cdea269-66db-4c92-a93f-57723584fea3/checkpoint` | Save Learning Checkpoint to Memory | PASS (200) | **54.87** |  |
| 126 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/learning/goals/6cdea269-66db-4c92-a93f-57723584fea3/progress` | Log Learning Progress | PASS (200) | **35.8** |  |
| 127 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/learning/companion` | Get Calendar-Aware Learning Companion Brief | PASS (200) | **16.88** |  |
| 128 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/documents/upload` | Upload & extract document | PASS (201) | **14.9** |  |
| 129 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/documents` | List Documents | PASS (200) | **4.98** |  |
| 130 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/documents/search` | Search Documents | PASS (200) | **5.44** |  |
| 131 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/meetings` | Summarize Meeting & Action Items | PASS (201) | **18.17** |  |
| 132 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/meetings` | List Meetings | PASS (200) | **6.42** |  |
| 133 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/meetings/9b709d38-9fa7-4e1e-aac9-088e5fc4a325/action-items/7b0a41bc-175e-4bb9-a038-47b9303dcf06/toggle` | Toggle Meeting Action Item | PASS (200) | **174.92** |  |
| 134 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/reminders` | Schedule Reminder (in_minutes=0 immediate due) | PASS (201) | **13.19** |  |
| 135 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/reminders` | List Reminders | PASS (200) | **26.06** |  |
| 136 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/reminders/due` | Fetch Due / Triggered Reminders | PASS (200) | **6.98** | due=1 |
| 137 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/reminders/84278e21-6af8-498d-a1ec-b7be459a438a/snooze` | Snooze Reminder (+15m) | PASS (200) | **19.05** |  |
| 138 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/reminders/84278e21-6af8-498d-a1ec-b7be459a438a/complete` | Complete Reminder | PASS (200) | **15.71** |  |
| 139 | 3. Daily Activity, Productivity & MCP | API | `DELETE /api/v1/reminders/84278e21-6af8-498d-a1ec-b7be459a438a` | Delete Reminder permanently | PASS (200) | **17.02** |  |
| 140 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/assistant/interpret` | Interpret NL Recurring Schedule (RFC 5545) | PASS (200) | **20.02** |  |
| 141 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/calendar/availability` | Check Conflict-Free Availability Slots | PASS (200) | **11.08** |  |
| 142 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/followups` | Create Business-Day Follow-Up Rule | PASS (201) | **22.41** |  |
| 143 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/followups/88882948-e5fa-4037-830c-39b58c8884a0/evaluate` | Evaluate Follow-up & Generate Draft | PASS (200) | **15.44** |  |
| 144 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/scheduling/approvals` | List Pending Scheduling Approvals | PASS (200) | **8.23** |  |
| 145 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/scheduling/metrics` | Fetch Scheduling Delivery Ledger & Metrics | PASS (200) | **11.92** |  |
| 146 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/diagnostics/search` | Read-only diagnostics codebase search | PASS (200) | **7302.23** |  |
| 147 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/diagnostics/read` | Read-only diagnostics source slice | PASS (200) | **7.08** |  |
| 148 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/diagnostics/inspect` | Read-only diagnostics full issue inspection | PASS (200) | **30.65** |  |
| 149 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/insights` | Generate Proactive Insights | PASS (200) | **46.02** |  |
| 150 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/work-activities` | Capture Manual/Voice Work Activity with Blocker Detection | PASS (201) | **37.68** |  |
| 151 | 3. Daily Activity, Productivity & MCP | API | `PATCH /api/v1/work-activities/26518403-c55f-4db9-825a-601ee1e41d8e` | Confirm Captured Work Activity | PASS (200) | **22.89** |  |
| 152 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/blockers` | List Extracted Blockers | PASS (200) | **10.03** |  |
| 153 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/insights/ranked` | Compute Weighted Ranked Proactive Insights | PASS (200) | **28.14** |  |
| 154 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/insights/d666099b-8741-49e5-a8c6-091156cc316c/feedback` | Accept Ranked Insight | PASS (200) | **16.57** |  |
| 155 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/claims` | Draft Grounded Achievement Claim | PASS (201) | **16.79** |  |
| 156 | 3. Daily Activity, Productivity & MCP | API | `PATCH /api/v1/claims/c4eaa2e4-a8e6-4585-83f3-0af371e4e098` | Confirm Grounded Claim | PASS (200) | **17.28** |  |
| 157 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/reports/weekly/generate` | Generate Evidence-Backed Weekly Report | PASS (201) | **24.24** |  |
| 158 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/reports/bfa9983f-5cdf-4da8-aac9-876e5d795993/confirm` | Confirm Weekly Report Version | PASS (200) | **21.53** |  |
| 159 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/reports/bfa9983f-5cdf-4da8-aac9-876e5d795993/export-docx` | Export Weekly Report DOCX | PASS (200) | **32.77** |  |
| 160 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/google/connect-local` | Connect Personal Gmail (Zero-Cost) | PASS (200) | **17.83** |  |
| 161 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/integrations/connections` | List connected integrations | PASS (200) | **5.45** |  |
| 162 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/google/oauth/start` | Generate Google OAuth PKCE URL | PASS (200) | **3.64** |  |
| 163 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/integrations/google/callback` | OAuth callback state validation check | PASS (400) | **2.43** |  |
| 164 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/google/sync` | Sync Google Calendar / ICS feed | PASS (200) | **5.88** |  |
| 165 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/integrations/google/gmail/digest` | Fetch Gmail Inbox Digest | PASS (200) | **5.35** |  |
| 166 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/automation/browser/status` | Detect Citro Labs ego lite browser | PASS (200) | **2.01** | exists=True |
| 167 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/automation/execute` | Queue sensitive ego lite form action | PASS (200) | **17.03** |  |
| 168 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/automation/d6cabdda-a6ee-4a3a-8764-caef2e660234/confirm` | Reject queued automation safely | PASS (200) | **14.61** |  |
| 169 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/automation/logs` | List browser automation logs | PASS (200) | **5.46** |  |
| 170 | 3. Daily Activity, Productivity & MCP | API | `PUT /api/v1/automation/permissions/domains` | Grant allowed HTTPS domain permission | PASS (200) | **18.81** |  |
| 171 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/automation/permissions/domains` | List domain permissions | PASS (200) | **5.17** |  |
| 172 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/automation/tasks` | Create Supervised Browser Task | PASS (201) | **14.17** |  |
| 173 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/automation/tasks/5e18e103-36aa-4160-954d-ef8c7480eea9/plan` | Generate & Policy-Check Typed Plan | PASS (200) | **26.66** |  |
| 174 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/automation/tasks/5e18e103-36aa-4160-954d-ef8c7480eea9/runs` | Run Supervised Workflow to Approval Gate | PASS (200) | **47.53** |  |
| 175 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/automation/approvals/2d2a3110-9781-485d-8f57-00d247803d96/decision` | Approve Exact Fingerprint Payload | PASS (200) | **27.99** |  |
| 176 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/automation/runs/f9ec94fd-6acf-48ea-b454-30aa5cb8cc28/artifacts` | Fetch Redacted Automation Artifacts | PASS (200) | **9.0** |  |
| 177 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/automation/templates` | List Automation Workflow Templates | PASS (200) | **23.94** |  |
| 178 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/automation/audit` | List Supervised Automation Audit Trail | PASS (200) | **6.45** |  |
| 179 | 3. Daily Activity, Productivity & MCP | API | `GET /api/v1/integrations/mcp/tools` | List all 13 MCP Server tools | PASS (200) | **2.34** | count=13 |
| 180 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/mcp/call` | [MCP 1/13] task_create | PASS (200) | **13.7** |  |
| 181 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/mcp/call` | [MCP 2/13] task_update | PASS (200) | **24.87** |  |
| 182 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/mcp/call` | [MCP 3/13] task_complete | PASS (200) | **13.92** |  |
| 183 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/mcp/call` | [MCP 4/13] note_create | PASS (200) | **13.23** |  |
| 184 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/mcp/call` | [MCP 5/13] note_search | PASS (200) | **7.06** |  |
| 185 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/mcp/call` | [MCP 6/13] capture_to_inbox | PASS (200) | **32.24** |  |
| 186 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/mcp/call` | [MCP 7/13] plan_generate | PASS (200) | **21.5** |  |
| 187 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/mcp/call` | [MCP 8/13] plan_preview | PASS (200) | **5.66** |  |
| 188 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/mcp/call` | [MCP 9/13] activity_log | PASS (200) | **14.02** |  |
| 189 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/mcp/call` | [MCP 10/13] daily_report | PASS (200) | **11.45** |  |
| 190 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/mcp/call` | [MCP 11/13] calendar_availability | PASS (200) | **4.27** |  |
| 191 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/mcp/call` | [MCP 12/13] gmail_inbox_digest | PASS (200) | **4.13** |  |
| 192 | 3. Daily Activity, Productivity & MCP | API | `POST /api/v1/integrations/mcp/call` | [MCP 13/13] browser_action | PASS (200) | **11.21** |  |
| 193 | 4. Career Intelligence & Mock Interview | API | `POST /api/v1/career/resumes/import-text` | Ingest resume & run diagnostic audit | PASS (201) | **27.52** | audit_ok |
| 194 | 4. Career Intelligence & Mock Interview | API | `GET /api/v1/career/resumes` | List resume versions | PASS (200) | **5.14** |  |
| 195 | 4. Career Intelligence & Mock Interview | API | `POST /api/v1/career/resumes/ae9157ac-6de9-4def-8690-08349902eb03/analyse` | Re-analyse resume audit | PASS (200) | **14.4** |  |
| 196 | 4. Career Intelligence & Mock Interview | API | `GET /api/v1/candidates/me/profile` | Fetch CandidateProfile | PASS (200) | **5.01** |  |
| 197 | 4. Career Intelligence & Mock Interview | API | `PATCH /api/v1/candidates/me/profile` | Update CandidateProfile target roles | PASS (200) | **12.59** |  |
| 198 | 4. Career Intelligence & Mock Interview | API | `POST /api/v1/career/job-descriptions` | Ingest target Job Description | PASS (201) | **14.21** |  |
| 199 | 4. Career Intelligence & Mock Interview | API | `GET /api/v1/career/job-descriptions` | List saved JDs | PASS (200) | **5.54** |  |
| 200 | 4. Career Intelligence & Mock Interview | API | `POST /api/v1/career/matches` | Run JD match assessment matrix | PASS (201) | **16.75** |  |
| 201 | 4. Career Intelligence & Mock Interview | API | `POST /api/v1/career/resumes/ae9157ac-6de9-4def-8690-08349902eb03/tailor` | Propose anti-fabrication tailoring diffs | PASS (200) | **19.3** |  |
| 202 | 4. Career Intelligence & Mock Interview | API | `POST /api/v1/career/changes/1bf843ce-6d72-40ca-a3b8-92b8d2de183b/decide` | Approve evidence-grounded ResumeChange diff | PASS (200) | **15.02** |  |
| 203 | 4. Career Intelligence & Mock Interview | API | `GET /api/v1/career/resumes/ae9157ac-6de9-4def-8690-08349902eb03/changes` | List ResumeChange diffs | PASS (200) | **6.59** |  |
| 204 | 4. Career Intelligence & Mock Interview | API | `GET /api/v1/career/resumes/ae9157ac-6de9-4def-8690-08349902eb03/export-docx` | Export tailored DOCX resume | PASS (200) | **26.05** |  |
| 205 | 4. Career Intelligence & Mock Interview | API | `POST /api/v1/career/company-prep` | Generate provenance-labeled Company Prep brief | PASS (200) | **24.82** |  |
| 206 | 4. Career Intelligence & Mock Interview | API | `POST /api/v1/interviews` | Start adaptive SQL Mock Interview (strict mode) | PASS (201) | **16.16** |  |
| 207 | 4. Career Intelligence & Mock Interview | API | `POST /api/v1/interviews/c2113208-c113-4aed-adee-8089b1b27052/answer` | Evaluate SQL answer & spawn adaptive tie-breaker follow-up | PASS (200) | **40.57** | followup_ok |
| 208 | 4. Career Intelligence & Mock Interview | API | `GET /api/v1/interviews/c2113208-c113-4aed-adee-8089b1b27052/report` | Fetch 7-day Coaching & 0-5 Rubric Report | PASS (200) | **7.89** | plan_7d |
| 209 | 4. Career Intelligence & Mock Interview | API | `GET /api/v1/progress/skills` | Fetch longitudinal skill progress | PASS (200) | **7.18** |  |
| 210 | 4. Career Intelligence & Mock Interview | API | `POST /api/v1/career/resumes/upload` | Upload native PDF resume (PyMuPDF) | PASS (201) | **18.75** | pdf_high |
| 211 | 4. Career Intelligence & Mock Interview | API | `POST /api/v1/career/resumes/upload` | Upload scanned/low-text PDF & flag OCR fallback | PASS (201) | **18.25** | ocr_flagged |
| 212 | 4. Career Intelligence & Mock Interview | API | `POST /api/v1/career/resumes/upload` | Upload DOCX resume (python-docx) | PASS (201) | **25.38** | docx_ok |
| 213 | 2. Personal Memory & Knowledge | API | `POST /api/v1/privacy/delete` | Wipe User 1 data (/privacy/delete scope=all) | PASS (200) | **64.97** |  |
| 214 | 0. Core & Auth | Orchestrator Tool | `orch.create_task` | Orchestrator internal tool 'create_task' | PASS (OK) | **8.63** |  |
| 215 | 0. Core & Auth | Orchestrator Tool | `orch.list_pending_tasks` | Orchestrator internal tool 'list_pending_tasks' | PASS (OK) | **2.33** |  |
| 216 | 0. Core & Auth | Orchestrator Tool | `orch.log_activity` | Orchestrator internal tool 'log_activity' | PASS (OK) | **8.0** |  |
| 217 | 0. Core & Auth | Orchestrator Tool | `orch.save_memory` | Orchestrator internal tool 'save_memory' | PASS (OK) | **9.38** |  |
| 218 | 0. Core & Auth | Orchestrator Tool | `orch.search_memory` | Orchestrator internal tool 'search_memory' | PASS (OK) | **1.74** |  |
| 219 | 0. Core & Auth | Orchestrator Tool | `orch.create_learning_roadmap` | Orchestrator internal tool 'create_learning_roadmap' | PASS (OK) | **61.31** |  |
| 220 | 0. Core & Auth | Orchestrator Tool | `orch.create_project` | Orchestrator internal tool 'create_project' | PASS (OK) | **11.16** |  |
| 221 | 0. Core & Auth | Orchestrator Tool | `orch.list_projects` | Orchestrator internal tool 'list_projects' | PASS (OK) | **2.13** |  |
| 222 | 0. Core & Auth | Orchestrator Tool | `orch.create_reminder` | Orchestrator internal tool 'create_reminder' | PASS (OK) | **10.36** |  |
| 223 | 0. Core & Auth | Orchestrator Tool | `orch.list_reminders` | Orchestrator internal tool 'list_reminders' | PASS (OK) | **3.22** |  |
| 224 | 0. Core & Auth | Orchestrator Tool | `orch.start_mock_interview` | Orchestrator internal tool 'start_mock_interview' | PASS (OK) | **13.89** |  |
| 225 | 0. Core & Auth | Orchestrator Tool | `orch.search_documents` | Orchestrator internal tool 'search_documents' | PASS (OK) | **0.93** |  |
| 226 | 0. Core & Auth | Orchestrator Tool | `orch.get_daily_summary` | Orchestrator internal tool 'get_daily_summary' | PASS (OK) | **16.25** |  |
| 227 | 0. Core & Auth | Orchestrator Tool | `orch.browser_control` | Orchestrator internal tool 'browser_control' | PASS (OK) | **7.0** |  |
