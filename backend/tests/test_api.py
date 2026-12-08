import os
from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path

import docx
import pymupdf
import pytest
from httpx import ASGITransport, AsyncClient

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_mira.db"
os.environ["GEMINI_API_KEY"] = ""
os.environ["LIVEKIT_URL"] = ""
os.environ["LIVEKIT_API_KEY"] = ""
os.environ["LIVEKIT_API_SECRET"] = ""
os.environ["BROWSER_HEADLESS"] = "true"

from app.core.config import get_settings
from app.core.database import init_db
from app.main import app


@pytest.fixture(autouse=True, scope="module")
async def setup_test_db():
    get_settings.cache_clear()
    db_file = Path("test_mira.db")
    if db_file.exists():
        db_file.unlink()
    await init_db()
    yield
    if db_file.exists():
        try:
            db_file.unlink()
        except PermissionError:
            pass


async def test_health_and_all_10_active_modules():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        health = await client.get("/api/v1/health")
        mods = await client.get("/api/v1/modules")
        shell = await client.get("/api/v1/shell/state")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert mods.status_code == 200
    assert shell.status_code == 200
    assert shell.json()["backend"] == "RUNNING"
    assert "pending_approvals" in shell.json()
    data = mods.json()
    assert len(data) == 10
    assert all(m["status"] == "active" for m in data)


async def test_auth_register_login_and_me():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        reg = await client.post(
            "/api/v1/auth/register",
            json={"email": "rakesh@mira.ai", "password": "StrongPassword123!", "full_name": "Rakesh"},
        )
        assert reg.status_code == 201
        token = reg.json()["access_token"]

        login = await client.post(
            "/api/v1/auth/login",
            json={"email": "rakesh@mira.ai", "password": "StrongPassword123!"},
        )
        assert login.status_code == 200

        me = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200
        assert me.json()["email"] == "rakesh@mira.ai"


async def test_memory_and_preferences_lifecycle():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        created = await client.post(
            "/api/v1/memories",
            json={"content": "Working on Databricks Unity Catalog migration", "category": "project"},
        )
        assert created.status_code == 201
        mem_id = created.json()["id"]

        search = await client.get("/api/v1/memories/search", params={"q": "Unity Catalog"})
        assert search.status_code == 200
        assert len(search.json()) >= 1

        updated = await client.patch(
            f"/api/v1/memories/{mem_id}",
            json={"content": "Completed Databricks Unity Catalog migration"},
        )
        assert updated.status_code == 200
        assert "Completed" in updated.json()["content"]

        pref = await client.put(
            "/api/v1/preferences",
            json={"key": "proactive_digest", "value": "enabled"},
        )
        assert pref.status_code == 200

        deleted = await client.delete(f"/api/v1/memories/{mem_id}")
        assert deleted.status_code == 200


async def test_orchestrator_tasks_and_activities():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        c1 = await client.post("/api/v1/chat", json={"message": "Create task: Review Phase 4"})
        assert c1.status_code == 200
        assert c1.json()["tool_calls"][0]["name"] == "create_task"

        act = await client.post(
            "/api/v1/activities",
            json={"title": "Built MIRA modules", "category": "coding", "duration_minutes": 60},
        )
        assert act.status_code == 201

        summary = await client.get("/api/v1/activities/summary")
        assert summary.status_code == 200
        assert summary.json()["total_minutes"] >= 60


async def test_interviews_learning_and_projects():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        interview = await client.post(
            "/api/v1/interviews",
            json={"topic": "Databricks", "difficulty": "intermediate", "num_questions": 2},
        )
        assert interview.status_code == 201
        idata = interview.json()
        assert len(idata["questions"]) == 2

        answered = await client.post(
            f"/api/v1/interviews/{idata['id']}/answer",
            json={
                "question_id": idata["questions"][0]["id"],
                "answer": "Unity Catalog provides centralized governance across catalogs, schemas, and tables.",
            },
        )
        assert answered.status_code == 200
        assert answered.json()["overall_score"] is not None

        goal = await client.post(
            "/api/v1/learning/goals",
            json={"topic": "FastAPI & Async SQLAlchemy", "target_days": 14},
        )
        assert goal.status_code == 201
        goal_id = goal.json()["id"]

        prog = await client.post(
            f"/api/v1/learning/goals/{goal_id}/progress",
            json={"note": "Completed ORM relationships", "minutes_spent": 40, "progress_delta": 25},
        )
        assert prog.status_code == 200
        assert prog.json()["progress_percent"] == 25

        proj = await client.post(
            "/api/v1/projects",
            json={"name": "MIRA Core", "description": "Personal AI assistant"},
        )
        assert proj.status_code == 201
        proj_id = proj.json()["id"]
        ms = await client.post(
            f"/api/v1/projects/{proj_id}/milestones",
            json={"title": "Ship Phase 4"},
        )
        assert ms.status_code == 201
        assert len(ms.json()["milestones"]) == 1


async def test_documents_meetings_automation_reminders_insights():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        doc = await client.post(
            "/api/v1/documents/upload",
            files={"file": ("notes.txt", b"MIRA architecture uses FastAPI and pgvector.", "text/plain")},
        )
        assert doc.status_code == 201
        assert "FastAPI" in doc.json()["extracted_text"]

        search = await client.get("/api/v1/documents/search", params={"q": "pgvector"})
        assert search.status_code == 200
        assert len(search.json()) >= 1

        meeting = await client.post(
            "/api/v1/meetings",
            json={
                "title": "Architecture Review",
                "transcript": "Decided to use pgvector.\nAction: Add Playwright confirmation gate.",
            },
        )
        assert meeting.status_code == 201
        assert len(meeting.json()["action_items"]) >= 1

        # Sensitive action must wait for explicit confirmation
        auto = await client.post(
            "/api/v1/automation/execute",
            json={"action": "submit_form", "target_url": "https://example.com"},
        )
        assert auto.status_code == 200
        assert auto.json()["status"] == "pending_confirmation"
        log_id = auto.json()["id"]

        rejected = await client.post(
            f"/api/v1/automation/{log_id}/confirm",
            json={"approved": False},
        )
        assert rejected.status_code == 200
        assert rejected.json()["status"] == "rejected"

        due_at = (datetime.now(UTC) + timedelta(hours=2)).isoformat()
        rem = await client.post(
            "/api/v1/reminders",
            json={"title": "Weekly review", "due_at": due_at, "recurrence": "weekly"},
        )
        assert rem.status_code == 201

        insights = await client.get("/api/v1/insights")
        assert insights.status_code == 200
        assert insights.json()["active_projects"] >= 0


async def test_multilingual_chat_switching_and_traces():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Tamil + English code-mix creates conversation
        t1 = await client.post(
            "/api/v1/chat",
            json={"message": "வணக்கம், Databricks pipeline error fix பண்ணு asap"},
        )
        assert t1.status_code == 200
        d1 = t1.json()
        conv_id = d1["conversation_id"]
        assert d1["detected_language"] == "ta"
        assert d1["response_language"] == "ta"
        assert d1["is_code_mixed"] is True
        assert d1["tone_hint"] == "concise_and_direct"

        # 2. Mid-session Telugu switch preserves conversation_id
        t2 = await client.post(
            "/api/v1/chat",
            json={
                "message": "నమస్కారం, ఈ రోజు నా tasks చెప్పు",
                "conversation_id": conv_id,
            },
        )
        assert t2.status_code == 200
        d2 = t2.json()
        assert d2["conversation_id"] == conv_id
        assert d2["detected_language"] == "te"
        assert d2["response_language"] == "te"

        # 3. Romanized everyday Tamil/Telugu auto-detected without manual command
        t2b = await client.post(
            "/api/v1/chat",
            json={
                "message": "naan innaiku office poren, konjam help pannunga",
                "conversation_id": conv_id,
            },
        )
        assert t2b.status_code == 200
        assert t2b.json()["conversation_id"] == conv_id
        assert t2b.json()["detected_language"] == "ta"
        assert t2b.json()["response_language"] == "ta"

        # 4. Manual persistent switch ("talk in Telugu") + restoring Auto ("switch to auto")
        t2c = await client.post(
            "/api/v1/chat",
            json={
                "message": "talk in Telugu",
                "conversation_id": conv_id,
            },
        )
        assert t2c.status_code == 200
        assert t2c.json()["response_language"] == "te"
        pref_after_lock = await client.get("/api/v1/preferences/voice")
        assert pref_after_lock.json()["input_mode"] == "preferred"
        assert pref_after_lock.json()["preferred_response_language"] == "te"

        t2d = await client.post(
            "/api/v1/chat",
            json={
                "message": "switch to auto",
                "conversation_id": conv_id,
            },
        )
        assert t2d.status_code == 200
        pref_after_auto = await client.get("/api/v1/preferences/voice")
        assert pref_after_auto.json()["input_mode"] == "auto"

        # 5. One-turn override in English -> Hindi preserving conversation_id
        t3 = await client.post(
            "/api/v1/chat",
            json={
                "message": "Summarize my goals in Hindi",
                "conversation_id": conv_id,
            },
        )
        assert t3.status_code == 200
        d3 = t3.json()
        assert d3["conversation_id"] == conv_id
        assert d3["detected_language"] == "en"
        assert d3["response_language"] == "hi"

        # 6. Conversation detail endpoint returns turns and inference traces
        detail = await client.get(f"/api/v1/conversations/{conv_id}")
        assert detail.status_code == 200
        body = detail.json()
        assert len(body["turns"]) == 12  # 6 user + 6 assistant
        assert len(body["traces"]) == 18  # language_policy, emotion, llm per user turn


