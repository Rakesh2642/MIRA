"""MIRA Exhaustive Timed Test & Benchmark Runner (100% API, Voice Tool, MCP & Orchestrator Coverage).

Measures wall-clock latency (duration_ms) for every FastAPI endpoint,
Voice Agent @function_tool, MCP Server tool, and Orchestrator internal tool.

Outputs:
- testing/results.json
- testing/TEST_REPORT.md

Run:
    cd backend
    .venv/Scripts/python.exe ../testing/run_comprehensive_suite.py
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import Any

import docx
import pymupdf

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
TESTING_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

TEST_DB_PATH = TESTING_DIR / "testing_suite.db"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["GEMINI_API_KEY"] = ""
os.environ["LLM_PROVIDER"] = "local"
os.environ["LIVEKIT_URL"] = ""
os.environ["LIVEKIT_API_KEY"] = ""
os.environ["LIVEKIT_API_SECRET"] = ""

import httpx
from httpx import ASGITransport, AsyncClient

from app.core.config import get_settings
from app.core.database import AsyncSessionLocal, engine, init_db
from app.main import app
from app.modules.auth.service import get_or_create_local_user
from app.orchestrator.orchestrator import MiraOrchestrator
from voice_agent.agent import MiraVoiceAssistant


@dataclass
class StepMetric:
    module: str
    kind: str  # API | MCP Tool | Voice Tool | Orchestrator Tool
    target: str
    description: str
    status_code: int | str
    duration_ms: float
    passed: bool
    detail: str = ""


class _DummyRunCtx:
    """Minimal stub context for timing MiraVoiceAssistant @function_tool calls."""


class SuiteRunner:
    def __init__(self) -> None:
        self.metrics: list[StepMetric] = []

    async def time_api(
        self,
        client: AsyncClient,
        module: str,
        method: str,
        url: str,
        description: str,
        *,
        headers: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        files: Any = None,
        expected_status: int | tuple[int, ...] = 200,
        assert_fn: Any = None,
    ) -> httpx.Response:
        t0 = time.perf_counter()
        resp = await client.request(
            method, url, headers=headers, json=json_body, params=params, files=files
        )
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        expected = (expected_status,) if isinstance(expected_status, int) else expected_status
        ok = resp.status_code in expected
        detail = ""
        if ok and assert_fn is not None:
            try:
                res = assert_fn(resp.json())
                if isinstance(res, tuple):
                    ok, detail = bool(res[0]), str(res[1])
                elif isinstance(res, bool):
                    ok = res
            except Exception as exc:
                ok = False
                detail = f"Assertion error: {exc}"
        elif not ok:
            detail = resp.text[:160]

        self.metrics.append(
            StepMetric(
                module=module,
                kind="API",
                target=f"{method} {url}",
                description=description,
                status_code=resp.status_code,
                duration_ms=elapsed_ms,
                passed=ok,
                detail=detail,
            )
        )
        return resp

    async def time_call(
        self,
        module: str,
        kind: str,
        target: str,
        description: str,
        coro: Any,
        assert_fn: Any = None,
    ) -> Any:
        t0 = time.perf_counter()
        ok = True
        detail = ""
        result: Any = None
        try:
            result = await coro
            if assert_fn is not None:
                res = assert_fn(result)
                if isinstance(res, tuple):
                    ok, detail = bool(res[0]), str(res[1])
                else:
                    ok = bool(res)
        except Exception as exc:
            ok = False
            detail = str(exc)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        self.metrics.append(
            StepMetric(
                module=module,
                kind=kind,
                target=target,
                description=description,
                status_code="OK" if ok else "ERR",
                duration_ms=elapsed_ms,
                passed=ok,
                detail=detail,
            )
        )
        return result


async def run_all_tests() -> int:
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    get_settings.cache_clear()
    await init_db()

    runner = SuiteRunner()
    stage_traces: list[dict[str, Any]] = []

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # ==================================================================
        # 0. Core, Health & Auth
        # ==================================================================
        m_core = "0. Core & Auth"
        await runner.time_api(
            client, m_core, "GET", "/api/v1/health", "Backend & DB health check",
            assert_fn=lambda d: (d.get("status") == "ok", f"db={d.get('database_backend')}"),
        )
        await runner.time_api(
            client, m_core, "GET", "/api/v1/modules", "List all 10 PRD modules",
            assert_fn=lambda d: (len(d) == 10, f"modules={len(d)}"),
        )
        reg1 = await runner.time_api(
            client, m_core, "POST", "/api/v1/auth/register", "Register primary user (Argon2 + JWT)",
            json_body={"email": "suite.primary@mira.ai", "password": "StrongPassword123!", "full_name": "Suite Primary"},
            expected_status=201,
        )
        h1 = {"Authorization": f"Bearer {reg1.json()['access_token']}"}
        reg2 = await runner.time_api(
            client, m_core, "POST", "/api/v1/auth/register", "Register secondary isolation user",
            json_body={"email": "suite.other@mira.ai", "password": "StrongPassword123!", "full_name": "Suite Secondary"},
            expected_status=201,
        )
        h2 = {"Authorization": f"Bearer {reg2.json()['access_token']}"}
        await runner.time_api(
            client, m_core, "POST", "/api/v1/auth/login", "Login with email & Argon2 password",
            json_body={"email": "suite.primary@mira.ai", "password": "StrongPassword123!"},
        )
        await runner.time_api(
            client, m_core, "GET", "/api/v1/auth/me", "Inspect authenticated profile (/auth/me)",
            headers=h1,
            assert_fn=lambda d: (d["email"] == "suite.primary@mira.ai", d["email"]),
        )

        # ==================================================================
        # 1. AI Voice & Conversation Module
        # ==================================================================
        m_voice = "1. AI Voice & Conversation"
        await runner.time_api(
            client, m_voice, "GET", "/api/v1/voice/health",
            "Voice pipeline health (ASR, TTS, LiveKit, Ollama, privacy)",
            assert_fn=lambda d: (d["asr"]["fallback_asr"]["installed"] is True, f"whisper={d['asr']['fallback_asr']['model_id']}"),
        )
        await runner.time_api(
            client, m_voice, "POST", "/api/v1/voice/token",
            "Request LiveKit JWT token",
            json_body={"participant_name": "suite-user"},
        )
        await runner.time_api(
            client, m_voice, "POST", "/api/v1/voice/session",
            "Initialize multilingual voice session",
            headers=h1, json_body={"language_mode": "auto", "participant_name": "suite-user"},
            assert_fn=lambda d: (bool(d.get("conversation_id")), f"persona={d.get('voice_persona')}"),
        )
        await runner.time_api(
            client, m_voice, "POST", "/api/v1/voice/transcribe",
            "Ephemeral ASR endpoint validation check",
            headers=h1, files={"file": ("empty.wav", b"", "audio/wav")},
            expected_status=400, assert_fn=lambda _d: (True, "rejected empty audio cleanly"),
        )
        await runner.time_api(
            client, m_voice, "GET", "/api/v1/preferences/voice",
            "Read voice & language preference", headers=h1,
        )
        await runner.time_api(
            client, m_voice, "PATCH", "/api/v1/preferences/voice",
            "Update register=everyday & speed=1.05", headers=h1,
            json_body={"register": "everyday", "speed": 1.05},
        )
        c_ta = await runner.time_api(
            client, m_voice, "POST", "/api/v1/chat",
            "Chat turn: Tamil + English code-mix + urgent tone hint", headers=h1,
            json_body={"message": "வணக்கம், Databricks pipeline error fix பண்ணு asap"},
            assert_fn=lambda d: (d["response_language"] == "ta" and d["is_code_mixed"], f"{d['detected_language']}->{d['response_language']}"),
        )
        conv_id = c_ta.json()["conversation_id"]
        await runner.time_api(
            client, m_voice, "POST", "/api/v1/chat",
            "Chat turn: Mid-session auto switch to Telugu", headers=h1,
            json_body={"message": "నమస్కారం, ఈ రోజు నా tasks చెప్పు", "conversation_id": conv_id},
            assert_fn=lambda d: (d["conversation_id"] == conv_id and d["response_language"] == "te", f"{d['detected_language']}->{d['response_language']}"),
        )
        await runner.time_api(
            client, m_voice, "POST", "/api/v1/chat",
            "Chat turn: Romanized Tamil auto-detection", headers=h1,
            json_body={"message": "naan innaiku office poren, konjam help pannunga", "conversation_id": conv_id},
            assert_fn=lambda d: (d["response_language"] == "ta", "roman->ta"),
        )
        await runner.time_api(
            client, m_voice, "POST", "/api/v1/chat",
            "Chat turn: Manual persistent lock ('talk in Telugu')", headers=h1,
            json_body={"message": "talk in Telugu", "conversation_id": conv_id},
            assert_fn=lambda d: (d["response_language"] == "te", "locked=te"),
        )
        await runner.time_api(
            client, m_voice, "POST", "/api/v1/chat",
            "Chat turn: Manual restore Auto ('switch to auto')", headers=h1,
            json_body={"message": "switch to auto", "conversation_id": conv_id},
        )
        await runner.time_api(
            client, m_voice, "POST", "/api/v1/chat",
            "Chat turn: One-turn Hindi override", headers=h1,
            json_body={"message": "Summarize my goals in Hindi", "conversation_id": conv_id},
            assert_fn=lambda d: (d["detected_language"] == "en" and d["response_language"] == "hi", "en->hi"),
        )
        await runner.time_api(
            client, m_voice, "GET", "/api/v1/conversations",
            "List user conversations", headers=h1,
        )
        await runner.time_api(
            client, m_voice, "GET", f"/api/v1/conversations/{conv_id}/messages",
            "Fetch flat messages for conversation", headers=h1,
        )
        conv_detail = await runner.time_api(
            client, m_voice, "GET", f"/api/v1/conversations/{conv_id}",
            "Fetch Conversation detail + Turn & InferenceTrace latencies", headers=h1,
            assert_fn=lambda d: (len(d["turns"]) == 12 and len(d["traces"]) == 18, f"turns={len(d['turns'])}, traces={len(d['traces'])}"),
        )
        stage_traces = conv_detail.json().get("traces", [])

        await runner.time_api(
            client, m_voice, "GET", "/api/v1/privacy/consent",
            "List user consent records", headers=h1,
        )
        await runner.time_api(
            client, m_voice, "PUT", "/api/v1/privacy/consent",
            "Disable emotion_adaptation consent", headers=h1,
            json_body={"purpose": "emotion_adaptation", "granted": False},
        )
        await runner.time_api(
            client, m_voice, "POST", "/api/v1/chat",
            "Verify neutral tone fallback after emotion opt-out", headers=h1,
            json_body={"message": "This build is failing and broken!", "conversation_id": conv_id},
            assert_fn=lambda d: (d["tone_hint"] == "neutral", f"tone={d['tone_hint']}"),
        )

        # All Voice Agent @function_tool methods
        def voice_mock_handler(request: httpx.Request) -> httpx.Response:
            p = request.url.path
            m = request.method
            if m == "POST" and p == "/api/v1/tasks":
                return httpx.Response(201, json={"title": "Voice Task", "priority": "high"})
            if m == "GET" and p == "/api/v1/tasks":
                return httpx.Response(200, json=[{"id": "vt-1", "title": "Voice Task", "priority": "high"}])
            if m == "POST" and p == "/api/v1/tasks/vt-1/complete":
                return httpx.Response(200, json={"id": "vt-1", "status": "completed"})
            if m == "POST" and p == "/api/v1/activities":
                return httpx.Response(201, json={"title": "Voice Coding", "duration_minutes": 30})
            if m == "POST" and p == "/api/v1/memories":
                return httpx.Response(201, json={"id": "vm-1"})
            if m == "GET" and p == "/api/v1/memories/search":
                return httpx.Response(200, json=[{"content": "Prefer FastAPI"}])
            if m == "POST" and p == "/api/v1/automation/execute":
                return httpx.Response(200, json={"status": "completed", "result_summary": "Navigated ok"})
            if m == "GET" and p == "/api/v1/insights":
                return httpx.Response(200, json={"narrative": "Steady momentum", "pending_tasks": 1, "upcoming_reminders": 1, "recommendations": ["Ship"]})
            if m == "POST" and p == "/api/v1/learning/goals":
                return httpx.Response(201, json={"topic": "Rust", "target_days": 14, "roadmap_markdown": "Week 1: Ownership"})
            if m == "POST" and p == "/api/v1/projects":
                return httpx.Response(201, json={"name": "Voice Project", "status": "active"})
            if m == "GET" and p == "/api/v1/projects":
                return httpx.Response(200, json=[{"name": "Voice Project", "status": "active"}])
            if m == "POST" and p == "/api/v1/reminders":
                return httpx.Response(201, json={"title": "Hydrate", "recurrence": "once"})
            if m == "GET" and p == "/api/v1/reminders":
                return httpx.Response(
                    200,
                    json=[{"id": "rem-1", "title": "Hydrate", "status": "scheduled", "due_at": datetime.now(UTC).isoformat()}],
                )
            if m == "DELETE" and p.startswith("/api/v1/reminders/"):
                return httpx.Response(200, json={"deleted": True})
            if m == "POST" and p == "/api/v1/interviews":
                return httpx.Response(201, json={"questions": [{"question_text": "Explain ACID"}]})
            if m == "GET" and p == "/api/v1/documents/search":
                return httpx.Response(200, json=[{"filename": "spec.md", "summary": "MIRA architecture"}])
            if m == "PATCH" and p == "/api/v1/preferences/voice":
                return httpx.Response(200, json={"input_mode": "auto"})
            return httpx.Response(404)

        import voice_agent.agent as va_mod

        va_transport = httpx.MockTransport(voice_mock_handler)
        real_async = httpx.AsyncClient
        orig_va_client = va_mod.httpx.AsyncClient
        orig_search_web = va_mod.search_web_sync
        va_mod.httpx.AsyncClient = lambda *a, **kw: real_async(*a, **{**kw, "transport": va_transport})  # type: ignore[assignment]
        va_mod.search_web_sync = lambda q: [{"title": "Doc", "href": "https://docs.python.org", "body": f"Result for {q}"}]
        try:
            va = MiraVoiceAssistant()
            va.update_instructions = lambda _ins: asyncio.sleep(0)  # type: ignore[method-assign]
            ctx = _DummyRunCtx()
            await runner.time_call(m_voice, "Voice Tool", "voice.create_task", "Voice create_task tool", va.create_task(ctx, title="Voice Task", priority="high"))  # type: ignore[arg-type]
            await runner.time_call(m_voice, "Voice Tool", "voice.list_pending_tasks", "Voice list_pending_tasks tool", va.list_pending_tasks(ctx))  # type: ignore[arg-type]
            await runner.time_call(m_voice, "Voice Tool", "voice.complete_task", "Voice complete_task tool", va.complete_task(ctx, task_title_or_id="Voice Task"))  # type: ignore[arg-type]
            await runner.time_call(m_voice, "Voice Tool", "voice.log_activity", "Voice log_activity tool", va.log_activity(ctx, title="Voice Coding", category="coding", duration_minutes=30))  # type: ignore[arg-type]
            await runner.time_call(m_voice, "Voice Tool", "voice.save_memory", "Voice save_memory tool", va.save_memory(ctx, content="Prefer FastAPI"))  # type: ignore[arg-type]
            await runner.time_call(m_voice, "Voice Tool", "voice.search_memory", "Voice search_memory tool", va.search_memory(ctx, query="FastAPI"))  # type: ignore[arg-type]
            await runner.time_call(m_voice, "Voice Tool", "voice.search_web", "Voice search_web tool", va.search_web(ctx, query="pgvector"))  # type: ignore[arg-type]
            await runner.time_call(m_voice, "Voice Tool", "voice.browser_control", "Voice browser_control tool (ego lite)", va.browser_control(ctx, action="navigate", target_url="https://example.com"))  # type: ignore[arg-type]
            await runner.time_call(m_voice, "Voice Tool", "voice.get_daily_summary", "Voice get_daily_summary tool", va.get_daily_summary(ctx))  # type: ignore[arg-type]
            await runner.time_call(m_voice, "Voice Tool", "voice.create_learning_roadmap", "Voice create_learning_roadmap tool", va.create_learning_roadmap(ctx, topic="Rust"))  # type: ignore[arg-type]
            await runner.time_call(m_voice, "Voice Tool", "voice.create_project", "Voice create_project tool", va.create_project(ctx, name="Voice Project"))  # type: ignore[arg-type]
            await runner.time_call(m_voice, "Voice Tool", "voice.list_projects", "Voice list_projects tool", va.list_projects(ctx))  # type: ignore[arg-type]
            await runner.time_call(m_voice, "Voice Tool", "voice.create_reminder", "Voice create_reminder tool (3:00 p.m. clock time)", va.create_reminder(ctx, title="Teams call", due_time="3:00 p.m."))  # type: ignore[arg-type]
            await runner.time_call(m_voice, "Voice Tool", "voice.list_reminders", "Voice list_reminders tool", va.list_reminders(ctx))  # type: ignore[arg-type]
            await runner.time_call(m_voice, "Voice Tool", "voice.delete_reminder", "Voice delete_reminder tool", va.delete_reminder(ctx, reminder_id_or_title="Hydrate"))  # type: ignore[arg-type]
            await runner.time_call(m_voice, "Voice Tool", "voice.search_codebase", "Voice read-only search_codebase tool", va.search_codebase(ctx, query="check_due_reminders", folder="backend"))  # type: ignore[arg-type]
            await runner.time_call(m_voice, "Voice Tool", "voice.read_code_file", "Voice read-only read_code_file tool", va.read_code_file(ctx, relative_path="backend/app/modules/reminders/service.py", start_line=1, end_line=40))  # type: ignore[arg-type]
            await runner.time_call(m_voice, "Voice Tool", "voice.start_mock_interview", "Voice start_mock_interview tool", va.start_mock_interview(ctx, topic="SQL"))  # type: ignore[arg-type]
            await runner.time_call(m_voice, "Voice Tool", "voice.search_documents", "Voice search_documents tool", va.search_documents(ctx, query="architecture"))  # type: ignore[arg-type]
            await runner.time_call(m_voice, "Voice Tool", "voice.set_language_mode", "Voice set_language_mode tool", va.set_language_mode(ctx, mode="auto"))  # type: ignore[arg-type]
            await runner.time_call(m_voice, "Voice Tool", "voice.analyze_tone_cue", "Voice analyze_tone_cue tool", va.analyze_tone_cue(ctx, utterance="Quick asap"))  # type: ignore[arg-type]
        finally:
            va_mod.httpx.AsyncClient = orig_va_client  # type: ignore[assignment]
            va_mod.search_web_sync = orig_search_web

        # ==================================================================
        # 2. Personal Memory & Knowledge Module (v2.0)
        # ==================================================================
        m_mem = "2. Personal Memory & Knowledge"

        # Direct CRUD & Aliases & Preferences
        mem_direct = await runner.time_api(
            client, m_mem, "POST", "/api/v1/memories", "Create active memory record",
            headers=h1, json_body={"content": "Prefer pgvector cosine distance", "category": "tech"}, expected_status=201,
        )
        mem_direct_id = mem_direct.json()["id"]
        await runner.time_api(
            client, m_mem, "PATCH", f"/api/v1/memories/{mem_direct_id}", "Patch memory content",
            headers=h1, json_body={"content": "Prefer pgvector HNSW cosine distance"},
        )
        await runner.time_api(
            client, m_mem, "DELETE", f"/api/v1/memories/{mem_direct_id}", "Delete memory record", headers=h1,
        )
        mem_alias = await runner.time_api(
            client, m_mem, "POST", "/api/v1/memory", "Create memory via Blueprint alias (/memory)",
            headers=h1, json_body={"content": "Prefer casual Tamil tone", "category": "voice"}, expected_status=201,
        )
        await runner.time_api(client, m_mem, "GET", "/api/v1/memory", "List memories via /memory alias", headers=h1)
        await runner.time_api(client, m_mem, "DELETE", f"/api/v1/memory/{mem_alias.json()['id']}", "Delete memory via /memory alias", headers=h1)
        await runner.time_api(client, m_mem, "PUT", "/api/v1/preferences", "Upsert KV preference", headers=h1, json_body={"key": "digest", "value": "morning"})
        await runner.time_api(client, m_mem, "GET", "/api/v1/preferences", "List KV preferences", headers=h1)

        # Sensitivity gate + Approve + Archive
        await runner.time_api(
            client, m_mem, "POST", "/api/v1/chat", "Sensitivity gate: hold secret as candidate",
            headers=h1, json_body={"message": "My API key is sk-test999888777666", "conversation_id": conv_id},
        )
        cands = await runner.time_api(
            client, m_mem, "GET", "/api/v1/memories", "List candidate memories",
            headers=h1, params={"status": "candidate"},
            assert_fn=lambda d: (len(d) >= 1, f"held={len(d)}"),
        )
        cand_sec_id = cands.json()[0]["id"]
        await runner.time_api(client, m_mem, "POST", f"/api/v1/memories/{cand_sec_id}/approve", "Approve candidate -> active", headers=h1)
        await runner.time_api(client, m_mem, "POST", f"/api/v1/memories/{cand_sec_id}/archive", "Archive memory -> archived", headers=h1)

        # Contradiction conflict + Resolution + Versioned Correction + Cross-User Isolation
        await runner.time_api(client, m_mem, "POST", "/api/v1/chat", "Auto-admit PostgreSQL stack fact", headers=h1, json_body={"message": "We use PostgreSQL for our MIRA backend database", "conversation_id": conv_id})
        await runner.time_api(client, m_mem, "POST", "/api/v1/chat", "Trigger conflict (Actually I switched to SQLite)", headers=h1, json_body={"message": "Actually I switched to SQLite for local dev storage", "conversation_id": conv_id})
        confs = await runner.time_api(client, m_mem, "GET", "/api/v1/memories/conflicts/open", "List open memory conflicts", headers=h1)
        conf_id = confs.json()[0]["id"]
        cand_id = confs.json()[0]["candidate"]["id"]
        await runner.time_api(client, m_mem, "POST", f"/api/v1/memories/conflicts/{conf_id}/resolve", "Resolve conflict (resolved_use_new)", headers=h1, json_body={"resolution": "resolved_use_new"})
        await runner.time_api(client, m_mem, "POST", f"/api/v1/memories/{cand_id}/corrections", "Submit versioned correction", headers=h1, json_body={"content": "Use SQLite in local dev and PostgreSQL+pgvector in production", "reason": "clarified"})
        await runner.time_api(client, m_mem, "GET", f"/api/v1/memories/{cand_id}", "Read memory detail & version history (User 1)", headers=h1)
        await runner.time_api(client, m_mem, "GET", f"/api/v1/memories/{cand_id}", "Cross-user isolation check (User 2 -> 404)", headers=h2, expected_status=404)
        await runner.time_api(client, m_mem, "GET", "/api/v1/memories/search", "Hybrid Lexical + RRF Memory Search", headers=h1, params={"q": "PostgreSQL pgvector"})

        # Conversations v2 WorkingContext, Episodes, Routines, Research, Export/Delete
        new_c = await runner.time_api(client, m_mem, "POST", "/api/v1/conversations", "Create explicit conversation", headers=h1, json_body={"title": "Bench Conv", "channel": "text"}, expected_status=201)
        await runner.time_api(client, m_mem, "POST", f"/api/v1/conversations/{new_c.json()['id']}/messages", "Capture message + Outbox event", headers=h1, json_body={"content": "Ship MIRA v2"}, expected_status=201)
        await runner.time_api(client, m_mem, "GET", f"/api/v1/conversations/{conv_id}/context", "Inspect WorkingContext projection", headers=h1)
        await runner.time_api(client, m_mem, "GET", "/api/v1/episodes", "List episodic memories", headers=h1)
        await runner.time_api(client, m_mem, "GET", "/api/v1/routines", "List detected routine candidates", headers=h1)
        await runner.time_api(client, m_mem, "POST", "/api/v1/routines/nonexistent/confirm", "Routine confirm validation (404 guard)", headers=h1, json_body={"approved": True}, expected_status=404)
        await runner.time_api(client, m_mem, "POST", "/api/v1/consolidation/run", "Consolidate episodes into summary", headers=h1)

        rjob = await runner.time_api(
            client, m_mem, "POST", "/api/v1/research/jobs", "Ingest Research (Trust Tier A verification)",
            headers=h1,
            json_body={
                "topic": "pgvector", "question": "How does pgvector index vectors?",
                "supplied_sources": [{"title": "pgvector repo", "href": "https://github.com/pgvector/pgvector", "body": "pgvector supports HNSW and IVFFlat indexes."}],
            },
            expected_status=201,
        )
        await runner.time_api(client, m_mem, "GET", "/api/v1/research/jobs", "List research jobs", headers=h1)
        await runner.time_api(client, m_mem, "GET", f"/api/v1/research/jobs/{rjob.json()['job']['id']}", "Inspect research job claims & sources", headers=h1)
        await runner.time_api(client, m_mem, "POST", "/api/v1/privacy/export", "Privacy JSON Export (/privacy/export)", headers=h1)
        await runner.time_api(client, m_mem, "POST", "/api/v1/export", "Appendix A Export (/export)", headers=h1)

        # ==================================================================
        # 3. Daily Activity, Productivity, Career, Docs, Gmail, ego lite & MCP
        # ==================================================================
        m_prod = "3. Daily Activity, Productivity & MCP"

        # Legacy & v1 Tasks + Scope + Lifecycle + Projects + Activities + Learning + Interviews + Docs + Meetings + Reminders + Insights
        proj = await runner.time_api(client, m_prod, "POST", "/api/v1/projects", "Create Project", headers=h1, json_body={"name": "MIRA Bench Project"}, expected_status=201)
        proj_id = proj.json()["id"]
        await runner.time_api(client, m_prod, "GET", "/api/v1/projects", "List Projects", headers=h1)
        ms = await runner.time_api(client, m_prod, "POST", f"/api/v1/projects/{proj_id}/milestones", "Add Project Milestone", headers=h1, json_body={"title": "Ship Phase 4"}, expected_status=201)
        ms_id = ms.json()["milestones"][0]["id"]
        await runner.time_api(client, m_prod, "POST", f"/api/v1/projects/{proj_id}/milestones/{ms_id}/toggle", "Toggle Project Milestone", headers=h1)

        cap_resp = await runner.time_api(
            client, m_prod, "POST", "/api/v1/captures", "Multi-item Capture (WORK+PERSONAL+UNCLASSIFIED)",
            headers=h1, json_body={"raw_text": "Tomorrow finish the client report, call the clinic, and buy groceries. Groceries are personal."}, expected_status=201,
        )
        clinic_tid = next(t["id"] for t in cap_resp.json()["created_tasks"] if "clinic" in t["title"].lower())
        direct_t = await runner.time_api(client, m_prod, "POST", "/api/v1/tasks", "Create task directly", headers=h1, json_body={"title": "Benchmark Task", "project_id": proj_id, "scope": "WORK"}, expected_status=201)
        direct_tid = direct_t.json()["id"]
        await runner.time_api(client, m_prod, "GET", "/api/v1/tasks", "List WORK tasks", headers=h1, params={"scope": "WORK"})
        await runner.time_api(client, m_prod, "POST", f"/api/v1/tasks/{clinic_tid}/scope", "Change task scope -> PERSONAL", headers=h1, json_body={"scope": "PERSONAL"})
        await runner.time_api(client, m_prod, "PATCH", f"/api/v1/tasks/{clinic_tid}", "Transition task status -> in_progress", headers=h1, json_body={"status": "in_progress"})
        await runner.time_api(client, m_prod, "POST", f"/api/v1/tasks/{direct_tid}/complete", "Complete task directly", headers=h1)
        await runner.time_api(client, m_prod, "GET", f"/api/v1/projects/{proj_id}/state", "Compute Project State projection", headers=h1)
        await runner.time_api(client, m_prod, "GET", "/api/v1/projects/team", "List Delivery Team Skills & Capacity", headers=h1)
        rec_r = await runner.time_api(client, m_prod, "POST", f"/api/v1/projects/{proj_id}/tasks/{direct_tid}/recommend-assignee", "AI Recommend Task Assignee & Reviewer", headers=h1)
        await runner.time_api(client, m_prod, "POST", f"/api/v1/projects/recommendations/{rec_r.json()['id']}/decide", "Human Approve Task Assignment", headers=h1, json_body={"approved": True})
        await runner.time_api(client, m_prod, "POST", f"/api/v1/projects/{proj_id}/github/events", "Ingest GitHub PR Merge Event", headers=h1, json_body={"event_type": "pull_request.closed", "pr_number": 99, "title": "Merge bench fix", "merged": True, "ci_status": "passing"})
        await runner.time_api(client, m_prod, "GET", f"/api/v1/projects/{proj_id}/intelligence", "Compute Live Delivery Intelligence & Metrics", headers=h1)
        await runner.time_api(client, m_prod, "POST", f"/api/v1/projects/{proj_id}/status-update", "Generate Executive Audience Status Update", headers=h1, json_body={"audience": "executive"})
        await runner.time_api(client, m_prod, "POST", f"/api/v1/projects/{proj_id}/docs/generate", "Generate Repo-Cited Technical Documentation", headers=h1, json_body={"doc_type": "api_docs", "focus_query": "projects"})
        await runner.time_api(client, m_prod, "POST", f"/api/v1/projects/{proj_id}/code-assist", "Run Repo-Contextual Code Assist (Debug)", headers=h1, json_body={"mode": "debug", "prompt": "500 duplicate payment on refresh"})
        await runner.time_api(client, m_prod, "POST", f"/api/v1/projects/{proj_id}/ask", "Ask AI Delivery Copilot Q&A", headers=h1, json_body={"question": "Who has capacity?"})
        await runner.time_api(client, m_prod, "GET", f"/api/v1/projects/{proj_id}/audit", "Fetch Delivery Copilot Audit Trail", headers=h1)

        note_p = await runner.time_api(client, m_prod, "POST", "/api/v1/notes", "Create PERSONAL note", headers=h1, json_body={"body": "Buy fruit\nCall bank", "scope": "PERSONAL"}, expected_status=201)
        await runner.time_api(client, m_prod, "GET", "/api/v1/notes", "Query scoped WORK notes", headers=h1, params={"scope": "WORK"})
        await runner.time_api(client, m_prod, "POST", f"/api/v1/notes/{note_p.json()['id']}/to-tasks", "Convert PERSONAL note -> Tasks", headers=h1)

        plan_r = await runner.time_api(client, m_prod, "POST", "/api/v1/plans/generate", "Generate constraint-based Daily Plan", headers=h1, json_body={"work_start_hour": 9, "work_end_hour": 18})
        pid = plan_r.json()["id"]
        blk_id = plan_r.json()["blocks"][0]["id"]
        await runner.time_api(client, m_prod, "GET", "/api/v1/plans/today", "Fetch today's schedule", headers=h1)
        await runner.time_api(client, m_prod, "POST", f"/api/v1/plans/blocks/{blk_id}/lock", "Lock schedule block", headers=h1, json_body={"locked": True})
        await runner.time_api(client, m_prod, "POST", f"/api/v1/plans/{pid}/accept", "Accept daily schedule", headers=h1)
        await runner.time_api(client, m_prod, "GET", "/api/v1/plans/missed", "Detect missed/unconfirmed plan blocks", headers=h1)

        act_r = await runner.time_api(client, m_prod, "POST", "/api/v1/activities", "Log activity record", headers=h1, json_body={"title": "API Bench", "category": "coding", "duration_minutes": 45}, expected_status=201)
        _ = act_r
        await runner.time_api(client, m_prod, "GET", "/api/v1/activities", "List logged activities", headers=h1)
        await runner.time_api(client, m_prod, "GET", "/api/v1/activities/summary", "Compute 7-day activity summary", headers=h1)

        fs = await runner.time_api(client, m_prod, "POST", "/api/v1/focus/start", "Start Focus Timer", headers=h1, json_body={"title": "Deep Work", "scope": "WORK"}, expected_status=201)
        await runner.time_api(client, m_prod, "POST", f"/api/v1/focus/{fs.json()['id']}/stop", "Stop Focus Timer", headers=h1)
        await runner.time_api(client, m_prod, "GET", "/api/v1/activity/events", "List append-only ActivityEvents", headers=h1)
        await runner.time_api(client, m_prod, "GET", "/api/v1/reports/daily", "Build WORK-scoped Daily Report", headers=h1, params={"scope": "WORK"})

        # Career & Docs & Reminders & Insights
        iv = await runner.time_api(client, m_prod, "POST", "/api/v1/interviews", "Start Mock Interview", headers=h1, json_body={"topic": "FastAPI", "difficulty": "intermediate", "num_questions": 2}, expected_status=201)
        iv_id = iv.json()["id"]
        qid = iv.json()["questions"][0]["id"]
        await runner.time_api(client, m_prod, "GET", "/api/v1/interviews", "List Mock Interviews", headers=h1)
        await runner.time_api(client, m_prod, "POST", f"/api/v1/interviews/{iv_id}/answer", "Evaluate Interview Answer", headers=h1, json_body={"question_id": qid, "answer": "Async handlers prevent blocking."})
        await runner.time_api(client, m_prod, "GET", f"/api/v1/interviews/{iv_id}", "Fetch Interview Detail", headers=h1)

        await runner.time_api(client, m_prod, "GET", "/api/v1/learning/profile", "Get Learner Profile", headers=h1)
        await runner.time_api(client, m_prod, "PUT", "/api/v1/learning/profile", "Update Learner Profile stack", headers=h1, json_body={"role": "Data Engineer", "primary_tools": ["Python", "Databricks"]})
        goal = await runner.time_api(client, m_prod, "POST", "/api/v1/learning/goals", "Create Learning Goal & Roadmap", headers=h1, json_body={"topic": "pgvector", "target_days": 14}, expected_status=201)
        goal_id = goal.json()["id"]
        await runner.time_api(client, m_prod, "GET", "/api/v1/learning/goals", "List Learning Goals", headers=h1)
        await runner.time_api(client, m_prod, "POST", f"/api/v1/learning/goals/{goal_id}/approve", "Approve Learning Roadmap", headers=h1, json_body={"approved": True})
        await runner.time_api(client, m_prod, "POST", f"/api/v1/learning/goals/{goal_id}/explain", "Explain Concept in User Work Context", headers=h1, json_body={"concept": "HNSW Indexing"})
        await runner.time_api(client, m_prod, "POST", f"/api/v1/learning/goals/{goal_id}/lab", "Generate Guided Hands-On Lab", headers=h1, json_body={"focus_topic": "pgvector setup"})
        await runner.time_api(client, m_prod, "POST", f"/api/v1/learning/goals/{goal_id}/checkpoint", "Save Learning Checkpoint to Memory", headers=h1, json_body={"note": "Completed HNSW Lab", "minutes_spent": 30, "progress_delta": 20})
        await runner.time_api(client, m_prod, "POST", f"/api/v1/learning/goals/{goal_id}/progress", "Log Learning Progress", headers=h1, json_body={"note": "Read HNSW", "minutes_spent": 30, "progress_delta": 20})
        await runner.time_api(client, m_prod, "GET", "/api/v1/learning/companion", "Get Calendar-Aware Learning Companion Brief", headers=h1)

        await runner.time_api(client, m_prod, "POST", "/api/v1/documents/upload", "Upload & extract document", headers=h1, files={"file": ("bench.txt", b"MIRA uses PostgreSQL and FastAPI.", "text/plain")}, expected_status=201)
        await runner.time_api(client, m_prod, "GET", "/api/v1/documents", "List Documents", headers=h1)
        await runner.time_api(client, m_prod, "GET", "/api/v1/documents/search", "Search Documents", headers=h1, params={"q": "PostgreSQL"})

        mtg = await runner.time_api(client, m_prod, "POST", "/api/v1/meetings", "Summarize Meeting & Action Items", headers=h1, json_body={"title": "Sync", "transcript": "Action: Deploy MIRA backend."}, expected_status=201)
        await runner.time_api(client, m_prod, "GET", "/api/v1/meetings", "List Meetings", headers=h1)
        if mtg.json().get("action_items"):
            aid = mtg.json()["action_items"][0]["id"]
            await runner.time_api(client, m_prod, "POST", f"/api/v1/meetings/{mtg.json()['id']}/action-items/{aid}/toggle", "Toggle Meeting Action Item", headers=h1)

        rem = await runner.time_api(client, m_prod, "POST", "/api/v1/reminders", "Schedule Reminder (in_minutes=0 immediate due)", headers=h1, json_body={"title": "Standup", "in_minutes": 0}, expected_status=201)
        await runner.time_api(client, m_prod, "GET", "/api/v1/reminders", "List Reminders", headers=h1)
        await runner.time_api(client, m_prod, "GET", "/api/v1/reminders/due", "Fetch Due / Triggered Reminders", headers=h1, assert_fn=lambda d: (len(d) >= 1, f"due={len(d)}"))
        await runner.time_api(client, m_prod, "POST", f"/api/v1/reminders/{rem.json()['id']}/snooze", "Snooze Reminder (+15m)", headers=h1, json_body={"snooze_minutes": 15})
        await runner.time_api(client, m_prod, "POST", f"/api/v1/reminders/{rem.json()['id']}/complete", "Complete Reminder", headers=h1)
        await runner.time_api(client, m_prod, "DELETE", f"/api/v1/reminders/{rem.json()['id']}", "Delete Reminder permanently", headers=h1)
        await runner.time_api(client, m_prod, "POST", "/api/v1/assistant/interpret", "Interpret NL Recurring Schedule (RFC 5545)", headers=h1, json_body={"message": "Remind me to review metrics every Monday and Wednesday at 7 PM"})
        await runner.time_api(client, m_prod, "POST", "/api/v1/calendar/availability", "Check Conflict-Free Availability Slots", headers=h1, json_body={"duration_minutes": 30})
        fu_r = await runner.time_api(client, m_prod, "POST", "/api/v1/followups", "Create Business-Day Follow-Up Rule", headers=h1, json_body={"title": "Vendor Follow-up", "recipient": "ops@example.com", "wait_business_days": 2}, expected_status=201)
        await runner.time_api(client, m_prod, "POST", f"/api/v1/followups/{fu_r.json()['id']}/evaluate", "Evaluate Follow-up & Generate Draft", headers=h1, json_body={"force_deadline_elapsed": True})
        await runner.time_api(client, m_prod, "GET", "/api/v1/scheduling/approvals", "List Pending Scheduling Approvals", headers=h1)
        await runner.time_api(client, m_prod, "GET", "/api/v1/scheduling/metrics", "Fetch Scheduling Delivery Ledger & Metrics", headers=h1)
        await runner.time_api(client, m_prod, "POST", "/api/v1/diagnostics/search", "Read-only diagnostics codebase search", headers=h1, json_body={"query": "check_due_reminders", "folder": "backend"})
        await runner.time_api(client, m_prod, "POST", "/api/v1/diagnostics/read", "Read-only diagnostics source slice", headers=h1, json_body={"path": "backend/app/modules/reminders/service.py", "start_line": 1, "end_line": 30})
        await runner.time_api(client, m_prod, "POST", "/api/v1/diagnostics/inspect", "Read-only diagnostics full issue inspection", headers=h1, json_body={"issue": "why didn't my 3pm reminder fire?"})
        await runner.time_api(client, m_prod, "GET", "/api/v1/insights", "Generate Proactive Insights", headers=h1)
        wa_r = await runner.time_api(client, m_prod, "POST", "/api/v1/work-activities", "Capture Manual/Voice Work Activity with Blocker Detection", headers=h1, json_body={"summary": "Fixed refresh query; blocked waiting for review", "outcome": "Verified locally"}, expected_status=201)
        wa_id = wa_r.json()["activity"]["id"]
        await runner.time_api(client, m_prod, "PATCH", f"/api/v1/work-activities/{wa_id}", "Confirm Captured Work Activity", headers=h1, json_body={"verification_status": "confirmed"})
        await runner.time_api(client, m_prod, "GET", "/api/v1/blockers", "List Extracted Blockers", headers=h1)
        rnk_r = await runner.time_api(client, m_prod, "GET", "/api/v1/insights/ranked", "Compute Weighted Ranked Proactive Insights", headers=h1)
        if rnk_r.json():
            await runner.time_api(client, m_prod, "POST", f"/api/v1/insights/{rnk_r.json()[0]['id']}/feedback", "Accept Ranked Insight", headers=h1, json_body={"action": "accept"})
        cl_r = await runner.time_api(client, m_prod, "POST", "/api/v1/claims", "Draft Grounded Achievement Claim", headers=h1, json_body={"title": "Query Optimization", "claim_text": "Resolved refresh bug", "evidence_ids": [wa_id]}, expected_status=201)
        await runner.time_api(client, m_prod, "PATCH", f"/api/v1/claims/{cl_r.json()['id']}", "Confirm Grounded Claim", headers=h1, json_body={"verification_status": "confirmed"})
        rep_r = await runner.time_api(client, m_prod, "POST", "/api/v1/reports/weekly/generate", "Generate Evidence-Backed Weekly Report", headers=h1, json_body={"timezone": "Asia/Kolkata"}, expected_status=201)
        await runner.time_api(client, m_prod, "POST", f"/api/v1/reports/{rep_r.json()['id']}/confirm", "Confirm Weekly Report Version", headers=h1)
        await runner.time_api(client, m_prod, "GET", f"/api/v1/reports/{rep_r.json()['id']}/export-docx", "Export Weekly Report DOCX", headers=h1)

        # Personal Gmail, ego lite Browser Automation & ALL 13 MCP Tools
        await runner.time_api(client, m_prod, "POST", "/api/v1/integrations/google/connect-local", "Connect Personal Gmail (Zero-Cost)", headers=h1, json_body={"account_email": "rakesh.personal@gmail.com"})
        await runner.time_api(client, m_prod, "GET", "/api/v1/integrations/connections", "List connected integrations", headers=h1)
        await runner.time_api(client, m_prod, "POST", "/api/v1/integrations/google/oauth/start", "Generate Google OAuth PKCE URL", headers=h1)
        await runner.time_api(client, m_prod, "GET", "/api/v1/integrations/google/callback", "OAuth callback state validation check", params={"code": "x", "state": "invalid"}, expected_status=400)
        await runner.time_api(client, m_prod, "POST", "/api/v1/integrations/google/sync", "Sync Google Calendar / ICS feed", headers=h1)
        await runner.time_api(client, m_prod, "GET", "/api/v1/integrations/google/gmail/digest", "Fetch Gmail Inbox Digest", headers=h1)

        await runner.time_api(client, m_prod, "GET", "/api/v1/automation/browser/status", "Detect Citro Labs ego lite browser", assert_fn=lambda d: (d["configured_engine"] == "ego_lite" and d["executable_exists"] is True, f"exists={d['executable_exists']}"))
        auto_g = await runner.time_api(client, m_prod, "POST", "/api/v1/automation/execute", "Queue sensitive ego lite form action", headers=h1, json_body={"action": "submit_form", "target_url": "https://example.com"})
        await runner.time_api(client, m_prod, "POST", f"/api/v1/automation/{auto_g.json()['id']}/confirm", "Reject queued automation safely", headers=h1, json_body={"approved": False})
        await runner.time_api(client, m_prod, "GET", "/api/v1/automation/logs", "List browser automation logs", headers=h1)
        await runner.time_api(client, m_prod, "PUT", "/api/v1/automation/permissions/domains", "Grant allowed HTTPS domain permission", headers=h1, json_body={"domain": "supplier-a.example", "permission_level": "supervised"})
        await runner.time_api(client, m_prod, "GET", "/api/v1/automation/permissions/domains", "List domain permissions", headers=h1)
        sup_t = await runner.time_api(client, m_prod, "POST", "/api/v1/automation/tasks", "Create Supervised Browser Task", headers=h1, json_body={"title": "Collect supplier quotes", "instruction": "Extract quote & prepare submit", "mode": "supervised", "domains": ["supplier-a.example"]}, expected_status=201)
        sup_tid = sup_t.json()["id"]
        await runner.time_api(client, m_prod, "POST", f"/api/v1/automation/tasks/{sup_tid}/plan", "Generate & Policy-Check Typed Plan", headers=h1)
        sup_r = await runner.time_api(client, m_prod, "POST", f"/api/v1/automation/tasks/{sup_tid}/runs", "Run Supervised Workflow to Approval Gate", headers=h1, json_body={})
        sup_rid = sup_r.json()["run_id"]
        appr_obj = sup_r.json()["approvals"][0]
        await runner.time_api(client, m_prod, "POST", f"/api/v1/automation/approvals/{appr_obj['approval_id']}/decision", "Approve Exact Fingerprint Payload", headers=h1, json_body={"decision": "approve", "action_fingerprint": appr_obj["action_fingerprint"]})
        await runner.time_api(client, m_prod, "GET", f"/api/v1/automation/runs/{sup_rid}/artifacts", "Fetch Redacted Automation Artifacts", headers=h1)
        await runner.time_api(client, m_prod, "GET", "/api/v1/automation/templates", "List Automation Workflow Templates", headers=h1)
        await runner.time_api(client, m_prod, "GET", "/api/v1/automation/audit", "List Supervised Automation Audit Trail", headers=h1)

        await runner.time_api(client, m_prod, "GET", "/api/v1/integrations/mcp/tools", "List all 13 MCP Server tools", assert_fn=lambda d: (len(d) == 13, f"count={len(d)}"))

        # ALL 13 MCP tools timed individually
        mcp_t_create = await runner.time_api(client, m_prod, "POST", "/api/v1/integrations/mcp/call", "[MCP 1/13] task_create", headers=h1, json_body={"tool_name": "task_create", "arguments": {"title": "MCP Bench Task", "scope": "PERSONAL"}})
        mcp_tid = mcp_t_create.json()["result"]["id"]
        for label, tname, targs in [
            ("[MCP 2/13] task_update", "task_update", {"task_id": mcp_tid, "status": "in_progress", "scope": "WORK"}),
            ("[MCP 3/13] task_complete", "task_complete", {"task_id": mcp_tid, "completion_evidence": "Done via MCP"}),
            ("[MCP 4/13] note_create", "note_create", {"body": "MCP note payload", "scope": "WORK"}),
            ("[MCP 5/13] note_search", "note_search", {"query": "MCP", "scope": "WORK"}),
            ("[MCP 6/13] capture_to_inbox", "capture_to_inbox", {"raw_text": "Prepare demo and buy snacks. Snacks are personal."}),
            ("[MCP 7/13] plan_generate", "plan_generate", {"work_start_hour": 9, "work_end_hour": 18}),
            ("[MCP 8/13] plan_preview", "plan_preview", {}),
            ("[MCP 9/13] activity_log", "activity_log", {"title": "MCP Logged Work", "category": "coding", "duration_minutes": 20}),
            ("[MCP 10/13] daily_report", "daily_report", {"scope": "WORK"}),
            ("[MCP 11/13] calendar_availability", "calendar_availability", {}),
            ("[MCP 12/13] gmail_inbox_digest", "gmail_inbox_digest", {"max_results": 3}),
            ("[MCP 13/13] browser_action", "browser_action", {"action": "submit_form", "target_url": "https://example.com"}),
        ]:
            await runner.time_api(client, m_prod, "POST", "/api/v1/integrations/mcp/call", label, headers=h1, json_body={"tool_name": tname, "arguments": targs})

        # ================================================================
        # 4. CAREER INTELLIGENCE & MOCK INTERVIEW MODULE
        # ================================================================
        m_career = "4. Career Intelligence & Mock Interview"
        rv_imp = await runner.time_api(
            client, m_career, "POST", "/api/v1/career/resumes/import-text",
            "Ingest resume & run diagnostic audit", headers=h1, expected_status=201,
            json_body={
                "filename": "bench_resume.txt",
                "title": "Bench DE Resume",
                "raw_text": "Senior Data Engineer\nSkills\nPython, SQL, Databricks, Kubernetes\nExperience\nWorked on SQL and Python pipelines on Databricks.\n",
            },
            assert_fn=lambda d: ("not a verified vendor ATS score" in d["audit"]["disclaimer"], "audit_ok"),
        )
        rv_id = rv_imp.json()["resume_version"]["id"]
        await runner.time_api(client, m_career, "GET", "/api/v1/career/resumes", "List resume versions", headers=h1)
        await runner.time_api(client, m_career, "POST", f"/api/v1/career/resumes/{rv_id}/analyse", "Re-analyse resume audit", headers=h1)
        await runner.time_api(client, m_career, "GET", "/api/v1/candidates/me/profile", "Fetch CandidateProfile", headers=h1)
        await runner.time_api(client, m_career, "PATCH", "/api/v1/candidates/me/profile", "Update CandidateProfile target roles", headers=h1, json_body={"target_roles": ["Data Engineer"]})

        jd_r = await runner.time_api(
            client, m_career, "POST", "/api/v1/career/job-descriptions",
            "Ingest target Job Description", headers=h1, expected_status=201,
            json_body={"company": "Acme", "role": "Senior Data Engineer", "seniority": "senior", "raw_text": "Requirements: Python, SQL, Databricks, Airflow."},
        )
        jd_id = jd_r.json()["id"]
        await runner.time_api(client, m_career, "GET", "/api/v1/career/job-descriptions", "List saved JDs", headers=h1)
        await runner.time_api(client, m_career, "POST", "/api/v1/career/matches", "Run JD match assessment matrix", headers=h1, expected_status=201, json_body={"resume_version_id": rv_id, "jd_id": jd_id})
        ch_r = await runner.time_api(client, m_career, "POST", f"/api/v1/career/resumes/{rv_id}/tailor", "Propose anti-fabrication tailoring diffs", headers=h1, json_body={"jd_id": jd_id})
        if ch_r.json():
            await runner.time_api(client, m_career, "POST", f"/api/v1/career/changes/{ch_r.json()[0]['id']}/decide", "Approve evidence-grounded ResumeChange diff", headers=h1, json_body={"approved": True})
        await runner.time_api(client, m_career, "GET", f"/api/v1/career/resumes/{rv_id}/changes", "List ResumeChange diffs", headers=h1)
        await runner.time_api(client, m_career, "GET", f"/api/v1/career/resumes/{rv_id}/export-docx", "Export tailored DOCX resume", headers=h1)
        await runner.time_api(
            client, m_career, "POST", "/api/v1/career/company-prep",
            "Generate provenance-labeled Company Prep brief", headers=h1,
            json_body={
                "company": "Databricks",
                "role": "Data Engineer",
                "jd_text": "SQL window functions and Delta Lake",
                "supplied_sources": [{"title": "Forum Report", "uri": "https://stackoverflow.com/questions/databricks-sql", "body": "Asked SQL deduplication and Delta Lake merge."}],
            },
        )
        c_iv = await runner.time_api(
            client, m_career, "POST", "/api/v1/interviews",
            "Start adaptive SQL Mock Interview (strict mode)", headers=h1, expected_status=201,
            json_body={"topic": "SQL Window Functions", "difficulty": "intermediate", "num_questions": 2, "mode": "strict", "experience_years": 4},
        )
        c_iv_id = c_iv.json()["id"]
        c_q_id = c_iv.json()["questions"][0]["id"]
        await runner.time_api(
            client, m_career, "POST", f"/api/v1/interviews/{c_iv_id}/answer",
            "Evaluate SQL answer & spawn adaptive tie-breaker follow-up", headers=h1,
            json_body={"question_id": c_q_id, "answer": "Use GROUP BY user_id and MAX(ts)."},
            assert_fn=lambda d: (any(q["is_follow_up"] for q in d["questions"]), "followup_ok"),
        )
        await runner.time_api(client, m_career, "GET", f"/api/v1/interviews/{c_iv_id}/report", "Fetch 7-day Coaching & 0-5 Rubric Report", headers=h1, assert_fn=lambda d: (len(d["practice_plan"]) == 7, "plan_7d"))
        await runner.time_api(client, m_career, "GET", "/api/v1/progress/skills", "Fetch longitudinal skill progress", headers=h1)

        # Binary PDF, OCR-fallback PDF, and DOCX uploads
        pdf_doc = pymupdf.open()
        pdf_doc.new_page().insert_text((72, 72), "Data Engineer\nSummary\nBuilt SQL pipelines.\nSkills\nPython, SQL\nExperience\nBuilt ETL jobs.\n")
        pdf_bytes = pdf_doc.tobytes()
        pdf_doc.close()
        await runner.time_api(
            client, m_career, "POST", "/api/v1/career/resumes/upload",
            "Upload native PDF resume (PyMuPDF)", headers=h1, expected_status=201,
            files={"file": ("native_resume.pdf", pdf_bytes, "application/pdf")},
            assert_fn=lambda d: (d["audit"]["quality"]["parser"] == "pymupdf_native", "pdf_high"),
        )
        scan_doc = pymupdf.open()
        scan_doc.new_page()
        scan_bytes = scan_doc.tobytes()
        scan_doc.close()
        await runner.time_api(
            client, m_career, "POST", "/api/v1/career/resumes/upload",
            "Upload scanned/low-text PDF & flag OCR fallback", headers=h1, expected_status=201,
            files={"file": ("scanned_resume.pdf", scan_bytes, "application/pdf")},
            assert_fn=lambda d: (d["audit"]["quality"]["quality"] == "needs_ocr_fallback", "ocr_flagged"),
        )
        d_doc = docx.Document()
        d_doc.add_paragraph("Summary\nBuilt Python and SQL services.")
        d_buf = BytesIO()
        d_doc.save(d_buf)
        await runner.time_api(
            client, m_career, "POST", "/api/v1/career/resumes/upload",
            "Upload DOCX resume (python-docx)", headers=h1, expected_status=201,
            files={"file": ("resume.docx", d_buf.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
            assert_fn=lambda d: (d["audit"]["quality"]["parser"] == "python_docx", "docx_ok"),
        )

        # Cleanup Secondary Privacy Delete Endpoint
        await runner.time_api(client, m_mem, "POST", "/api/v1/privacy/delete", "Wipe User 1 data (/privacy/delete scope=all)", headers=h1, json_body={"scope": "all"})

        # Orchestrator Internal Tool Dispatcher Direct Timings
        orch = MiraOrchestrator()
        async with AsyncSessionLocal() as db:
            l_user = await get_or_create_local_user(db)
            for tool_n, t_args in [
                ("create_task", {"title": "Orch Task"}),
                ("list_pending_tasks", {}),
                ("log_activity", {"title": "Orch Activity", "duration_minutes": 10}),
                ("save_memory", {"content": "Orch Memory"}),
                ("search_memory", {"query": "Orch"}),
                ("create_learning_roadmap", {"topic": "FastAPI"}),
                ("create_project", {"name": "Orch Project"}),
                ("list_projects", {}),
                ("create_reminder", {"title": "Orch Reminder"}),
                ("list_reminders", {}),
                ("start_mock_interview", {"topic": "Python", "num_questions": 1}),
                ("search_documents", {"query": "MIRA"}),
                ("get_daily_summary", {}),
                ("browser_control", {"action": "submit_form", "target_url": "https://example.com"}),
            ]:
                await runner.time_call(
                    m_core,
                    "Orchestrator Tool",
                    f"orch.{tool_n}",
                    f"Orchestrator internal tool '{tool_n}'",
                    orch._execute_tool(db, l_user.id, tool_n, t_args),
                )

    await engine.dispose()
    if TEST_DB_PATH.exists():
        try:
            TEST_DB_PATH.unlink()
        except PermissionError:
            pass

    total_tests = len(runner.metrics)
    passed_tests = sum(1 for m in runner.metrics if m.passed)
    failed_tests = total_tests - passed_tests

    by_module: dict[str, list[StepMetric]] = {}
    for m in runner.metrics:
        by_module.setdefault(m.module, []).append(m)

    summary_rows = []
    for mod_name, items in by_module.items():
        durs = sorted(x.duration_ms for x in items)
        p95_idx = min(len(durs) - 1, int(0.95 * len(durs)))
        summary_rows.append(
            {
                "module": mod_name,
                "total": len(items),
                "passed": sum(1 for x in items if x.passed),
                "min_ms": durs[0],
                "avg_ms": round(sum(durs) / len(durs), 2),
                "p95_ms": durs[p95_idx],
                "max_ms": durs[-1],
                "total_ms": round(sum(durs), 2),
            }
        )

    payload = {
        "generated_at": datetime.now(UTC).isoformat(),
        "totals": {
            "total": total_tests,
            "passed": passed_tests,
            "failed": failed_tests,
            "total_duration_ms": round(sum(m.duration_ms for m in runner.metrics), 2),
        },
        "module_summary": summary_rows,
        "steps": [asdict(m) for m in runner.metrics],
        "sample_inference_traces": stage_traces[:9],
    }
    (TESTING_DIR / "results.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    lines = [
        "# MIRA Exhaustive End-to-End API & Tool Timing Report",
        "",
        f"- **Generated:** {payload['generated_at']}",
        f"- **Total Timed Checks:** {passed_tests}/{total_tests} passed ({failed_tests} failed)",
        f"- **Total Measured Execution Time:** {payload['totals']['total_duration_ms']} ms",
        "- **Scope:** All FastAPI endpoints, all 18 Voice Agent tools, all 13 MCP tools, and 14 Orchestrator internal tools (`LLM_PROVIDER=local`, isolated SQLite `testing_suite.db` cleaned on exit).",
        "",
        "## 1. Module Timing Summary",
        "",
        "| Module | Passed / Total | Min (ms) | Avg (ms) | p95 (ms) | Max (ms) | Total (ms) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for r in summary_rows:
        lines.append(
            f"| {r['module']} | {r['passed']}/{r['total']} | {r['min_ms']} | {r['avg_ms']} | {r['p95_ms']} | {r['max_ms']} | {r['total_ms']} |"
        )

    lines.extend(
        [
            "",
            "## 2. Complete Per-API & Per-Tool Timing Breakdown",
            "",
            "| # | Module | Type | Endpoint / Tool | Description | Status | Duration (ms) | Detail |",
            "| :---: | :--- | :--- | :--- | :--- | :---: | :---: | :--- |",
        ]
    )
    for idx, m in enumerate(runner.metrics, start=1):
        badge = f"PASS ({m.status_code})" if m.passed else f"FAIL ({m.status_code})"
        safe_detail = m.detail.replace("|", "\\|")
        lines.append(
            f"| {idx} | {m.module} | {m.kind} | `{m.target}` | {m.description} | {badge} | **{m.duration_ms}** | {safe_detail} |"
        )

    (TESTING_DIR / "TEST_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"MIRA Exhaustive Suite: {passed_tests}/{total_tests} passed (total={payload['totals']['total_duration_ms']}ms)")
    return 0 if failed_tests == 0 else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(run_all_tests()))
