# MIRA — Memory Intelligence & Response Assistant

**Tagline:** *Your Memory. Your Intelligence. Your Personal Assistant.*

MIRA is a modular, AI-powered personal assistant built with FastAPI, Next.js, LiveKit Agents, Google Gemini Live, PostgreSQL + pgvector, and Mem0.

This repository implements **Phases 1–4 (All 10 PRD Modules)** aligned with [docs/PRD.md](./docs/PRD.md).

### Implemented Modules & Capabilities
1. **M01 — Voice Assistant & Natural Conversation**: LiveKit Agents + Gemini Live (`gemini-3.1-flash-live-preview`) with audio, camera/screen-share video (`video_input=True`), Wave/Aura/Grid visualizers, and central text orchestrator.
2. **M02 — Personal Memory & Knowledge Management**: Persistent memory CRUD, semantic search (Gemini embeddings + local similarity fallback), and user preferences.
3. **M03 — Daily Activity & Productivity Tracking**: Activity logging and daily/weekly category summaries.
4. **M04 — AI Mock Interview & Career Preparation**: Topic/difficulty question generation, answer evaluation, scoring, and feedback history.
5. **M05 — Learning & Skill Development**: Personalized N-day learning roadmaps and progress tracking.
6. **M06 — Project & Work Management**: Projects, milestones, and pending task tracking.
7. **M07 — Meeting & Document Intelligence**: PDF (`pymupdf`) & Word (`python-docx`) upload/summarization/search, meeting transcripts, decision & action-item extraction.
8. **M08 — Smart Automation & Browser Control**: Async Playwright browser control with mandatory confirmation gates for sensitive actions and audit logs.
9. **M09 — Personal Scheduling & Reminder Management**: APScheduler-backed one-shot and recurring reminders.
10. **M10 — AI Insights & Proactive Personal Assistant**: Weekly productivity analytics and focus recommendations.
11. **Auth & Security**: FastAPI JWT + Argon2 registration, login, and profile endpoints.

---

## Repository Structure

```text
MIRA/
├── docs/
│   └── PRD.md                      # Product Requirements Document (v2.0)
├── backend/
│   ├── app/
│   │   ├── api/v1/router.py        # FastAPI v1 routes (health, chat, voice/token, tasks, activities, modules)
│   │   ├── core/                   # Config, async SQLAlchemy database, Argon2 + JWT security
│   │   ├── models/                 # Initial SQLAlchemy ORM models (users, conversations, messages, tasks, activities, preferences)
│   │   ├── modules/                # Modular PRD packages + 10-module registry
│   │   ├── orchestrator/           # Central MIRA AI Orchestrator (Gemini function calling + local fallback)
│   │   └── main.py                 # FastAPI app entrypoint
│   ├── voice_agent/
│   │   └── agent.py                # LiveKit Agents + Google Gemini Live worker with function tools
│   ├── scripts/
│   │   └── init-pgvector.sql       # Enables pgvector extension on Postgres startup
│   ├── tests/
│   │   └── test_api.py             # Pytest suite for Phase 1 API & orchestrator
│   ├── Dockerfile
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── app/                    # Next.js App Router dashboard
│   │   ├── components/             # SidebarNav (12 PRD sections), VoicePanel (LiveKit), ChatPanel
│   │   └── lib/api.ts              # Typed backend API client
│   ├── Dockerfile
│   └── package.json
├── docker-compose.yml              # PostgreSQL (pgvector) + FastAPI + LiveKit Voice Agent + Next.js
└── .env.example                    # Environment template
```

---

## Quick Start (Local Development)

### 1. Configure Environment

```powershell
Copy-Item .env.example .env
```

Update `.env` with:
- `GEMINI_API_KEY` (from Google AI Studio)
- `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET` (from LiveKit Cloud or local LiveKit server)
- `DATABASE_URL` (defaults to PostgreSQL; for quick local runs without Postgres, set `DATABASE_URL=sqlite+aiosqlite:///./mira_dev.db`)

### 2. Run Backend (FastAPI)

```powershell
cd backend
uv sync --python python
uv run uvicorn app.main:app --reload --port 8000
```

API docs will be available at `http://localhost:8000/docs`.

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

### 5. Run with Docker Compose (Cloud-Ready Stack)

If Docker Desktop / Docker Engine is installed:

```powershell
docker compose up --build
```

Services started:
- `postgres` (`pgvector/pgvector:pg16`) on port `5432`
- `backend` (FastAPI) on port `8000`
- `voice-agent` (LiveKit Agents + Gemini Live worker)
- `frontend` (Next.js) on port `3000`

---

## Verification Commands

Backend tests:
```powershell
cd backend
uv run pytest -v
```

Frontend production build:
```powershell
cd frontend
pnpm run build
```