async def test_voice_session_preferences_health_and_privacy():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "privacy@mira.ai",
                "password": "StrongPassword123!",
                "full_name": "Privacy Tester",
            },
        )
        assert reg.status_code == 201
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        # Health endpoint verifies ASR, TTS, LLM, and privacy defaults
        health = await client.get("/api/v1/voice/health")
        assert health.status_code == 200
        h = health.json()
        assert h["privacy"]["raw_audio_retention"] is False
        assert h["asr"]["fallback_asr"]["installed"] is True
        assert set(h["supported_languages"].keys()) == {"en", "ta", "te", "hi"}

        # Voice preferences read + update + emotion opt-out
        pref = await client.get("/api/v1/preferences/voice", headers=headers)
        assert pref.status_code == 200
        assert pref.json()["input_mode"] == "auto"

        patched = await client.patch(
            "/api/v1/preferences/voice",
            headers=headers,
            json={
                "input_mode": "preferred",
                "preferred_response_language": "ta",
                "register": "polite",
                "emotion_adaptation_enabled": False,
            },
        )
        assert patched.status_code == 200
        assert patched.json()["preferred_response_language"] == "ta"
        assert patched.json()["emotion_adaptation_enabled"] is False

        # Voice session creation
        vs = await client.post(
            "/api/v1/voice/session",
            headers=headers,
            json={"language_mode": "auto"},
        )
        assert vs.status_code == 200
        assert vs.json()["input_mode"] == "auto"
        assert vs.json()["voice_persona"] == "Leda"

        # Verify emotion adaptation disabled yields neutral tone_hint even on frustrated text
        chat = await client.post(
            "/api/v1/chat",
            headers=headers,
            json={"message": "This build is failing and broken!", "conversation_id": vs.json()["conversation_id"]},
        )
        assert chat.status_code == 200
        assert chat.json()["tone_hint"] == "neutral"

        # Memory alias + Consent + Export + Delete
        mem = await client.post(
            "/api/v1/memory",
            headers=headers,
            json={"content": "Prefer Tamil everyday phrasing", "category": "voice"},
        )
        assert mem.status_code == 201

        consent = await client.put(
            "/api/v1/privacy/consent",
            headers=headers,
            json={"purpose": "emotion_adaptation", "granted": False},
        )
        assert consent.status_code == 200
        assert consent.json()["granted"] is False

        exported = await client.post("/api/v1/privacy/export", headers=headers)
        assert exported.status_code == 200
        assert len(exported.json()["turns"]) >= 2
        assert len(exported.json()["memories"]) >= 1

        deleted = await client.post(
            "/api/v1/privacy/delete",
            headers=headers,
            json={"scope": "conversations_and_memory"},
        )
        assert deleted.status_code == 200
        assert deleted.json()["deleted"] is True

        exported_after = await client.post("/api/v1/privacy/export", headers=headers)
        assert exported_after.status_code == 200
        assert exported_after.json()["turns"] == []
        assert exported_after.json()["memories"] == []


async def test_memory_v2_governance_versions_conflicts_research_and_tasks():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        reg1 = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "memv2@mira.ai",
                "password": "StrongPassword123!",
                "full_name": "Memory Tester",
            },
        )
        assert reg1.status_code == 201
        h1 = {"Authorization": f"Bearer {reg1.json()['access_token']}"}

        reg2 = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "other@mira.ai",
                "password": "StrongPassword123!",
                "full_name": "Other User",
            },
        )
        assert reg2.status_code == 201
        h2 = {"Authorization": f"Bearer {reg2.json()['access_token']}"}

        # 1. Conversation capture + Working Context + Outbox + Contradiction Conflict
        c1 = await client.post(
            "/api/v1/chat",
            headers=h1,
            json={"message": "We use PostgreSQL for our MIRA backend database"},
        )
        assert c1.status_code == 200
        conv_id = c1.json()["conversation_id"]

        ctx = await client.get(f"/api/v1/conversations/{conv_id}/context", headers=h1)
        assert ctx.status_code == 200
        assert "PostgreSQL" in ctx.json()["active_entities"]

        # Contradicting choice triggers open MemoryConflict instead of silent overwrite
        c2 = await client.post(
            "/api/v1/chat",
            headers=h1,
            json={
                "message": "Actually I switched to SQLite for local dev storage",
                "conversation_id": conv_id,
            },
        )
        assert c2.status_code == 200

        conflicts = await client.get("/api/v1/memories/conflicts/open", headers=h1)
        assert conflicts.status_code == 200
        open_list = conflicts.json()
        assert len(open_list) >= 1
        conflict_id = open_list[0]["id"]
        cand_id = open_list[0]["candidate"]["id"]

        resolved = await client.post(
            f"/api/v1/memories/conflicts/{conflict_id}/resolve",
            headers=h1,
            json={"resolution": "resolved_use_new", "note": "Local dev uses SQLite"},
        )
        assert resolved.status_code == 200
        assert resolved.json()["resolution_status"] == "resolved_use_new"

        # 2. Versioned correction + Archive + Detail + Cross-user isolation
        corrected = await client.post(
            f"/api/v1/memories/{cand_id}/corrections",
            headers=h1,
            json={"content": "Use SQLite in local dev and PostgreSQL+pgvector in production", "reason": "clarified"},
        )
        assert corrected.status_code == 200
        assert len(corrected.json()["versions"]) >= 2

        # User 2 must never access User 1's memory detail
        forbidden = await client.get(f"/api/v1/memories/{cand_id}", headers=h2)
        assert forbidden.status_code == 404

        archived = await client.post(f"/api/v1/memories/{cand_id}/archive", headers=h1)
        assert archived.status_code == 200
        assert archived.json()["status"] == "archived"

        # 3. Conversation explicit create/append + Task lifecycle + Project State
        conv_new = await client.post(
            "/api/v1/conversations",
            headers=h1,
            json={"title": "Release Planning", "channel": "text"},
        )
        assert conv_new.status_code == 201
        appended = await client.post(
            f"/api/v1/conversations/{conv_new.json()['id']}/messages",
            headers=h1,
            json={"content": "Ship Memory v2"},
        )
        assert appended.status_code == 201

        proj = await client.post(
            "/api/v1/projects",
            headers=h1,
            json={"name": "Memory v2 Rollout", "objectives": "Deploy governed memory"},
        )
        assert proj.status_code == 201
        proj_id = proj.json()["id"]

        task = await client.post(
            "/api/v1/tasks",
            headers=h1,
            json={"title": "Benchmark retrieval", "priority": "high", "project_id": proj_id},
        )
        assert task.status_code == 201
        tid = task.json()["id"]

        patched = await client.patch(
            f"/api/v1/tasks/{tid}",
            headers=h1,
            json={"status": "in_progress"},
        )
        assert patched.status_code == 200
        assert patched.json()["status"] == "in_progress"

        done_task = await client.patch(
            f"/api/v1/tasks/{tid}",
            headers=h1,
            json={"status": "completed", "completion_evidence": "All evals passed"},
        )
        assert done_task.status_code == 200
        assert done_task.json()["completion_evidence"] == "All evals passed"

        pstate = await client.get(f"/api/v1/projects/{proj_id}/state", headers=h1)
        assert pstate.status_code == 200
        assert pstate.json()["completed_tasks_count"] == 1

        # 4. Research job with trust tier classification & Appendix A /export
        rjob = await client.post(
            "/api/v1/research/jobs",
            headers=h1,
            json={
                "topic": "pgvector",
                "question": "How does pgvector index vectors?",
                "supplied_sources": [
                    {
                        "title": "pgvector official repo",
                        "href": "https://github.com/pgvector/pgvector",
                        "body": "pgvector supports exact and HNSW/IVFFlat approximate nearest-neighbor search in PostgreSQL.",
                    }
                ],
            },
        )
        assert rjob.status_code == 201
        assert rjob.json()["sources"][0]["trust_tier"] == "A"
        assert rjob.json()["claims"][0]["verification_status"] == "verified"

        exp = await client.post("/api/v1/export", headers=h1)
        assert exp.status_code == 200
        assert len(exp.json()["memories"]) >= 1


