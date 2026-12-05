import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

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
