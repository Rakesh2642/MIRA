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
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert mods.status_code == 200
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