async def test_productivity_v1_scopes_planner_focus_and_mcp():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "prod@mira.ai",
                "password": "StrongPassword123!",
                "full_name": "Productivity Tester",
            },
        )
        assert reg.status_code == 201
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        # 1. Multi-item capture & scope classification + clarification
        cap = await client.post(
            "/api/v1/captures",
            headers=headers,
            json={
                "raw_text": "Tomorrow finish the client report, call the clinic, and buy groceries. Groceries are personal."
            },
        )
        assert cap.status_code == 201
        cap_data = cap.json()
        assert len(cap_data["created_tasks"]) == 3
        assert len(cap_data["clarifications"]) == 1

        clinic_task = next(
            t for t in cap_data["created_tasks"] if "clinic" in t["title"].lower()
        )
        assert clinic_task["scope"] == "UNCLASSIFIED"

        # 2. Scope change ("Make it personal") with audit trail
        re_scoped = await client.post(
            f"/api/v1/tasks/{clinic_task['id']}/scope",
            headers=headers,
            json={"scope": "PERSONAL", "reason": "make it personal"},
        )
        assert re_scoped.status_code == 200
        assert re_scoped.json()["scope"] == "PERSONAL"

        # 3. Notes isolation + Note -> Tasks conversion
        n_pers = await client.post(
            "/api/v1/notes",
            headers=headers,
            json={"body": "Home shopping reminder\nPick up vegetables", "scope": "PERSONAL"},
        )
        assert n_pers.status_code == 201
        n_work = await client.post(
            "/api/v1/notes",
            headers=headers,
            json={"body": "Client architecture review notes", "scope": "WORK"},
        )
        assert n_work.status_code == 201

        work_notes = await client.get("/api/v1/notes", params={"scope": "WORK"}, headers=headers)
        assert work_notes.status_code == 200
        assert all(n["scope"] == "WORK" for n in work_notes.json())

        converted = await client.post(
            f"/api/v1/notes/{n_pers.json()['id']}/to-tasks",
            headers=headers,
        )
        assert converted.status_code == 200
        assert len(converted.json()) == 2
        assert all(t["scope"] == "PERSONAL" for t in converted.json())

        # 4. Constraint-based daily planner + locked block + focus timer + daily report
        plan = await client.post(
            "/api/v1/plans/generate",
            headers=headers,
            json={"work_start_hour": 9, "work_end_hour": 18},
        )
        assert plan.status_code == 200
        pdata = plan.json()
        assert len(pdata["blocks"]) >= 2

        lock_blk = await client.post(
            f"/api/v1/plans/blocks/{pdata['blocks'][0]['id']}/lock",
            headers=headers,
            json={"locked": True},
        )
        assert lock_blk.status_code == 200
        assert lock_blk.json()["locked"] is True

        acc = await client.post(f"/api/v1/plans/{pdata['id']}/accept", headers=headers)
        assert acc.status_code == 200
        assert acc.json()["state"] == "accepted"

        f_start = await client.post(
            "/api/v1/focus/start",
            headers=headers,
            json={"title": "Work focus", "scope": "WORK"},
        )
        assert f_start.status_code == 201
        f_stop = await client.post(f"/api/v1/focus/{f_start.json()['id']}/stop", headers=headers)
        assert f_stop.status_code == 200
        assert f_stop.json()["status"] == "stopped"

        report_work = await client.get(
            "/api/v1/reports/daily", params={"scope": "WORK"}, headers=headers
        )
        assert report_work.status_code == 200
        assert not any(
            "groceries" in title.lower() for title in report_work.json()["open_titles"]
        )

        # 5. Free personal Gmail + MCP Hub tools
        gconn = await client.post(
            "/api/v1/integrations/google/connect-local",
            headers=headers,
            json={"account_email": "rakesh.personal@gmail.com"},
        )
        assert gconn.status_code == 200
        assert gconn.json()["account_email"] == "rakesh.personal@gmail.com"

        tools = await client.get("/api/v1/integrations/mcp/tools", headers=headers)
        assert tools.status_code == 200
        assert len(tools.json()) >= 10

        mcp_res = await client.post(
            "/api/v1/integrations/mcp/call",
            headers=headers,
            json={"tool_name": "gmail_inbox_digest", "arguments": {"max_results": 3}},
        )
        assert mcp_res.status_code == 200
        assert mcp_res.json()["result"]["account_email"] == "rakesh.personal@gmail.com"

        # 6. Configured ego lite browser detection & MCP browser_action registration
        bstat = await client.get("/api/v1/automation/browser/status")
        assert bstat.status_code == 200
        assert bstat.json()["configured_engine"] == "ego_lite"
        assert any(t["name"] == "browser_action" for t in tools.json())


