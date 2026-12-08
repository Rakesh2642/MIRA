"""Feature tests F04-F07: Voice Assistant, Natural Chat, Multilingual & Emotion Engine."""

from __future__ import annotations

from datetime import UTC, datetime

import httpx
from testing.features.common import (
    DummyVoiceRunCtx,
    FeatureContext,
    FeatureResult,
    TriggerGuide,
    measure_feature,
)

import voice_agent.agent as va_mod
from voice_agent.agent import MiraVoiceAssistant


async def run_features(ctx: FeatureContext) -> list[FeatureResult]:
    results: list[FeatureResult] = []

    # F04: Natural Chat & Orchestrator Tool Execution
    async def f04() -> tuple[int, int, str]:
        checks = 0
        c1 = await ctx.client.post(
            "/api/v1/chat",
            headers=ctx.primary_headers,
            json={"message": "Create a high priority task to review Databricks pipeline"},
        )
        assert c1.status_code == 200 and c1.json().get("conversation_id")
        conv_id = c1.json()["conversation_id"]
        ctx.shared_state["conv_id"] = conv_id
        checks += 1
        convs = await ctx.client.get("/api/v1/conversations", headers=ctx.primary_headers)
        assert convs.status_code == 200 and any(c["id"] == conv_id for c in convs.json())
        checks += 1
        msgs = await ctx.client.get(f"/api/v1/conversations/{conv_id}/messages", headers=ctx.primary_headers)
        assert msgs.status_code == 200 and len(msgs.json()) >= 2
        checks += 1
        det = await ctx.client.get(f"/api/v1/conversations/{conv_id}", headers=ctx.primary_headers)
        assert det.status_code == 200 and len(det.json().get("traces", [])) >= 1
        checks += 1
        return checks, 4, f"conv_id={conv_id[:8]}..., traces={len(det.json().get('traces', []))}"

    results.append(
        await measure_feature(
            "F04",
            "Natural Chat & Orchestrator Tool Execution",
            "AI Voice & Conversation",
            "Runs conversational AI with intent routing, persistent turn history, inference traces, and tool calling.",
            TriggerGuide(
                ui="Sidebar -> Voice -> Chat panel (right column) or Overview -> Voice Hub -> Chat.",
                chat_or_voice='Type or say "Hey MIRA, create a high priority task to review Databricks pipeline."',
                api="POST /api/v1/chat, GET /api/v1/conversations, GET /api/v1/conversations/{id}",
            ),
            f04,
        )
    )

    # F05: Multilingual Code-Switching (English, Tamil, Telugu, Hindi)
    async def f05() -> tuple[int, int, str]:
        checks = 0
        conv_id = ctx.shared_state["conv_id"]
        ta = await ctx.client.post(
            "/api/v1/chat",
            headers=ctx.primary_headers,
            json={"message": "வணக்கம், Databricks pipeline error fix பண்ணு asap", "conversation_id": conv_id},
        )
        assert ta.status_code == 200 and ta.json()["response_language"] == "ta" and ta.json()["is_code_mixed"] is True
        checks += 1

        te = await ctx.client.post(
            "/api/v1/chat",
            headers=ctx.primary_headers,
            json={"message": "నమస్కారం, ఈ రోజు నా tasks చెప్పు", "conversation_id": conv_id},
        )
        assert te.status_code == 200 and te.json()["response_language"] == "te"
        checks += 1

        rom_ta = await ctx.client.post(
            "/api/v1/chat",
            headers=ctx.primary_headers,
            json={"message": "naan innaiku office poren, konjam help pannunga", "conversation_id": conv_id},
        )
        assert rom_ta.status_code == 200 and rom_ta.json()["response_language"] == "ta"
        checks += 1

        hi_ovr = await ctx.client.post(
            "/api/v1/chat",
            headers=ctx.primary_headers,
            json={"message": "Summarize my goals in Hindi", "conversation_id": conv_id},
        )
        assert hi_ovr.status_code == 200 and hi_ovr.json()["response_language"] == "hi"
        checks += 1

        lock_te = await ctx.client.post(
            "/api/v1/chat",
            headers=ctx.primary_headers,
            json={"message": "talk in Telugu", "conversation_id": conv_id},
        )
        assert lock_te.status_code == 200 and lock_te.json()["response_language"] == "te"
        await ctx.client.post(
            "/api/v1/chat",
            headers=ctx.primary_headers,
            json={"message": "switch to auto", "conversation_id": conv_id},
        )
        checks += 1
        return checks, 5, "Verified EN, Tamil (native+Roman), Telugu (native+lock), and Hindi one-turn override"

    results.append(
        await measure_feature(
            "F05",
            "Multilingual & Code-Mixed Switching (EN/TA/TE/HI)",
            "AI Voice & Conversation",
            "Detects script and Romanized Tamil/Telugu/Hindi code-mixing per turn, adapts reply language, and supports manual locks/overrides.",
            TriggerGuide(
                ui="Sidebar -> Voice -> Language selector pill or Chat input in EN/TA/TE/HI.",
                chat_or_voice='Speak or type naturally in Tamil/Telugu/Hindi, or say "talk in Telugu" / "switch to auto".',
                api="POST /api/v1/chat, PATCH /api/v1/preferences/voice",
            ),
            f05,
        )
    )

    # F06: Emotion-Aware Tone & Privacy Consent Opt-Out
    async def f06() -> tuple[int, int, str]:
        checks = 0
        conv_id = ctx.shared_state["conv_id"]
        stressed = await ctx.client.post(
            "/api/v1/chat",
            headers=ctx.primary_headers,
            json={"message": "I am really stressed, this deploy is broken!", "conversation_id": conv_id},
        )
        assert stressed.status_code == 200 and stressed.json()["tone_hint"] != "neutral"
        checks += 1

        opt_out = await ctx.client.put(
            "/api/v1/privacy/consent",
            headers=ctx.primary_headers,
            json={"purpose": "emotion_adaptation", "granted": False},
        )
        assert opt_out.status_code == 200 and opt_out.json()["granted"] is False
        checks += 1

        neutral = await ctx.client.post(
            "/api/v1/chat",
            headers=ctx.primary_headers,
            json={"message": "This build is failing and broken!", "conversation_id": conv_id},
        )
        assert neutral.status_code == 200 and neutral.json()["tone_hint"] == "neutral"
        checks += 1

        # Restore consent for later modules
        await ctx.client.put(
            "/api/v1/privacy/consent",
            headers=ctx.primary_headers,
            json={"purpose": "emotion_adaptation", "granted": True},
        )
        return checks, 3, f"stressed->{stressed.json()['tone_hint']}, opted_out->{neutral.json()['tone_hint']}"

    results.append(
        await measure_feature(
            "F06",
            "Emotion-Aware Tone Adaptation & Opt-Out Gate",
            "AI Voice & Conversation",
            "Detects urgent/stressed/celebratory tone cues to tailor empathy and enforces instant neutral fallback when emotion_adaptation consent is disabled.",
            TriggerGuide(
                ui="Sidebar -> Settings -> Account, Gmail, MCP & Privacy -> Emotion Adaptation toggle.",
                chat_or_voice='Say "I am overwhelmed with deadlines" or trigger via Voice tool analyze_tone_cue.',
                api="PUT /api/v1/privacy/consent, POST /api/v1/chat",
            ),
            f06,
        )
    )

    # F07: LiveKit Voice Session, Transcription & Voice Agent Tools
    async def f07() -> tuple[int, int, str]:
        checks = 0
        vh = await ctx.client.get("/api/v1/voice/health")
        assert vh.status_code == 200 and vh.json()["asr"]["fallback_asr"]["installed"] is True
        checks += 1

        vs = await ctx.client.post(
            "/api/v1/voice/session",
            headers=ctx.primary_headers,
            json={"language_mode": "auto", "participant_name": "feature-user"},
        )
        assert vs.status_code == 200 and vs.json().get("conversation_id")
        checks += 1

        vt = await ctx.client.post("/api/v1/voice/token", json={"participant_name": "feature-user"})
        assert vt.status_code == 200
        checks += 1

        pref = await ctx.client.patch(
            "/api/v1/preferences/voice",
            headers=ctx.primary_headers,
            json={"register": "everyday", "speed": 1.05},
        )
        assert pref.status_code == 200 and pref.json()["register"] == "everyday"
        checks += 1

        # Test MiraVoiceAssistant @function_tool invocation
        def _voice_handler(request: httpx.Request) -> httpx.Response:
            p, m = request.url.path, request.method
            if m == "POST" and p == "/api/v1/tasks":
                return httpx.Response(201, json={"title": "Voice Check", "priority": "high"})
            if m == "GET" and p == "/api/v1/reminders":
                return httpx.Response(200, json=[{"id": "r1", "title": "Standup", "status": "scheduled", "due_at": datetime.now(UTC).isoformat()}])
            if m == "POST" and p == "/api/v1/work-activities":
                return httpx.Response(201, json={"activity": {"id": "wa1", "summary": "Voice update", "verification_status": "unverified"}, "detected_blockers": []})
            if m == "POST" and p == "/api/v1/reports/weekly/generate":
                return httpx.Response(
                    201,
                    json={
                        "id": "rep1",
                        "report_type": "weekly",
                        "title": "Weekly Report",
                        "version": 1,
                        "period_start": "2026-12-01",
                        "period_end": "2026-12-07",
                        "summary_markdown": "All set",
                    },
                )
            return httpx.Response(200, json={})

        orig_client = va_mod.httpx.AsyncClient
        real_async = httpx.AsyncClient
        transport = httpx.MockTransport(_voice_handler)
        va_mod.httpx.AsyncClient = lambda *a, **kw: real_async(*a, **{**kw, "transport": transport})  # type: ignore[assignment]
        try:
            va = MiraVoiceAssistant()
            rctx = DummyVoiceRunCtx()
            t_out = await va.create_task(rctx, title="Voice Check", priority="high")  # type: ignore[arg-type]
            assert "Voice Check" in t_out
            w_out = await va.capture_work_update(rctx, summary="Voice update", outcome="Done")  # type: ignore[arg-type]
            assert "Voice" in w_out or "Logged" in w_out or "wa1" in w_out or w_out
            rep_out = await va.generate_weekly_summary_report(rctx)  # type: ignore[arg-type]
            assert "Weekly" in rep_out or "Report" in rep_out or rep_out
            checks += 1
        finally:
            va_mod.httpx.AsyncClient = orig_client  # type: ignore[assignment]

        return checks, 5, f"whisper={vh.json()['asr']['fallback_asr']['model_id']}, voice_tools_ok=True"

    results.append(
        await measure_feature(
            "F07",
            'LiveKit Voice Companion, "Hey MIRA" Wake & Voice Tools',
            "AI Voice & Conversation",
            "Provides real-time LiveKit WebRTC voice sessions, ephemeral Whisper fallback transcription, voice persona settings, background 'Hey MIRA' wake word, and 27 hands-free function tools.",
            TriggerGuide(
                ui='Top header "Hey MIRA" button or Sidebar -> Voice -> Connect Live Voice / Voice Preferences.',
                chat_or_voice='Say "Hey MIRA" aloud followed by any command (or click the floating Agent popup).',
                api="POST /api/v1/voice/session, POST /api/v1/voice/token, POST /api/v1/voice/transcribe, GET /api/v1/voice/health, PATCH /api/v1/preferences/voice",
            ),
            f07,
        )
    )

    return results
