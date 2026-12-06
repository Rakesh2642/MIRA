# MIRA — Memory Intelligence & Response Assistant

**Tagline:** *Your mind. Organized. Always with you.*

MIRA is a local-first, voice-driven personal AI companion built with **FastAPI**, **Next.js 15**, **LiveKit Agents**, **Google Gemini Live / Ollama**, and **PostgreSQL (`pgvector`) / SQLite**. It pairs an always-ready **"Hey MIRA"** background voice interface with a calm, liquid-glass read-only dashboard across all 10 PRD modules plus Career Intelligence and Read-Only Code Diagnostics.

---

## Core Architecture & Capabilities

### 1. Multilingual Voice, `"Hey MIRA"` Wake Word & Conversation (`M01`)
- **Hands-Free `"Hey MIRA"` Background Companion** (`frontend/src/hooks/useWakeWord.ts`): Continuous browser wake-word detection with soft audio chime, live `/api/v1/chat` tool execution, spoken Web Speech replies, and background desktop notifications.
- **LiveKit + Gemini Live Agent** (`backend/voice_agent/agent.py`): Real-time voice & video sessions (`gemini-3.1-flash-live-preview`) with Wave/Aura/Radial/Grid visualizers, configurable `MIRA_VOICE_GREETING`, and automatic per-turn mirroring across **English, Tamil, Telugu, and Hindi** (including Tanglish/Tenglish/Hinglish code-mixing) backed by `faster-whisper` ASR and ephemeral emotion-tone adaptation.

### 2. Governed Personal Memory & Research Knowledge v2.0 (`M02`)
- **Hybrid Memory & Governance** (`backend/app/modules/memory/`): Persistent memories with RRF hybrid search, explicit approval queue, temporal conflict detection/resolution, versioned corrections, episode consolidation, and routine confirmation.
- **Trust-Tiered Research Ingestion** (`backend/app/modules/research/`): Source trust classification (Tiers A–D), injection sanitization, and grounded claim citations.

### 3. Daily Activity, Scoped Planner & Free MCP Integration Hub (`M03`, `M06`)
- **Productivity & Isolation** (`backend/app/modules/productivity/`): `WORK` and `PERSONAL` scope isolation across tasks/notes, constraint-based daily block scheduling, focus timers, and scoped daily reports.
- **MCP Server & Personal Gmail / Calendar** (`backend/app/modules/mcp/`, `backend/app/modules/integrations/`): **13 built-in MCP tools** plus free local personal Gmail digest & Google Calendar / ICS sync without paid enterprise subscriptions.

### 4. Career Intelligence & Mock Interview Studio (`M04`)
- **Resume Workspace & Diagnostic Audit** (`backend/app/modules/career/`): Native PDF (`pymupdf` with low-text scanned OCR flagging) & DOCX (`python-docx`) ingestion, unsupported-skill warnings, weak-bullet checks, and an explicit non-vendor-ATS diagnostic disclaimer.
- **JD Match & Anti-Fabrication Tailoring**: Requirement-to-evidence coverage matrix (`strong` / `partial` / `missing`), human-approved `ResumeChange` diffs (never fabricating unverified skills or metrics), and tailored `.docx` export.
- **Company Prep & Adaptive Mock Interviews** (`backend/app/modules/interviews/`): Source-backed company question briefs (`reported` vs `role_inferred`), `friendly` / `realistic` / `strict` / `drill` interview modes, adaptive SQL tie-breaker follow-ups, 7-dimension `0–5` rubric grading, and 7-day targeted coaching plans.

### 5. Learning, Meetings/Docs & `ego lite` Browser Automation (`M05`, `M07`, `M08`)
- Personalized learning roadmaps, PDF/DOCX document search, meeting action-item extraction, and confirmation-gated Playwright / Citro Labs **`ego lite`** browser automation (`backend/app/modules/automation/`).

### 6. IST Clock-Time Reminders & Live Delivery (`M09`)
- **Natural Time & IST Support** (`backend/app/modules/reminders/service.py`): Configured to **`Asia/Kolkata` (IST)** by default (`MIRA_TIMEZONE`), parsing clock times (`"3:00 p.m."`, `"15:00"`), relative offsets (`"in 10 minutes"`), and recurrences.
- **10s APScheduler + Proactive Voice/UI Delivery**: Polls due reminders every 10 seconds; triggers proactive speech announcements in LiveKit Voice sessions plus frosted UI alert banners, desktop notifications, and full `complete` / `delete` cleanup.

### 7. Insights & Strictly Read-Only Codebase Self-Diagnostics (`M10`)
- **Proactive Insights** (`backend/app/modules/insights/`): Daily analytics and momentum recommendations.
- **Read-Only Code Inspection** (`backend/app/modules/diagnostics/service.py`): Exposes `search_source_code`, `read_source_file`, and `diagnose_issue` via REST (`/api/v1/diagnostics/*`), orchestrator chat, and LiveKit voice tools so MIRA can locate bugs by file and line number while strictly blocking writes, `.env`, secrets, and database files.