async def test_career_intelligence_resumes_jd_tailor_and_rubric():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "career@mira.ai",
                "password": "Password123!",
                "full_name": "Career Candidate",
            },
        )
        assert reg.status_code == 201
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        # 1. Resume text ingest + diagnostic audit (disclaimer + unsupported skill check)
        rv_res = await client.post(
            "/api/v1/career/resumes/import-text",
            headers=headers,
            json={
                "filename": "candidate_cv.txt",
                "title": "Baseline DE Resume",
                "raw_text": (
                    "Senior Data Engineer\n"
                    "Skills\nPython, SQL, Databricks, Kubernetes\n"
                    "Experience\nWorked on Python and SQL ETL jobs on Databricks.\n"
                ),
            },
        )
        assert rv_res.status_code == 201
        rv_data = rv_res.json()
        rv_id = rv_data["resume_version"]["id"]
        assert "not a verified vendor ATS score" in rv_data["audit"]["disclaimer"]
        assert "kubernetes" in rv_data["audit"]["unsupported_keywords"]

        prof = await client.get("/api/v1/candidates/me/profile", headers=headers)
        assert prof.status_code == 200
        patched = await client.patch(
            "/api/v1/candidates/me/profile",
            headers=headers,
            json={"target_roles": ["Senior Data Engineer", "Analytics Engineer"]},
        )
        assert patched.status_code == 200
        assert "Senior Data Engineer" in patched.json()["target_roles_json"]

        # 2. Target JD + Requirement-to-Evidence Match + Truthful Tailoring + DOCX export
        jd_res = await client.post(
            "/api/v1/career/job-descriptions",
            headers=headers,
            json={
                "company": "Databricks Co",
                "role": "Senior Data Engineer",
                "seniority": "senior",
                "raw_text": (
                    "Requirements: Strong Python, SQL window functions, Databricks pipelines, Airflow.\n"
                    "Preferred: Spark performance tuning."
                ),
            },
        )
        assert jd_res.status_code == 201
        jd_id = jd_res.json()["id"]

        match_res = await client.post(
            "/api/v1/career/matches",
            headers=headers,
            json={"resume_version_id": rv_id, "jd_id": jd_id},
        )
        assert match_res.status_code == 201
        assert "airflow" in match_res.json()["gaps_summary"].lower()

        changes_res = await client.post(
            f"/api/v1/career/resumes/{rv_id}/tailor",
            headers=headers,
            json={"jd_id": jd_id},
        )
        assert changes_res.status_code == 200
        changes = changes_res.json()
        assert len(changes) >= 1
        # Anti-fabrication: missing skill 'airflow' or 'spark' must never be injected into summary/bullet edits
        for ch in changes:
            assert "airflow" not in ch["proposed_text"].lower()
            assert "99%" not in ch["proposed_text"].lower()

        decided = await client.post(
            f"/api/v1/career/changes/{changes[0]['id']}/decide",
            headers=headers,
            json={"approved": True},
        )
        assert decided.status_code == 200
        assert decided.json()["status"] == "approved"

        docx_res = await client.get(
            f"/api/v1/career/resumes/{rv_id}/export-docx",
            headers=headers,
        )
        assert docx_res.status_code == 200
        assert docx_res.content[:2] == b"PK"

        # 3. Source-backed Company Prep with provenance labels
        prep = await client.post(
            "/api/v1/career/company-prep",
            headers=headers,
            json={
                "company": "Databricks",
                "role": "Data Engineer",
                "jd_text": "SQL window functions and Delta Lake optimization",
                "supplied_sources": [
                    {
                        "title": "Candidate Interview Note",
                        "uri": "https://stackoverflow.com/questions/databricks-sql",
                        "body": "Focuses heavily on SQL deduplication, Delta Lake MERGE, and incremental batching.",
                    }
                ],
            },
        )
        assert prep.status_code == 200
        origins = {q["origin"] for q in prep.json()["questions"]}
        assert "reported" in origins
        assert "role_inferred" in origins

        # 4. Adaptive Mock Interview + SQL tie-breaker follow-up + 7-Day Report + Skill Progress
        iv_start = await client.post(
            "/api/v1/interviews",
            headers=headers,
            json={
                "topic": "SQL Window Functions",
                "difficulty": "intermediate",
                "num_questions": 2,
                "mode": "strict",
                "experience_years": 4,
            },
        )
        assert iv_start.status_code == 201
        iv_id = iv_start.json()["id"]
        first_q_id = iv_start.json()["questions"][0]["id"]

        iv_ans = await client.post(
            f"/api/v1/interviews/{iv_id}/answer",
            headers=headers,
            json={
                "question_id": first_q_id,
                "answer": "I would just use GROUP BY customer_id and MAX(updated_at).",
            },
        )
        assert iv_ans.status_code == 200
        qs = iv_ans.json()["questions"]
        assert any(q["is_follow_up"] for q in qs)
        answered = [q for q in qs if q["answer"] is not None]
        assert answered[0]["answer"]["dimension_scores_json"] != "{}"

        rep = await client.get(f"/api/v1/interviews/{iv_id}/report", headers=headers)
        assert rep.status_code == 200
        assert len(rep.json()["practice_plan"]) == 7

        prog = await client.get("/api/v1/progress/skills", headers=headers)
        assert prog.status_code == 200
        assert prog.json()["total_sessions"] >= 1

        # 5. Binary PDF (native + low-text OCR fallback) & DOCX upload ingestion
        pdf_doc = pymupdf.open()
        page = pdf_doc.new_page()
        page.insert_text(
            (72, 72),
            "Data Engineer\nSummary\nBuilt SQL pipelines.\nSkills\nPython, SQL, Databricks\nExperience\nBuilt Python ETL jobs.\nProjects\nDelta pipeline on Databricks",
        )
        pdf_bytes = pdf_doc.tobytes()
        pdf_doc.close()

        up_pdf = await client.post(
            "/api/v1/career/resumes/upload",
            headers=headers,
            files={"file": ("native_resume.pdf", pdf_bytes, "application/pdf")},
        )
        assert up_pdf.status_code == 201
        assert up_pdf.json()["audit"]["quality"]["parser"] == "pymupdf_native"
        assert up_pdf.json()["audit"]["quality"]["quality"] == "high"

        scan_doc = pymupdf.open()
        scan_doc.new_page()  # blank/image-like page with <40 chars selectable text
        scan_bytes = scan_doc.tobytes()
        scan_doc.close()

        up_scan = await client.post(
            "/api/v1/career/resumes/upload",
            headers=headers,
            files={"file": ("scanned_cv.pdf", scan_bytes, "application/pdf")},
        )
        assert up_scan.status_code == 201
        assert up_scan.json()["audit"]["quality"]["quality"] == "needs_ocr_fallback"
        assert 1 in up_scan.json()["audit"]["quality"]["ocr_needed_pages"]

        d_doc = docx.Document()
        d_doc.add_paragraph("Analytics Engineer")
        d_doc.add_paragraph("Summary\nBuilt Python and SQL warehouse models.")
        tbl = d_doc.add_table(rows=1, cols=2)
        tbl.cell(0, 0).text = "Python"
        tbl.cell(0, 1).text = "SQL"
        d_buf = BytesIO()
        d_doc.save(d_buf)

        up_docx = await client.post(
            "/api/v1/career/resumes/upload",
            headers=headers,
            files={
                "file": (
                    "structured_cv.docx",
                    d_buf.getvalue(),
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
        assert up_docx.status_code == 201
        assert up_docx.json()["audit"]["quality"]["parser"] == "python_docx"

        # 6. Privacy wipe scope='all' clears Career records cleanly
        wipe = await client.post(
            "/api/v1/privacy/delete",
            headers=headers,
            json={"scope": "all"},
        )
        assert wipe.status_code == 200
        res_after = await client.get("/api/v1/career/resumes", headers=headers)
        assert res_after.status_code == 200
        assert res_after.json() == []


async def test_reminders_clock_parsing_deletion_and_readonly_diagnostics():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "rem_diag@mira.ai",
                "password": "Password123!",
                "full_name": "Reminder User",
            },
        )
        assert reg.status_code == 201
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        # 1. Schedule immediate reminder (in_minutes=0) -> appears immediately in /reminders/due
        r_now = await client.post(
            "/api/v1/reminders",
            headers=headers,
            json={"title": "Teams call 3:00 p.m.", "in_minutes": 0},
        )
        assert r_now.status_code == 201
        rid_now = r_now.json()["id"]

        due_res = await client.get("/api/v1/reminders/due", headers=headers)
        assert due_res.status_code == 200
        due_items = due_res.json()
        assert any(d["id"] == rid_now and d["status"] == "triggered" for d in due_items)

        # 2. Schedule clock time via chat ("remind me Teams sync at 3:00 p.m.")
        c_rem = await client.post(
            "/api/v1/chat",
            headers=headers,
            json={"message": "Remind me Teams sync at 3:00 p.m."},
        )
        assert c_rem.status_code == 200
        assert "Teams sync at 3:00 p.m." in c_rem.json()["reply"]

        # 3. Complete + Delete removes stale reminders cleanly
        comp = await client.post(f"/api/v1/reminders/{rid_now}/complete", headers=headers)
        assert comp.status_code == 200
        assert comp.json()["status"] == "completed"

        active_after = await client.get(
            "/api/v1/reminders", params={"active_only": "true"}, headers=headers
        )
        assert not any(r["id"] == rid_now for r in active_after.json())

        rem_to_del = active_after.json()[0]["id"]
        deleted = await client.delete(f"/api/v1/reminders/{rem_to_del}", headers=headers)
        assert deleted.status_code == 200
        assert deleted.json()["deleted"] is True

        # 4. Strictly Read-Only Codebase & Runtime Diagnostics
        diag = await client.post(
            "/api/v1/diagnostics/inspect",
            headers=headers,
            json={"issue": "why didn't my 3:00 pm reminder notify me"},
        )
        assert diag.status_code == 200
        ddata = diag.json()
        assert ddata["read_only"] is True
        assert ddata["can_modify_code"] is False
        assert "backend/app/modules/reminders/service.py" in ddata["suspect_files"]

        # Verify blocked secret files cannot be read via diagnostics/read
        env_read = await client.post(
            "/api/v1/diagnostics/read",
            headers=headers,
            json={"path": ".env", "start_line": 1, "end_line": 20},
        )
        assert env_read.status_code == 200
        assert env_read.json()["found"] is False

        # Verify chat-based read-only diagnostics works
        chat_diag = await client.post(
            "/api/v1/chat",
            headers=headers,
            json={"message": "Check source code why my reminder failed"},
        )
        assert chat_diag.status_code == 200
        assert "read-only code check complete" in chat_diag.json()["reply"].lower()


@pytest.mark.asyncio
async def test_learning_module_v1_aws_roadmap_context_labs_memory_and_companion():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "learner_v1@mira.ai",
                "password": "Password123!",
                "full_name": "Cloud Learner",
            },
        )
        assert reg.status_code == 201
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        # 1. Configure learner work-context profile
        prof_put = await client.put(
            "/api/v1/learning/profile",
            headers=headers,
            json={
                "role": "Data Engineer",
                "experience_years": 3,
                "primary_tools": ["Databricks", "PySpark", "FastAPI"],
                "daily_study_minutes": 45,
                "cost_preference": "free_first",
                "quiet_hours": "22:00-07:00",
            },
        )
        assert prof_put.status_code == 200
        assert prof_put.json()["role"] == "Data Engineer"

        # 2. Create Amazon Cloud (AWS) personalized goal & discover docs/labs/certs/workshops/events
        goal_resp = await client.post(
            "/api/v1/learning/goals",
            headers=headers,
            json={
                "topic": "Amazon Cloud (AWS)",
                "target_days": 30,
                "target_outcome": "practical_skill",
                "current_level": "beginner",
                "daily_minutes": 45,
                "cost_preference": "free_first",
                "include_live_search": False,
            },
        )
        assert goal_resp.status_code == 201
        goal = goal_resp.json()
        goal_id = goal["id"]
        assert goal["next_step"]
        res_types = {r["resource_type"] for r in goal["resources"]}
        assert {"doc", "lab", "certification", "workshop", "event"}.issubset(res_types)

        # 3. Approve roadmap
        app_resp = await client.post(
            f"/api/v1/learning/goals/{goal_id}/approve",
            headers=headers,
            json={"approved": True},
        )
        assert app_resp.status_code == 200
        assert app_resp.json()["roadmap_approved"] is True

        # 4. Work-context topic explanation anchored to user role & Databricks stack
        exp_resp = await client.post(
            f"/api/v1/learning/goals/{goal_id}/explain",
            headers=headers,
            json={"concept": "IAM Roles & S3", "depth": "intermediate"},
        )
        assert exp_resp.status_code == 200
        exp = exp_resp.json()
        assert exp["grounded_user_context"]["role"] == "Data Engineer"
        assert "Databricks" in exp["why_it_matters_in_your_work"]
        assert exp["daily_use_case_example"]

        # 5. Guided hands-on lab with explicit AWS cloud cost & cleanup guardrail
        lab_resp = await client.post(
            f"/api/v1/learning/goals/{goal_id}/lab",
            headers=headers,
            json={"focus_topic": "Scoped S3 + IAM Lab"},
        )
        assert lab_resp.status_code == 200
        lab = lab_resp.json()
        assert "COST NOTICE" in lab["cloud_cost_and_cleanup"]

        # 6. Save checkpoint -> persists Memory v2 entry + advances skill mastery + schedules friendly reminder
        cp_resp = await client.post(
            f"/api/v1/learning/goals/{goal_id}/checkpoint",
            headers=headers,
            json={
                "note": "Finished IAM Roles & S3 Bucket Policy Lab",
                "milestone_step": "IAM Roles & S3 Bucket Policy Lab",
                "evidence_type": "lab",
                "minutes_spent": 45,
                "progress_delta": 25,
                "next_step": "Step 2: S3 Event Triggers with Lambda",
                "schedule_friendly_reminder": True,
            },
        )
        assert cp_resp.status_code == 200
        cp = cp_resp.json()
        assert cp["progress_percent"] == 25
        assert cp["last_completed_step"] == "IAM Roles & S3 Bucket Policy Lab"
        assert cp["next_step"] == "Step 2: S3 Event Triggers with Lambda"
        assert cp["skill_states"][0]["mastery_state"] in {"practising", "demonstrated"}

        mem_search = await client.get(
            "/api/v1/memories/search",
            params={"q": "IAM Roles"},
            headers=headers,
        )
        assert mem_search.status_code == 200
        assert any("Learning checkpoint" in m["content"] for m in mem_search.json())

        # 7. Companion calendar-aware brief & friendly resumption prompt
        comp_resp = await client.get("/api/v1/learning/companion", headers=headers)
        assert comp_resp.status_code == 200
        comp = comp_resp.json()
        assert "Hey!" in comp["friendly_greeting"]
        assert "IAM Roles" in comp["friendly_greeting"]
        assert len(comp["daily_recommendations"]) >= 1
        assert len(comp["upcoming_learning_reminders"]) >= 1

        # 8. Deterministic chat trigger for learning check-in
        chat_comp = await client.post(
            "/api/v1/chat",
            headers=headers,
            json={"message": "Where did we stop learning?"},
        )
        assert chat_comp.status_code == 200
        assert "IAM Roles" in chat_comp.json()["reply"]


