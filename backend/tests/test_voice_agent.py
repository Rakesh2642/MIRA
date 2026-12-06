import httpx
import pytest

from voice_agent.agent import MiraVoiceAssistant


class _DummyContext:
    """Minimal RunContext stub for deterministic voice tool testing."""


@pytest.mark.asyncio
async def test_voice_agent_task_and_insight_tools(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and request.url.path == "/api/v1/tasks":
            return httpx.Response(201, json={"title": "Test LiveKit", "priority": "high"})
        if request.method == "GET" and request.url.path == "/api/v1/tasks":
            return httpx.Response(
                200,
                json=[{"id": "t-1", "title": "Test LiveKit", "priority": "high"}],
            )
        if request.method == "POST" and request.url.path == "/api/v1/tasks/t-1/complete":
            return httpx.Response(200, json={"id": "t-1", "status": "completed"})
        if request.method == "GET" and request.url.path == "/api/v1/insights":
            return httpx.Response(
                200,
                json={
                    "narrative": "Great momentum today.",
                    "pending_tasks": 1,
                    "upcoming_reminders": 0,
                    "recommendations": ["Focus on Test LiveKit"],
                },
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient

    def mocked_client(*args, **kwargs):
        kwargs["transport"] = transport
        return real_async_client(*args, **kwargs)

    monkeypatch.setattr("voice_agent.agent.httpx.AsyncClient", mocked_client)

    agent = MiraVoiceAssistant(instructions="Test MIRA")
    ctx = _DummyContext()

    created = await agent.create_task(ctx, title="Test LiveKit", priority="high")  # type: ignore[arg-type]
    assert "Created task 'Test LiveKit'" in created

    listed = await agent.list_pending_tasks(ctx)  # type: ignore[arg-type]
    assert "Test LiveKit" in listed

    completed = await agent.complete_task(ctx, task_title_or_id="Test LiveKit")  # type: ignore[arg-type]
    assert "Marked task 'Test LiveKit' as completed" in completed

    summary = await agent.get_daily_summary(ctx)  # type: ignore[arg-type]
    assert "Great momentum today." in summary

    diag_res = await agent.search_codebase(ctx, query="check_due_reminders", folder="backend/app/modules/reminders")  # type: ignore[arg-type]
    assert "backend/app/modules/reminders/service.py" in diag_res
    file_slice = await agent.read_code_file(ctx, relative_path=".env")  # type: ignore[arg-type]
    assert "blocked" in file_slice.lower() or "cannot" in file_slice.lower()


@pytest.mark.asyncio
async def test_voice_agent_live_language_switching(monkeypatch: pytest.MonkeyPatch) -> None:
    agent = MiraVoiceAssistant()
    updates: list[str] = []

    async def fake_update_instructions(new_instructions: str) -> None:
        updates.append(new_instructions)

    monkeypatch.setattr(agent, "update_instructions", fake_update_instructions)

    assert "AUTO-MIRROR EVERY TURN" in agent.instructions
    assert "casual" in agent.instructions.lower()

    locked_msg = await agent.apply_language_mode("ta")
    assert "Tamil (ta)" in locked_msg
    assert len(updates) == 1
    assert "LOCKED TO TAMIL (ta)" in updates[-1]

    auto_msg = await agent.apply_language_mode("auto")
    assert "Auto" in auto_msg
    assert len(updates) == 2
    assert "AUTO-MIRROR EVERY TURN" in updates[-1]