### 8. Midnight-Violet Liquid-Glass UI
- Simplified 6-destination navigation (`Overview`, `Voice`, `Memory`, `Timeline`, `Career`, `Settings`), frosted translucent components (`frontend/src/app/globals.css`), `MiraMascot` companion ([MiraMascot.tsx](frontend/src/components/MiraMascot.tsx)), and a calm read-only `Overview` populated live by voice commands.

---

## Repository Structure

```text
MIRA/
├── docs/
│   ├── PRD.md                              # Product Requirements Document
│   ├── CAREER_INTELLIGENCE_BLUEPRINT.md    # Career & Mock Interview architecture
│   ├── MEMORY_ARCHITECTURE_V2.md           # Governed Memory v2.0 blueprint
│   ├── MULTILINGUAL_VOICE_BLUEPRINT.md     # Multilingual Voice & emotion design
│   ├── PRODUCTIVITY_MCP_BLUEPRINT.md       # Scoped planner, Gmail & MCP hub design
│   └── LICENSES_AND_MODELS.md              # Open-source license & model catalog
├── backend/
│   ├── app/
│   │   ├── api/v1/router.py                # FastAPI v1 REST endpoints
│   │   ├── core/                           # Config (IST timezone), DB migrations, Argon2 + JWT
│   │   ├── models/                         # SQLAlchemy ORM models
│   │   ├── modules/                        # career, diagnostics, documents, emotion, insights,
│   │   │                                   # integrations, interviews, language, learning, mcp,
│   │   │                                   # memory, privacy, productivity, projects, reminders,
│   │   │                                   # research, speech, tasks, automation, activities
│   │   ├── orchestrator/                   # Central AI orchestrator + local fallback router
│   │   ├── schemas/api.py                  # Pydantic v2 request/response schemas
│   │   └── main.py                         # FastAPI entrypoint + scheduler lifespan
│   ├── voice_agent/
│   │   └── agent.py                        # LiveKit Agents + Gemini Live worker + reminder watcher
│   ├── evals/                              # Language, Memory v2, and Productivity/MCP evals
│   ├── tests/                              # Pytest API & Voice Agent integration suites
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── app/                            # Next.js App Router, globals.css & voice-first dashboard
│   │   ├── components/                     # SidebarNav, MiraMascot, VoicePanel, ChatPanel, views/
│   │   ├── hooks/useWakeWord.ts            # Continuous "Hey MIRA" wake-word & SpeechSynthesis loop
│   │   └── lib/api.ts                      # Typed backend API client
│   ├── next.config.ts
│   └── package.json
├── infra/                                  # Infrastructure & local deployment configs
├── testing/
│   ├── run_comprehensive_suite.py          # 180+ timed API, Voice, MCP & Orchestrator checks
│   ├── run_ui_e2e.py                       # Live ego lite / Playwright browser UI E2E runner
│   ├── TEST_REPORT.md                      # Latest API & tool latency report
│   └── UI_E2E_REPORT.md                    # Latest browser UI E2E report
├── docker-compose.yml                      # PostgreSQL (pgvector) + Backend + Voice Agent + Frontend
└── .env.example                            # Environment template
```

---

## Quick Start (Local Development)

### 1. Configure Environment

```powershell
Copy-Item .env.example .env
```

Key settings in `.env`:
- `MIRA_TIMEZONE=Asia/Kolkata` (default IST; supports any IANA timezone or `local`)
- `LLM_PROVIDER=auto` (uses Gemini when `GEMINI_API_KEY` is set, otherwise Ollama/local fallback)
- `GEMINI_API_KEY`, `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET` (optional for cloud voice/LLM)
- `DATABASE_URL` (PostgreSQL `pgvector` via Docker, or `sqlite+aiosqlite:///./mira_dev.db` for local dev)
- `BROWSER_ENGINE=ego_lite` (with `BROWSER_EXECUTABLE_PATH` for Citro Labs `ego lite`)

### 2. Run Backend (FastAPI)

```powershell
cd backend
uv sync --python python
uv run uvicorn app.main:app --reload --port 8000
```

Interactive API docs: `http://localhost:8000/docs`.

### 3. Run Voice Agent (LiveKit + Gemini Live)

```powershell
cd backend
uv run python -m voice_agent.agent dev
```

### 4. Run Frontend (Next.js)

```powershell
cd frontend
pnpm install
pnpm dev
```

Open `http://localhost:3000`.

### 5. Run with Docker Compose

```powershell
docker compose up --build
```

---

## Verification & Benchmarks

```powershell
# Backend lint, unit/integration tests & eval harnesses
cd backend
.venv\Scripts\ruff.exe check app voice_agent tests evals
.venv\Scripts\python.exe -m pytest -v
.venv\Scripts\python.exe -m evals.run_language_eval
.venv\Scripts\python.exe -m evals.run_memory_eval
.venv\Scripts\python.exe -m evals.run_productivity_eval

# Full timed API & tool suite + Live browser UI E2E
.venv\Scripts\python.exe ..\testing\run_comprehensive_suite.py
.venv\Scripts\python.exe ..\testing\run_ui_e2e.py

# Frontend typecheck & production build
cd ..\frontend
pnpm exec tsc --noEmit
pnpm run build
```