@pytest.mark.asyncio
async def test_ai_delivery_copilot_github_assignments_docs_and_guardrails():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "delivery_copilot@mira.ai",
                "password": "Password123!",
                "full_name": "Delivery Lead",
            },
        )
        assert reg.status_code == 201
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        # 1. Create structured delivery project
        proj_resp = await client.post(
            "/api/v1/projects",
            headers=headers,
            json={
                "name": "E-commerce Checkout Revamp",
                "description": "Reduce checkout abandonment by 15%",
                "sprint_name": "Sprint 24",
                "deadline": "2027-02-15",
                "github_repo": "org/checkout-api",
            },
        )
        assert proj_resp.status_code == 201
        pid = proj_resp.json()["id"]

        # 2. Seed/list team and create ticket PAY-123
        team_resp = await client.get("/api/v1/projects/team", headers=headers)
        assert team_resp.status_code == 200
        assert len(team_resp.json()) >= 3

        t_resp = await client.post(
            "/api/v1/tasks",
            headers=headers,
            json={
                "title": "Implement refund API",
                "priority": "high",
                "project_id": pid,
                "scope": "WORK",
                "ticket_key": "PAY-123",
                "task_type": "story",
                "required_skills": ["Node.js", "PostgreSQL", "Payments"],
                "estimated_minutes": 480,
            },
        )
        assert t_resp.status_code == 201
        tid = t_resp.json()["id"]

        # 3. Human-in-the-loop assignment recommendation -> pending until approved
        rec_resp = await client.post(
            f"/api/v1/projects/{pid}/tasks/{tid}/recommend-assignee",
            headers=headers,
        )
        assert rec_resp.status_code == 200
        rec = rec_resp.json()
        assert rec["status"] == "pending"
        assert "Rohan" in rec["recommended_assignee"]

        dec_resp = await client.post(
            f"/api/v1/projects/recommendations/{rec['id']}/decide",
            headers=headers,
            json={"approved": True},
        )
        assert dec_resp.status_code == 200
        assert dec_resp.json()["status"] == "approved"

        # 4. GitHub branch creation -> In Progress; PR merge -> Ready for QA (NOT auto-closed!)
        ev_branch = await client.post(
            f"/api/v1/projects/{pid}/github/events",
            headers=headers,
            json={
                "event_type": "create_branch",
                "branch_name": "feature/payment-refund-123",
                "title": "Start refund API branch",
            },
        )
        assert ev_branch.status_code == 200
        assert ev_branch.json()["linked_ticket_key"] == "PAY-123"

        ev_merge = await client.post(
            f"/api/v1/projects/{pid}/github/events",
            headers=headers,
            json={
                "event_type": "pull_request.closed",
                "branch_name": "feature/payment-refund-123",
                "pr_number": 123,
                "title": "Merge refund API PR",
                "merged": True,
                "ci_status": "passing",
            },
        )
        assert ev_merge.status_code == 200

        intel_resp = await client.get(f"/api/v1/projects/{pid}/intelligence", headers=headers)
        assert intel_resp.status_code == 200
        intel = intel_resp.json()
        pay_task = next(t for t in intel["tasks"] if t["id"] == tid)
        assert pay_task["status"] == "ready_for_qa"
        assert pay_task["assignee_name"] == rec["recommended_assignee"]
        assert "commit count" in intel["metrics"]["metrics_policy"].lower()

        # 5. Audience-aware update separating Facts vs AI Suggestions
        exec_resp = await client.post(
            f"/api/v1/projects/{pid}/status-update",
            headers=headers,
            json={"audience": "executive"},
        )
        assert exec_resp.status_code == 200
        exec_data = exec_resp.json()
        assert len(exec_data["verified_facts"]) >= 2
        assert len(exec_data["ai_suggestions"]) >= 1

        # 6. Tech doc generation + Code Assist (read-only + secret hygiene)
        doc_resp = await client.post(
            f"/api/v1/projects/{pid}/docs/generate",
            headers=headers,
            json={"doc_type": "api_docs", "focus_query": "projects"},
        )
        assert doc_resp.status_code == 200
        assert doc_resp.json()["secrets_redacted"] is True
        assert len(doc_resp.json()["citations"]) >= 1

        assist_resp = await client.post(
            f"/api/v1/projects/{pid}/code-assist",
            headers=headers,
            json={
                "mode": "debug",
                "prompt": "This checkout API sometimes returns a 500 error when the user refreshes during payment.",
            },
        )
        assert assist_resp.status_code == 200
        assert assist_resp.json()["read_only"] is True
        assert "idempotency" in assist_resp.json()["analysis"].lower()
        assert "409" in assist_resp.json()["analysis"]

        # 7. Delivery Copilot Q&A + Chat fallback + Audit Log
        ask_resp = await client.post(
            f"/api/v1/projects/{pid}/ask",
            headers=headers,
            json={"question": "Who has capacity?"},
        )
        assert ask_resp.status_code == 200
        assert "Rohan" in ask_resp.json()["answer"]

        audit_resp = await client.get(f"/api/v1/projects/{pid}/audit", headers=headers)
        assert audit_resp.status_code == 200
        assert len(audit_resp.json()) >= 4

        chat_copilot = await client.post(
            "/api/v1/chat",
            headers=headers,
            json={"message": "Give me the sprint summary for this project"},
        )
        assert chat_copilot.status_code == 200
        assert "verified facts" in chat_copilot.json()["reply"].lower()


