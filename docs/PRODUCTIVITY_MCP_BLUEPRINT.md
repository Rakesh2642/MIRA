# MIRA Daily Activity & Productivity Agent (v1.0 + Free MCP & Gmail Blueprint)

This document details MIRA's implementation of the **Daily Activity & Productivity Agent Blueprint** using 100% free/open-source components and a user-controlled MCP integration layer.

## 1. Canonical Ownership & Scope Isolation
- MIRA owns canonical **Tasks**, **Notes**, **Plans (`DailyPlan` / `PlanBlock`)**, **Activity Events**, **Focus Sessions**, and **Integrations**.
- Every task, note, plan block, and activity event carries an explicit **scope**:
  - `WORK`, `PERSONAL`, `SHARED`, or `UNCLASSIFIED`.
- Explicit scope words override conversation hints; ambiguous items stay `UNCLASSIFIED` rather than guessing; `WORK` reports/summaries exclude `PERSONAL` items.

## 2. Priority Scoring & Constraint-Based Daily Planner
- Separate stored dimensions: `importance` (1–5), `urgency` (1–5), `deadline_at`, `is_hard_deadline`, `estimated_minutes`, `remaining_minutes`, `flexibility`, `depends_on_task_id`.
- Deterministic explainable scoring (`app/modules/productivity/planner.py`):
  `0.25*importance + 0.20*urgency + 0.20*deadline_pressure + 0.15*goal_alignment + 0.10*dependency_impact + 0.10*effort_fit`.
- Scheduler packs tasks into working hours while honoring **user-locked blocks**, fixed calendar events, dependencies, and buffers, producing transparent unscheduled reasons.

## 3. Free MCP Server & Personal Gmail / Calendar Integration
- **MIRA MCP Server** (`app/modules/mcp/server.py`): Built on the MIT-licensed official `mcp` Python SDK (`FastMCP`), exposing narrow, policy-checked tools (`task_create`, `task_update`, `task_complete`, `note_create`, `note_search`, `plan_generate`, `plan_preview`, `activity_log`, `daily_report`, `calendar_availability`, `gmail_inbox_digest`, `gmail_capture_to_inbox`).
- **Personal Gmail + Google Calendar Connector** (`app/modules/integrations/google_mcp.py`):
  - **100% Free Path (OAuth 2.0 + PKCE)**: Create a free Google Cloud project in *Testing* mode (no billing required for personal use), add your personal Gmail as a Test User, and set `GOOGLE_OAUTH_CLIENT_ID` / `GOOGLE_OAUTH_CLIENT_SECRET` in `.env` to authorize `gmail.readonly`, `calendar.readonly`, and optional `calendar.events` (using `syncToken` incremental sync + HTTP `410` recovery).
  - **Zero-Setup Free Path**: Connect your personal Gmail address + public/private `.ics` (RFC 5545 iCalendar) feed URL in Settings/Hub without needing Google Cloud credentials, or connect external free MCP servers via `MIRA_MCP_EXTERNAL_SERVERS_JSON`.
