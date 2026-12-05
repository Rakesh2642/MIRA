# MIRA — Run Commands & Operations Guide

Quick-reference guide containing every command (with comments) to install, run, test, and manage **MIRA**.

---

## 1. Initial Setup (First-Time Only)

```powershell
# 1. Navigate to project root
cd d:\InfoServices\POC\MIRA

# 2. Create your local .env file from the template (fill in GEMINI_API_KEY and LIVEKIT_* keys)
Copy-Item .env.example .env

# 3. Install Python backend dependencies into backend/.venv using uv
cd d:\InfoServices\POC\MIRA\backend
uv sync --python python

# 4. (Optional) Download Playwright's bundled Chromium binary
# Note: If this fails behind a proxy/TLS filter, MIRA automatically falls back to system Chrome or Edge.
uv run playwright install chromium

# 5. Install Next.js frontend dependencies using pnpm
cd d:\InfoServices\POC\MIRA\frontend
pnpm install
```

---

## 2. Running MIRA Locally (3 Terminals)

Run each service in its own PowerShell terminal.

### Terminal 1 — FastAPI Backend Server (Port 8000)

```powershell
# Move to the backend folder
cd d:\InfoServices\POC\MIRA\backend

# Start FastAPI with hot-reload on http://localhost:8000
# Note: In APP_ENV=development, if PostgreSQL is not running, MIRA auto-falls back to ./mira_dev.db (SQLite).
uv run uvicorn app.main:app --reload --port 8000
```

### Terminal 2 — LiveKit Voice & Vision Agent (Gemini Live)

```powershell
# Move to the backend folder
cd d:\InfoServices\POC\MIRA\backend

# Start the LiveKit multimodal worker (reads MIRA_VOICE_NAME, GEMINI_LIVE_MODEL, etc. from root .env)
# Note: Restart this worker after editing .env values.
uv run python -m voice_agent.agent dev
```

### Terminal 3 — Next.js Web Dashboard (Port 3000)

```powershell
# Move to the frontend folder
cd d:\InfoServices\POC\MIRA\frontend

# Start the Next.js development server on http://localhost:3000
pnpm dev
```

---

## 3. Useful Local URLs

- **Web Dashboard**: `http://localhost:3000`
- **FastAPI Interactive API Docs (Swagger)**: `http://localhost:8000/docs`
- **Backend Health Check**: `http://localhost:8000/api/v1/health`

---

## 4. Quick Verification & Health Probe Commands

```powershell
# Check backend health, Gemini/LiveKit config status, and active DB backend
Invoke-RestMethod -Uri http://localhost:8000/api/v1/health

# Send a test message to the MIRA central orchestrator
Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/v1/chat `
  -ContentType "application/json" `
  -Body '{"message": "Show my daily summary"}'
```

---

## 5. Testing, Linting & Build Checks

### Backend Checks

```powershell
cd d:\InfoServices\POC\MIRA\backend

# Run Ruff linter across backend app, voice agent, and tests
uv run ruff check app voice_agent tests

# Auto-fix safe Ruff lint/import issues
uv run ruff check --fix app voice_agent tests

# Run Pytest automated test suite (uses isolated test SQLite DB)
uv run pytest -v
```

### Frontend Checks

```powershell
cd d:\InfoServices\POC\MIRA\frontend

# Run TypeScript type checker without emitting files
pnpm exec tsc --noEmit

# Build production Next.js bundle
pnpm run build

# Start production Next.js server (after pnpm run build)
pnpm start
```

---

## 6. Database Migrations (Alembic — PostgreSQL / SQLite)

```powershell
cd d:\InfoServices\POC\MIRA\backend

# Generate a new Alembic migration after editing app/models/core.py
uv run alembic revision --autogenerate -m "describe_change"

# Apply all pending migrations to the configured DATABASE_URL
uv run alembic upgrade head
```

---

## 7. Docker Compose (Full Cloud-Ready Stack)

Requires Docker Desktop / Docker Engine installed on your machine.

```powershell
cd d:\InfoServices\POC\MIRA

# Build and start PostgreSQL (pgvector), FastAPI backend, LiveKit voice agent, and Next.js frontend
docker compose up --build

# Run in detached background mode
docker compose up -d --build

# Tail logs for a specific service (e.g., voice-agent or backend)
docker compose logs -f voice-agent

# Stop all containers (keeps postgres_data volume)
docker compose down
```

---

## 8. Key `.env` Settings Reference

Edit `d:\InfoServices\POC\MIRA\.env` to customize behavior without touching code (restart backend/voice worker after saving):

```env
# Model & Voice Settings
GEMINI_TEXT_MODEL=gemini-2.5-flash
GEMINI_LIVE_MODEL=gemini-3.1-flash-live-preview
MIRA_VOICE_NAME=Leda              # Female young/energetic: Leda, Laomedeia, Zephyr, Autonoe, Aoede
MIRA_VOICE_TEMPERATURE=0.7
MIRA_VOICE_VIDEO_INPUT=true       # true enables camera + screen share input to Gemini Live
MIRA_LIVEKIT_ROOM=mira-voice-room
MIRA_VOICE_GREETING=Greet the user warmly and energetically as MIRA, and ask how you can help today.
MIRA_TEXT_TEMPERATURE=0.4
```