@pytest.mark.asyncio
async def test_smart_automation_supervised_browser_security_and_approvals():
    from app.modules.automation.policy import validate_destination_url

    # 1. SSRF, loopback, private IP, cloud metadata & blocked scheme denial checks
    for bad_url in (
        "file:///etc/passwd",
        "javascript:alert(1)",
        "http://127.0.0.1:8000/admin",
        "https://localhost/secret",
        "https://169.254.169.254/latest/meta-data/",
        "https://10.0.0.5/internal",
        "https://192.168.1.1/",
    ):
        ok, _, _ = validate_destination_url(bad_url, allowed_domains=["supplier-a.example"])
        assert ok is False

    # Unapproved domain blocked even over valid HTTPS
    ok_unapproved, _, _ = validate_destination_url(
        "https://evil-unapproved.example/login", allowed_domains=["supplier-a.example"]
    )
    assert ok_unapproved is False

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "auto_supervisor@mira.ai",
                "password": "Password123!",
                "full_name": "Rahul Sharma",
            },
        )
        assert reg.status_code == 201
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        # 2. Grant domain permission allowlist & confirm R4 prohibited operation denial
        perm_resp = await client.put(
            "/api/v1/automation/permissions/domains",
            headers=headers,
            json={"domain": "supplier-a.example", "permission_level": "supervised"},
        )
        assert perm_resp.status_code == 200

        bad_task = await client.post(
            "/api/v1/automation/tasks",
            headers=headers,
            json={
                "title": "Bypass MFA and pay invoice",
                "instruction": "Enter password and bypass captcha and pay vendor",
                "mode": "supervised",
                "domains": ["supplier-a.example"],
            },
        )
        assert bad_task.status_code == 201
        bad_plan = await client.post(
            f"/api/v1/automation/tasks/{bad_task.json()['id']}/plan", headers=headers
        )
        assert bad_plan.status_code == 200
        assert bad_plan.json()["policy_result"] == "deny"

        # Trying to start a policy-denied run fails closed (400)
        bad_run = await client.post(
            f"/api/v1/automation/tasks/{bad_task.json()['id']}/runs",
            headers=headers,
            json={},
        )
        assert bad_run.status_code == 400

        # 3. Supervised Supplier Quote Collection: runs R0/R1, pauses at R2 before submit
        good_task = await client.post(
            "/api/v1/automation/tasks",
            headers=headers,
            json={
                "title": "Collect supplier laptop stand quote",
                "instruction": "Extract product quote and prepare quote form and submit",
                "mode": "supervised",
                "domains": ["supplier-a.example"],
                "output_schema": "supplier_quote_v1",
            },
        )
        assert good_task.status_code == 201
        tid = good_task.json()["id"]

        plan_resp = await client.post(f"/api/v1/automation/tasks/{tid}/plan", headers=headers)
        assert plan_resp.status_code == 200
        assert plan_resp.json()["policy_result"] == "allow"
        assert "external_form_submit" in plan_resp.json()["plan"]["approval_points"]

        run_resp = await client.post(
            f"/api/v1/automation/tasks/{tid}/runs",
            headers=headers,
            json={"idempotency_key": "supplier-quote-test-1"},
        )
        assert run_resp.status_code == 200
        run = run_resp.json()
        assert run["status"] == "awaiting_approval"
        assert len(run["extracted_data"]) == 1
        assert len(run["artifacts"]) == 1
        appr = run["approvals"][0]
        assert appr["decision"] == "pending"
        assert appr["action_fingerprint"].startswith("sha256:")
        # Email field must be masked in approval preview
        email_field = next(f for f in appr["fields"] if f["label"] == "Email")
        assert "***@" in email_field["value"]

        # 4. Tampered fingerprint must be rejected (400)
        tamper_resp = await client.post(
            f"/api/v1/automation/approvals/{appr['approval_id']}/decision",
            headers=headers,
            json={
                "decision": "approve",
                "action_fingerprint": "sha256:tampered",
            },
        )
        assert tamper_resp.status_code == 400

        # 5. Exact SHA-256 fingerprint approval executes and consumes approval (single-use)
        approve_resp = await client.post(
            f"/api/v1/automation/approvals/{appr['approval_id']}/decision",
            headers=headers,
            json={
                "decision": "approve",
                "action_fingerprint": appr["action_fingerprint"],
                "comment": "Verified supplier quote fields",
            },
        )
        assert approve_resp.status_code == 200
        done_run = approve_resp.json()
        assert done_run["status"] == "succeeded"
        assert done_run["approvals"][0]["decision"] == "consumed"

        # Reusing consumed approval must fail (400)
        replay_resp = await client.post(
            f"/api/v1/automation/approvals/{appr['approval_id']}/decision",
            headers=headers,
            json={
                "decision": "approve",
                "action_fingerprint": appr["action_fingerprint"],
            },
        )
        assert replay_resp.status_code == 400

        # 6. Templates & Redacted Security Audit Trail
        tpl_resp = await client.get("/api/v1/automation/templates", headers=headers)
        assert tpl_resp.status_code == 200
        assert any(t["name"] == "supplier_price_monitor" for t in tpl_resp.json())

        audit_resp = await client.get("/api/v1/automation/audit", headers=headers)
        assert audit_resp.status_code == 200
        assert len(audit_resp.json()) >= 4
        assert all(ev["redaction_applied"] is True for ev in audit_resp.json())

        # 7. NL browser / YouTube command routing ("check the new video of ansh lamba in youtube")
        from app.modules.automation.policy import classify_action_risk
        from app.modules.automation.service import _resolve_browse_url, browser_manager
        from app.orchestrator.orchestrator import MiraOrchestrator

        assert classify_action_risk("browse_and_fetch") == ("R0", "allow", False)
        yt_url, yt_site, yt_is_search = _resolve_browse_url("youtube", "ansh lamba", None)
        assert yt_site == "youtube" and yt_is_search is True and "youtube.com/results?search_query=ansh+lamba" in yt_url

        # Universal arbitrary websites (non-hardcoded domains/brands) + internal-noun guard
        arb_url, arb_site, arb_is_search = _resolve_browse_url("coursera", "aws", None)
        assert arb_site == "coursera" and arb_url == "https://www.coursera.com" and arb_is_search is False
        hf_url, hf_site, _ = _resolve_browse_url("huggingface.co", "whisper", None)
        assert hf_site == "huggingface.co" and hf_url == "https://huggingface.co"

        flip = MiraOrchestrator._parse_browser_command("open flipkart and search iPhone 16")
        assert flip is not None and flip["site"] == "flipkart" and flip["query"] == "iPhone 16"
        coursera = MiraOrchestrator._parse_browser_command("open coursera and find aws courses")
        assert coursera is not None and coursera["site"] == "coursera" and "aws courses" in coursera["query"]
        hf = MiraOrchestrator._parse_browser_command("check whisper models on huggingface.co")
        assert hf is not None and hf["site"] == "huggingface.co" and "whisper models" in hf["query"]
        assert MiraOrchestrator._parse_browser_command("Check my pending tasks") is None
        assert MiraOrchestrator._parse_browser_command("Check source code why reminder failed") is None

        parsed = MiraOrchestrator._parse_browser_command(
            "can u check the new video of ansh lamba in youtube"
        )
        assert parsed is not None
        assert parsed["action"] == "browse_and_fetch"
        assert parsed["site"] == "youtube"
        assert parsed["query"] == "ansh lamba"
        assert parsed["sort_latest"] is True
        assert parsed["new_tab"] is True

        orig_exec = browser_manager.execute

        async def _fake_exec(action_name: str, target_url_arg: str | None, params_arg: dict):
            assert action_name == "browse_and_fetch"
            assert params_arg.get("site") == "youtube"
            assert params_arg.get("query") == "ansh lamba"
            assert params_arg.get("new_tab") is True
            return "Opened in ego_lite new tab (https://www.youtube.com/@AnshLamba/videos). Recent videos: 1) Databricks Lakehouse Deep Dive (2 hours ago)"

        browser_manager.execute = _fake_exec  # type: ignore[method-assign]
        try:
            chat_yt = await client.post(
                "/api/v1/chat",
                headers=headers,
                json={"message": "can u check the new video of ansh lamba in youtube"},
            )
            assert chat_yt.status_code == 200
            body = chat_yt.json()
            assert body["tool_calls"][0]["name"] == "browser_control"
            assert "Databricks Lakehouse Deep Dive" in body["reply"]
        finally:
            browser_manager.execute = orig_exec  # type: ignore[method-assign]


@pytest.mark.asyncio
async def test_scheduling_reminder_spec_rrule_snooze_suppress_followups_and_approvals():
    from datetime import UTC, datetime

    from app.modules.reminders.copilot import add_business_days, expand_rrule_next_utc

    # Unit checks: RFC 5545 RRULE local-wall-clock preservation + business-day holiday skip
    mon_utc = datetime(2026, 12, 7, 13, 30, tzinfo=UTC)  # 19:00 IST Monday
    wed_utc = expand_rrule_next_utc(
        mon_utc, rrule="FREQ=WEEKLY;BYDAY=MO,WE,FR", tz_iana="Asia/Kolkata"
    )
    assert wed_utc.weekday() == 2  # Wednesday
    # Friday 2026-12-11 + 2 business days with Monday holiday -> skips Sat/Sun and Mon 2026-12-14 -> Wed 2026-12-16
    fri_utc = datetime(2026, 12, 11, 5, 0, tzinfo=UTC)
    biz_due = add_business_days(
        fri_utc, 2, weekends_available=False, holidays=["2026-12-14"], tz_iana="Asia/Kolkata"
    )
    assert biz_due.date().isoformat() == "2026-12-16"

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "sched_spec@mira.ai",
                "password": "Password123!",
                "full_name": "Schedule User",
            },
        )
        assert reg.status_code == 201
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        # 1. NL Interpret without side effects
        interp = await client.post(
            "/api/v1/assistant/interpret",
            headers=headers,
            json={
                "message": "Remind me to practice DSA every Monday, Wednesday and Friday at 7 PM",
                "timezone": "Asia/Kolkata",
            },
        )
        assert interp.status_code == 200
        idata = interp.json()
        assert idata["intent"] == "create_recurring_reminder"
        assert idata["action"]["rrule"] == "FREQ=WEEKLY;BYDAY=MO,WE,FR"
        assert idata["action"]["timezone"] == "Asia/Kolkata"

        # 2. Task-linked reminder auto-suppressed when linked task is completed before dispatch
        t_resp = await client.post(
            "/api/v1/tasks",
            headers=headers,
            json={"title": "Send Q4 Deck", "priority": "high", "scope": "WORK"},
        )
        assert t_resp.status_code == 201
        tid = t_resp.json()["id"]

        r_sup = await client.post(
            "/api/v1/reminders",
            headers=headers,
            json={
                "title": "Follow up on Q4 Deck",
                "in_minutes": 0,
                "related_task_id": tid,
                "priority": "high",
            },
        )
        assert r_sup.status_code == 201
        await client.post(f"/api/v1/tasks/{tid}/complete", headers=headers)

        due_check = await client.get("/api/v1/reminders/due", headers=headers)
        assert due_check.status_code == 200
        assert not any(r["id"] == r_sup.json()["id"] for r in due_check.json())

        all_rems = await client.get("/api/v1/reminders", headers=headers)
        sup_row = next(r for r in all_rems.json() if r["id"] == r_sup.json()["id"])
        assert sup_row["status"] == "suppressed"

        # 3. Immediate due reminder -> idempotent deliveries + snooze
        r_due = await client.post(
            "/api/v1/reminders",
            headers=headers,
            json={"title": "Architecture Review", "in_minutes": 0, "escalation_enabled": True},
        )
        assert r_due.status_code == 201
        rid = r_due.json()["id"]

        await client.get("/api/v1/reminders/due", headers=headers)
        await client.get("/api/v1/reminders/due", headers=headers)
        met1 = await client.get("/api/v1/scheduling/metrics", headers=headers)
        assert met1.json()["metrics"]["deliveries_logged"] == 2  # IN_APP + PUSH, no duplicates

        snoozed = await client.post(
            f"/api/v1/reminders/{rid}/snooze",
            headers=headers,
            json={"snooze_minutes": 30},
        )
        assert snoozed.status_code == 200
        assert snoozed.json()["status"] == "scheduled"

        # 4. Follow-up OOO auto-reply detection -> draft approval -> hash verification
        fu = await client.post(
            "/api/v1/followups",
            headers=headers,
            json={
                "title": "Client Demo Confirm",
                "recipient": "client@example.com",
                "wait_business_days": 2,
            },
        )
        assert fu.status_code == 201
        fuid = fu.json()["id"]

        ooo_eval = await client.post(
            f"/api/v1/followups/{fuid}/evaluate",
            headers=headers,
            json={"incoming_reply_text": "Automatic reply: I am Out of Office until Friday."},
        )
        assert ooo_eval.status_code == 200
        assert ooo_eval.json()["auto_reply_detected"] is True
        assert ooo_eval.json()["status"] == "waiting"

        elapsed_eval = await client.post(
            f"/api/v1/followups/{fuid}/evaluate",
            headers=headers,
            json={"force_deadline_elapsed": True},
        )
        assert elapsed_eval.status_code == 200
        assert elapsed_eval.json()["status"] == "approval_pending"
        fu_hash = elapsed_eval.json()["action_hash"]

        bad_app = await client.post(
            f"/api/v1/scheduling/approvals/followup/{fuid}/decide",
            headers=headers,
            json={"approved": True, "action_hash": "sha256:badhash0000"},
        )
        assert bad_app.status_code == 400

        good_app = await client.post(
            f"/api/v1/scheduling/approvals/followup/{fuid}/decide",
            headers=headers,
            json={"approved": True, "action_hash": fu_hash},
        )
        assert good_app.status_code == 200
        assert good_app.json()["status"] == "sent"

        # 5. Availability slot finder + overlapping Event Proposal detection
        avail = await client.post(
            "/api/v1/calendar/availability",
            headers=headers,
            json={"duration_minutes": 30},
        )
        assert avail.status_code == 200
        slots = avail.json()["slots"]
        assert len(slots) >= 1

        p1 = await client.post(
            "/api/v1/calendar/events/proposals",
            headers=headers,
            json={
                "title": "Design Sync 1",
                "starts_at": slots[0]["start_utc"],
                "ends_at": slots[0]["end_utc"],
            },
        )
        assert p1.status_code == 201
        assert p1.json()["conflict_detected"] is False

        p2 = await client.post(
            "/api/v1/calendar/events/proposals",
            headers=headers,
            json={
                "title": "Design Sync Overlap",
                "starts_at": slots[0]["start_utc"],
                "ends_at": slots[0]["end_utc"],
            },
        )
        assert p2.status_code == 201
        assert p2.json()["conflict_detected"] is True

        # 6. Global pause check
        pause = await client.post("/api/v1/scheduling/pause", params={"paused": "true"}, headers=headers)
        assert pause.status_code == 200
        assert pause.json()["global_paused"] is True


