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
        if request.method == "POST" and request.url.path == "/api/v1/learning/goals":
            return httpx.Response(
                201,
                json={
                    "id": "lg-1",
                    "topic": "Amazon Cloud (AWS)",
                    "target_days": 30,
                    "next_step": "Phase 1: IAM & Free Tier",
                    "resources": [{"id": "lr-1"}],
                },
            )
        if request.method == "GET" and request.url.path == "/api/v1/learning/goals":
            return httpx.Response(200, json=[{"id": "lg-1", "topic": "Amazon Cloud (AWS)"}])
        if request.method == "POST" and request.url.path == "/api/v1/learning/goals/lg-1/explain":
            return httpx.Response(
                200,
                json={
                    "concept": "IAM Roles",
                    "why_it_matters_in_your_work": "Scopes permissions safely.",
                    "daily_use_case_example": "Used when FastAPI calls S3.",
                    "check_question": "Why avoid wildcard permissions?",
                },
            )
        if request.method == "POST" and request.url.path == "/api/v1/learning/goals/lg-1/checkpoint":
            return httpx.Response(
                200,
                json={
                    "id": "lg-1",
                    "topic": "Amazon Cloud (AWS)",
                    "progress_percent": 30,
                    "next_step": "S3 Lab",
                },
            )
        if request.method == "GET" and request.url.path == "/api/v1/learning/companion":
            return httpx.Response(
                200,
                json={
                    "friendly_greeting": "Hey! You finished IAM basics. Ready for S3 Lab?",
                    "daily_recommendations": [{"title": "Continue S3 Lab", "reason": "30 mins open"}],
                },
            )
        if request.method == "GET" and request.url.path == "/api/v1/projects":
            return httpx.Response(200, json=[{"id": "proj-1", "name": "Checkout Revamp"}])
        if request.method == "POST" and request.url.path == "/api/v1/projects/proj-1/status-update":
            return httpx.Response(
                200,
                json={
                    "summary": "Sprint 24 is 75% complete.",
                    "verified_facts": ["1 task ready for QA."],
                },
            )
        if request.method == "POST" and request.url.path == "/api/v1/projects/proj-1/ask":
            return httpx.Response(
                200,
                json={"answer": "Karthik has 24h free capacity this sprint."},
            )
        if request.method == "POST" and request.url.path == "/api/v1/automation/tasks":
            return httpx.Response(201, json={"id": "at-1"})
        if request.method == "POST" and request.url.path == "/api/v1/automation/tasks/at-1/plan":
            return httpx.Response(200, json={"policy_result": "allow"})
        if request.method == "POST" and request.url.path == "/api/v1/automation/tasks/at-1/runs":
            return httpx.Response(
                200,
                json={
                    "status": "awaiting_approval",
                    "report_summary": "Prepared quote draft; awaiting approval before submit.",
                },
            )
        if request.method == "GET" and request.url.path == "/api/v1/reminders":
            return httpx.Response(200, json=[{"id": "rem-9", "title": "Team Sync"}])
        if request.method == "POST" and request.url.path == "/api/v1/reminders/rem-9/snooze":
            return httpx.Response(200, json={"id": "rem-9", "status": "scheduled"})
        if request.method == "POST" and request.url.path == "/api/v1/calendar/availability":
            return httpx.Response(
                200,
                json={"timezone": "Asia/Kolkata", "slots": [{"start_local": "2026-12-08 11:00"}]},
            )
        if request.method == "POST" and request.url.path == "/api/v1/work-activities":
            return httpx.Response(201, json={"activity": {"id": "wa-1"}, "blocker_created_id": None})
        if request.method == "POST" and request.url.path == "/api/v1/reports/weekly/generate":
            return httpx.Response(
                201,
                json={
                    "report_type": "weekly",
                    "version": 1,
                    "period_start": "2026-12-07",
                    "period_end": "2026-12-11",
                },
            )
        if request.method == "GET" and request.url.path == "/api/v1/desktop/active-window":
            return httpx.Response(
                200,
                json={"ok": True, "window": {"title": "MIRA Studio", "process_name": "ego.exe"}},
            )
        if request.method == "POST" and request.url.path == "/api/v1/desktop/find-control":
            return httpx.Response(
                200,
                json={
                    "ok": True,
                    "target": {"role": "button", "name": "Save", "source": "accessibility", "bounds": [10, 20, 80, 30]},
                },
            )
        if request.method == "POST" and request.url.path == "/api/v1/desktop/emergency-stop":
            return httpx.Response(200, json={"emergency_stopped": True, "reason": "Voice stop"})
        if request.method == "GET" and request.url.path == "/api/v1/automation/extension/active-tab":
            return httpx.Response(
                200,
                json={"browser_name": "ego_lite", "title": "GitHub", "tab_url": "https://github.com"},
            )
        if request.method == "GET" and request.url.path == "/api/v1/automation/extension/tabs":
            return httpx.Response(
                200,
                json={"tabs": [{"title": "GitHub", "domain": "github.com"}, {"title": "YouTube", "domain": "youtube.com"}]},
            )
        if request.method == "POST" and request.url.path == "/api/v1/automation/extension/commands":
            return httpx.Response(201, json={"id": "cmd-1", "command_type": "switch_tab", "status": "pending"})
        if request.method == "POST" and request.url.path == "/api/v1/desktop/ocr":
            return httpx.Response(200, json={"ok": True, "text": "VS Code MIRA Project"})
        if request.method == "POST" and request.url.path == "/api/v1/desktop/switch-window":
            return httpx.Response(200, json={"ok": True, "message": "Switched focus to 'Notepad'."})
        if request.method == "POST" and request.url.path == "/api/v1/desktop/open-app":
            return httpx.Response(200, json={"ok": True, "message": "Launched Notepad (notepad.exe)."})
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

    roadmap = await agent.create_learning_roadmap(ctx, topic="Amazon Cloud (AWS)")  # type: ignore[arg-type]
    assert "Amazon Cloud" in roadmap
    explained = await agent.explain_learning_concept(ctx, concept="IAM Roles")  # type: ignore[arg-type]
    assert "IAM Roles" in explained
    checkpoint = await agent.log_learning_checkpoint(ctx, note="Completed IAM basics")  # type: ignore[arg-type]
    assert "30 percent" in checkpoint
    companion = await agent.get_learning_companion_update(ctx)  # type: ignore[arg-type]
    assert "Hey!" in companion

    delivery_brief = await agent.get_project_delivery_update(ctx, audience="team_lead")  # type: ignore[arg-type]
    assert "Sprint 24" in delivery_brief
    copilot_ans = await agent.ask_delivery_copilot(ctx, question="Who has capacity?")  # type: ignore[arg-type]
    assert "Karthik" in copilot_ans

    sup_auto = await agent.run_supervised_browser_workflow(
        ctx,  # type: ignore[arg-type]
        title="Collect quote",
        instruction="Prepare supplier form",
        domains=["supplier-a.example"],
    )
    assert "awaiting_approval" in sup_auto

    sn_msg = await agent.snooze_reminder_tool(ctx, reminder_id_or_title="Team Sync", snooze_minutes=15)  # type: ignore[arg-type]
    assert "Snoozed" in sn_msg
    avail_msg = await agent.check_calendar_availability(ctx, duration_minutes=30)  # type: ignore[arg-type]
    assert "11:00" in avail_msg

    wa_msg = await agent.capture_work_update(ctx, summary="Optimized report query joins", project_ref="MIQ")  # type: ignore[arg-type]
    assert "Captured work activity" in wa_msg
    rep_msg = await agent.generate_weekly_summary_report(ctx, report_type="weekly")  # type: ignore[arg-type]
    assert "Drafted weekly report v1" in rep_msg

    d_win = await agent.desktop_get_active_window(ctx)  # type: ignore[arg-type]
    assert "MIRA Studio" in d_win
    d_ctrl = await agent.desktop_find_control(ctx, name="Save")  # type: ignore[arg-type]
    assert "Save" in d_ctrl
    d_stop = await agent.desktop_emergency_stop(ctx)  # type: ignore[arg-type]
    assert "Emergency stop" in d_stop
    ext_msg = await agent.browser_get_active_tab(ctx)  # type: ignore[arg-type]
    assert "GitHub" in ext_msg
    tabs_msg = await agent.browser_list_tabs(ctx)  # type: ignore[arg-type]
    assert "YouTube" in tabs_msg
    sw_tab_msg = await agent.browser_switch_tab(ctx, query="YouTube")  # type: ignore[arg-type]
    assert "YouTube" in sw_tab_msg
    ocr_msg = await agent.desktop_ocr_screen(ctx)  # type: ignore[arg-type]
    assert "VS Code" in ocr_msg
    sw_win_msg = await agent.desktop_switch_window(ctx, window_title="Notepad")  # type: ignore[arg-type]
    assert "Notepad" in sw_win_msg
    open_app_msg = await agent.desktop_open_app(ctx, app_name="notepad")  # type: ignore[arg-type]
    assert "Launched Notepad" in open_app_msg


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