@pytest.mark.asyncio
async def test_ai_insights_evidence_blockers_claims_and_docx_report():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "insights_v1@mira.ai",
                "password": "Password123!",
                "full_name": "Insights Lead",
            },
        )
        assert reg.status_code == 201
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        # 1. Manual/voice capture with blocker -> unverified activity + unknown owner blocker candidate
        cap = await client.post(
            "/api/v1/work-activities",
            headers=headers,
            json={
                "summary": "Fixed refresh joins in Calfrac report; blocked waiting for David review",
                "outcome": "Local refresh succeeded",
                "capture_method": "voice",
            },
        )
        assert cap.status_code == 201
        cdata = cap.json()
        aid = cdata["activity"]["id"]
        assert cdata["activity"]["verification_status"] == "unverified"
        assert cdata["blocker_created_id"] is not None

        # Confirm activity & clarify blocker owner
        conf = await client.patch(
            f"/api/v1/work-activities/{aid}",
            headers=headers,
            json={"verification_status": "confirmed", "project_ref": "MIQ"},
        )
        assert conf.status_code == 200
        assert conf.json()["verification_status"] == "confirmed"

        blks = await client.get("/api/v1/blockers", headers=headers)
        assert blks.status_code == 200
        bid = blks.json()[0]["id"]
        assert blks.json()[0]["owner"] == "unknown"

        bpatch = await client.patch(
            f"/api/v1/blockers/{bid}",
            headers=headers,
            json={"owner": "David", "eta": "2026-12-09"},
        )
        assert bpatch.status_code == 200
        assert bpatch.json()["owner"] == "David"

        # 2. Ranked Proactive Insights & feedback
        rnk = await client.get("/api/v1/insights/ranked", headers=headers)
        assert rnk.status_code == 200
        assert len(rnk.json()) >= 1
        iid = rnk.json()[0]["id"]
        assert rnk.json()[0]["priority_score"] > 0

        fb = await client.post(
            f"/api/v1/insights/{iid}/feedback",
            headers=headers,
            json={"action": "accept"},
        )
        assert fb.status_code == 200
        assert fb.json()["status"] == "accepted"

        # 3. Achievement Claim Groundedness Guardrail (rejects unverified 50% claim without baseline)
        bad_claim = await client.post(
            "/api/v1/claims",
            headers=headers,
            json={
                "title": "Faster Calfrac refresh",
                "claim_text": "Reduced report refresh time by 50%",
                "evidence_ids": [aid],
            },
        )
        assert bad_claim.status_code == 201
        cid = bad_claim.json()["id"]
        assert bad_claim.json()["verification_status"] == "disputed"

        cannot_confirm = await client.patch(
            f"/api/v1/claims/{cid}",
            headers=headers,
            json={"verification_status": "confirmed"},
        )
        assert cannot_confirm.status_code == 400

        # Attach measured baseline + observed metric -> confirmation succeeds
        good_confirm = await client.patch(
            f"/api/v1/claims/{cid}",
            headers=headers,
            json={
                "verification_status": "confirmed",
                "impact_metric": {"baseline": "240s", "observed": "120s"},
            },
        )
        assert good_confirm.status_code == 200
        assert good_confirm.json()["verification_status"] == "confirmed"

        # 4. Weekly + Quarterly Appraisal Report Generation, Confirmation & DOCX Export
        wrep = await client.post(
            "/api/v1/reports/weekly/generate",
            headers=headers,
            json={"timezone": "Asia/Kolkata"},
        )
        assert wrep.status_code == 201
        rid = wrep.json()["id"]
        assert wrep.json()["status"] == "draft"

        arep = await client.post(
            "/api/v1/reports/appraisal/generate",
            headers=headers,
            json={"report_type": "quarterly", "timezone": "Asia/Kolkata"},
        )
        assert arep.status_code == 201
        assert "Faster Calfrac refresh" in arep.json()["sections_json"]

        rconf = await client.post(f"/api/v1/reports/{rid}/confirm", headers=headers)
        assert rconf.status_code == 200
        assert rconf.json()["status"] == "confirmed"

        docx_resp = await client.get(f"/api/v1/reports/{rid}/export-docx", headers=headers)
        assert docx_resp.status_code == 200
        assert docx_resp.content[:2] == b"PK"  # valid DOCX zip archive


@pytest.mark.asyncio
async def test_desktop_perception_safety_approvals_emergency_stop_and_extension_bridge():
    from app.modules.desktop.adapter import LinuxDesktopAdapter, MacOSDesktopAdapter
    from app.modules.desktop.safety import classify_desktop_operation

    # 1. Cross-platform adapters report honest capabilities rather than faking support
    assert MacOSDesktopAdapter().capabilities()["native_actions"] is False
    assert (await LinuxDesktopAdapter().get_active_window())["error_code"] == "unsupported"

    # 2. Protected app/title safety rules block password managers & credential dialogs deterministically
    dec_blk, _ = classify_desktop_operation(
        action="capture_screen", window_title="Bitwarden Password Vault", process_name="bitwarden.exe"
    )
    assert dec_blk == "block"
    dec_ask, _ = classify_desktop_operation(
        action="click", window_title="MIRA Notes", process_name="notepad.exe"
    )
    assert dec_ask == "ask"

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "desktop_agent@mira.ai",
                "password": "Password123!",
                "full_name": "Desktop Guard User",
            },
        )
        assert reg.status_code == 201
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        # 3. Capabilities + Piper TTS check
        caps = await client.get("/api/v1/desktop/capabilities", headers=headers)
        assert caps.status_code == 200
        assert "platform_matrix" in caps.json()

        vhealth = await client.get("/api/v1/voice/health")
        assert vhealth.status_code == 200
        assert "piper_tts" in vhealth.json()["tts"]

        # 4. Read-only perception & hands-off app block enforcement
        wins = await client.get("/api/v1/desktop/windows", headers=headers)
        assert wins.status_code == 200 and isinstance(wins.json(), list)

        blk_cap = await client.post(
            "/api/v1/desktop/capture",
            headers=headers,
            json={"window_title": "1Password Vault"},
        )
        assert blk_cap.status_code == 200
        assert blk_cap.json()["error_code"] == "blocked_sensitive_app"

        blk_act = await client.post(
            "/api/v1/desktop/actions",
            headers=headers,
            json={
                "action": "click",
                "window_title": "Windows Security Credential Manager",
                "process_name": "consent.exe",
                "target_name": "Yes",
            },
        )
        assert blk_act.status_code == 403

        # 5. Propose -> SHA-256 fingerprint validation -> Reject & Stale-Target verification
        prop = await client.post(
            "/api/v1/desktop/actions",
            headers=headers,
            json={
                "action": "invoke",
                "window_title": "Nonexistent Demo Window",
                "process_name": "demo.exe",
                "target_name": "Save",
                "target_role": "button",
                "bounds": [100, 100, 80, 32],
            },
        )
        assert prop.status_code == 201
        ap_id = prop.json()["id"]
        fp = prop.json()["action_fingerprint"]
        assert fp.startswith("sha256:")

        tampered = await client.post(
            f"/api/v1/desktop/approvals/{ap_id}/decide",
            headers=headers,
            json={"approved": True, "action_fingerprint": "sha256:tamperedfingerprint"},
        )
        assert tampered.status_code == 400

        executed_stale = await client.post(
            f"/api/v1/desktop/approvals/{ap_id}/decide",
            headers=headers,
            json={"approved": True, "action_fingerprint": fp},
        )
        assert executed_stale.status_code == 200
        assert executed_stale.json()["status"] == "failed"
        assert executed_stale.json()["error_code"] == "stale_target"

        # 6. Emergency stop cancels pending approvals & blocks new ones until resumed
        prop2 = await client.post(
            "/api/v1/desktop/actions",
            headers=headers,
            json={"action": "focus", "window_title": "MIRA Editor", "target_name": "Main"},
        )
        assert prop2.status_code == 201

        stop_r = await client.post("/api/v1/desktop/emergency-stop", headers=headers)
        assert stop_r.status_code == 200 and stop_r.json()["emergency_stopped"] is True

        blocked_during_stop = await client.post(
            "/api/v1/desktop/actions",
            headers=headers,
            json={"action": "click", "window_title": "MIRA Editor", "target_name": "Save"},
        )
        assert blocked_during_stop.status_code == 403

        res_r = await client.post("/api/v1/desktop/resume", headers=headers)
        assert res_r.status_code == 200 and res_r.json()["emergency_stopped"] is False

        # 7. ego lite extension active-tab bridge & secret scrubbing
        ext_post = await client.post(
            "/api/v1/automation/extension/active-tab",
            headers=headers,
            json={
                "browser_name": "ego_lite",
                "tab_url": "https://github.com/pgvector/pgvector",
                "title": "pgvector repo token=sk-secret999",
                "selected_text": "HNSW index support",
                "controls": [{"role": "button", "name": "Star"}],
            },
        )
        assert ext_post.status_code == 201
        assert "[REDACTED]" in ext_post.json()["title"]

        ext_chat = await client.post(
            "/api/v1/chat",
            headers=headers,
            json={"message": "Check my active browser tab"},
        )
        assert ext_chat.status_code == 200
        assert "pgvector" in ext_chat.json()["reply"]

        aud = await client.get("/api/v1/desktop/audit", headers=headers)
        assert aud.status_code == 200 and len(aud.json()) >= 4


def test_system_companion_self_check():
    import json
    import subprocess
    import sys

    chk = subprocess.run(
        [sys.executable, "-m", "system_agent.companion", "--check-self"],
        cwd=str(Path(__file__).resolve().parents[1]),
        capture_output=True,
        text=True,
        check=True,
    )
    chk_json = json.loads(chk.stdout.strip())
    assert chk_json["ok"] is True
    assert chk_json["hotkeys"]["summon"] == "Alt+Shift+M"
    assert chk_json["hotkeys"]["emergency_stop"] == "Alt+Shift+S"


@pytest.mark.asyncio
async def test_system_wide_companion_multi_tab_ocr_window_switch_and_safe_apps(monkeypatch: pytest.MonkeyPatch):
    from app.modules.desktop import service as desktop_svc

    # Mock OS-level side effects so pytest does not steal focus or launch GUI windows
    class _FakeAdapter:
        async def capture_and_ocr(self, window_title: str | None = None) -> dict:
            return {
                "ok": True,
                "window": {"title": window_title or "YouTube - Ansh Lamba", "process_name": "ego.exe"},
                "width": 1280,
                "height": 720,
                "text": "Ansh Lamba Latest Databricks Video\nSubscribe 120K",
                "lines": [{"text": "Ansh Lamba Latest Databricks Video", "bounds": [10, 20, 300, 30], "source": "ocr"}],
                "source": "ocr",
            }

        async def switch_window(self, window_title: str) -> dict:
            return {
                "ok": True,
                "window": {"hwnd": 4242, "title": window_title, "process_name": "ego.exe"},
                "message": f"Switched focus to '{window_title}'.",
            }

        async def open_app(self, app_name: str) -> dict:
            return {"ok": True, "error_code": "", "app_name": app_name, "message": f"Launched {app_name}."}

    monkeypatch.setattr(desktop_svc, "get_desktop_adapter", lambda: _FakeAdapter())

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "syswide_v1@mira.ai",
                "password": "Password123!",
                "full_name": "System Wide User",
            },
        )
        assert reg.status_code == 201
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        # 1. Multi-tab extension sync: filters incognito, chrome:// / ego://, and scrubs secrets
        sync_resp = await client.post(
            "/api/v1/automation/extension/tabs-sync",
            headers=headers,
            json={
                "browser_name": "ego_lite",
                "active_tab_url": "https://www.youtube.com/watch?v=123",
                "active_title": "Ansh Lamba - YouTube",
                "tabs": [
                    {"tab_id": 1, "window_id": 10, "url": "chrome://extensions", "title": "Extensions", "active": False},
                    {"tab_id": 2, "window_id": 10, "url": "https://secret.site", "title": "Private", "incognito": True},
                    {"tab_id": 3, "window_id": 10, "url": "https://www.youtube.com/watch?v=123", "title": "Ansh Lamba - YouTube", "active": True},
                    {"tab_id": 4, "window_id": 10, "url": "https://github.com/org/repo?token=ghp_abc123456", "title": "GitHub Repo", "active": False},
                ],
            },
        )
        assert sync_resp.status_code == 201

        tabs_list = await client.get("/api/v1/automation/extension/tabs", headers=headers)
        assert tabs_list.status_code == 200
        urls = [t["url"] for t in tabs_list.json()["tabs"]]
        assert len(urls) == 2
        assert not any("chrome://" in u or "secret.site" in u for u in urls)
        assert any("[REDACTED]" in u for u in urls)

        # 2. Extension command queue lifecycle (enqueue -> poll next -> complete)
        cmd_enq = await client.post(
            "/api/v1/automation/extension/commands",
            headers=headers,
            json={"command_type": "switch_tab", "payload": {"query": "GitHub"}},
        )
        assert cmd_enq.status_code == 201
        cid = cmd_enq.json()["id"]

        polled = await client.get("/api/v1/automation/extension/commands/next", headers=headers)
        assert polled.status_code == 200
        assert polled.json()["id"] == cid
        assert polled.json()["status"] == "in_progress"

        done = await client.post(
            f"/api/v1/automation/extension/commands/{cid}/complete",
            headers=headers,
            json={"ok": True, "result": {"tab_id": 4}},
        )
        assert done.status_code == 200
        assert done.json()["status"] == "completed"

        # 3. Chat NL routing for multi-tab awareness, tab switching, OCR screen read, window switch, and safe app launch
        c_tabs = await client.post("/api/v1/chat", headers=headers, json={"message": "What tabs are open?"})
        assert c_tabs.status_code == 200
        assert "Ansh Lamba - YouTube" in c_tabs.json()["reply"]

        c_sw_tab = await client.post("/api/v1/chat", headers=headers, json={"message": "Switch to tab GitHub"})
        assert c_sw_tab.status_code == 200
        assert "GitHub Repo" in c_sw_tab.json()["reply"]

        c_ocr = await client.post("/api/v1/chat", headers=headers, json={"message": "What is on my screen?"})
        assert c_ocr.status_code == 200
        assert "Ansh Lamba Latest Databricks Video" in c_ocr.json()["reply"]

        c_sw_win = await client.post("/api/v1/chat", headers=headers, json={"message": "Switch to ego lite"})
        assert c_sw_win.status_code == 200
        assert "Switched focus" in c_sw_win.json()["reply"]

        c_open = await client.post("/api/v1/chat", headers=headers, json={"message": "Open notepad"})
        assert c_open.status_code == 200
        assert "Launched" in c_open.json()["reply"]

        # 4. Open-app safety gates: blocked shell vs ask approval for unrecognized app vs protected window switch
        blk_shell = await client.post("/api/v1/desktop/open-app", headers=headers, json={"app_name": "powershell"})
        assert blk_shell.status_code == 200
        assert blk_shell.json()["policy_decision"] == "block"

        ask_custom = await client.post("/api/v1/desktop/open-app", headers=headers, json={"app_name": "CustomTool.exe"})
        assert ask_custom.status_code == 200
        assert ask_custom.json()["policy_decision"] == "ask"
        assert ask_custom.json()["approval"]["action"] == "open_app"

        blk_sw = await client.post("/api/v1/desktop/switch-window", headers=headers, json={"window_title": "1Password Vault"})
        assert blk_sw.status_code == 200
        assert blk_sw.json()["error_code"] == "blocked_sensitive_app"

        ocr_ep = await client.post("/api/v1/desktop/ocr", headers=headers, json={})
        assert ocr_ep.status_code == 200
        assert ocr_ep.json()["source"] == "ocr"

        from app.modules.automation.service import _ensure_persistent_ego_profile

        prof_dir = _ensure_persistent_ego_profile()
        assert (prof_dir / "First Run").exists()
        assert (prof_dir / "ego_config.json").exists()
        assert (prof_dir / "Default" / "Preferences").exists()

        from app.orchestrator.orchestrator import MiraOrchestrator

        parsed_tab = MiraOrchestrator._parse_browser_command("can u open tab search on databricks champion")
        assert parsed_tab is not None
        assert parsed_tab["site"] == "google"
        assert parsed_tab["query"] == "databricks champion"
        assert parsed_tab["new_tab"] is True
