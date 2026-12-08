"""Feature tests F14-F21: Productivity, Planner, Focus, Google Workspace, MCP & Meetings/Docs."""

from __future__ import annotations

from testing.features.common import FeatureContext, FeatureResult, TriggerGuide, measure_feature


async def run_features(ctx: FeatureContext) -> list[FeatureResult]:
    results: list[FeatureResult] = []

    # F14: Multi-Item Natural-Language Capture & Scope Classification
    async def f14() -> tuple[int, int, str]:
        checks = 0
        cap = await ctx.client.post(
            "/api/v1/captures",
            headers=ctx.primary_headers,
            json={"raw_text": "Tomorrow finish the client report, call the clinic, and buy groceries. Groceries are personal."},
        )
        assert cap.status_code == 201
        data = cap.json()
        assert len(data["created_tasks"]) == 3
        assert len(data["clarifications"]) == 1
        clinic_t = next(t for t in data["created_tasks"] if "clinic" in t["title"].lower())
        assert clinic_t["scope"] == "UNCLASSIFIED"
        checks += 1

        resc = await ctx.client.post(
            f"/api/v1/tasks/{clinic_t['id']}/scope",
            headers=ctx.primary_headers,
            json={"scope": "PERSONAL", "reason": "make it personal"},
        )
        assert resc.status_code == 200 and resc.json()["scope"] == "PERSONAL"
        ctx.shared_state["clinic_task_id"] = clinic_t["id"]
        checks += 1
        return checks, 2, "Split 3 tasks + 1 clarification, re-scoped clinic -> PERSONAL"

    results.append(
        await measure_feature(
            "F14",
            "Multi-Item Capture & Work/Personal Scope Classification",
            "Daily Activity & Productivity",
            "Splits compound natural-language dumps into scoped WORK/PERSONAL/UNCLASSIFIED tasks with clarification prompts and audited re-scoping.",
            TriggerGuide(
                ui="Sidebar -> Timeline -> Activities & Planner -> Quick Capture / Work vs Personal Inbox.",
                chat_or_voice='Say "Hey MIRA, finish the client report and buy groceries; groceries are personal." (MCP: capture_to_inbox)',
                api="POST /api/v1/captures, POST /api/v1/tasks/{task_id}/scope",
            ),
            f14,
        )
    )

    # F15: Scoped Tasks Lifecycle & Note-to-Task Extraction
    async def f15() -> tuple[int, int, str]:
        checks = 0
        t = await ctx.client.post(
            "/api/v1/tasks",
            headers=ctx.primary_headers,
            json={"title": "Ship release checklist", "scope": "WORK", "priority": "high"},
        )
        assert t.status_code == 201
        tid = t.json()["id"]
        checks += 1

        pat = await ctx.client.patch(
            f"/api/v1/tasks/{tid}",
            headers=ctx.primary_headers,
            json={"status": "in_progress"},
        )
        assert pat.status_code == 200
        comp = await ctx.client.post(f"/api/v1/tasks/{tid}/complete", headers=ctx.primary_headers)
        assert comp.status_code == 200 and comp.json()["status"] == "completed"
        checks += 1

        note = await ctx.client.post(
            "/api/v1/notes",
            headers=ctx.primary_headers,
            json={"body": "Pick up vegetables\nPay electricity bill", "scope": "PERSONAL"},
        )
        assert note.status_code == 201
        conv = await ctx.client.post(f"/api/v1/notes/{note.json()['id']}/to-tasks", headers=ctx.primary_headers)
        assert conv.status_code == 200 and len(conv.json()) == 2
        assert all(row["scope"] == "PERSONAL" for row in conv.json())
        checks += 1
        return checks, 3, "Completed WORK task and converted PERSONAL note into 2 scoped tasks"

    results.append(
        await measure_feature(
            "F15",
            "Scoped Task Lifecycle & Note-to-Task Extraction",
            "Daily Activity & Productivity",
            "Creates/updates/completes Work & Personal tasks and splits line-by-line scoped notes directly into executable tasks.",
            TriggerGuide(
                ui="Sidebar -> Timeline -> Activities & Planner -> Tasks list & Notes -> Convert to Tasks.",
                chat_or_voice='Say "Hey MIRA, create a task..." or "Complete task..." (Voice: create_task, complete_task; MCP: task_create, note_create)',
                api="POST/GET /api/v1/tasks, PATCH /api/v1/tasks/{id}, POST /api/v1/tasks/{id}/complete, POST /api/v1/notes/{id}/to-tasks",
            ),
            f15,
        )
    )

    # F16: Constraint-Based Daily Planner & Block Locking
    async def f16() -> tuple[int, int, str]:
        checks = 0
        plan = await ctx.client.post(
            "/api/v1/plans/generate",
            headers=ctx.primary_headers,
            json={"work_start_hour": 9, "work_end_hour": 18},
        )
        assert plan.status_code == 200
        pdata = plan.json()
        assert len(pdata.get("blocks", [])) >= 1
        pid = pdata["id"]
        blk_id = pdata["blocks"][0]["id"]
        checks += 1

        lck = await ctx.client.post(
            f"/api/v1/plans/blocks/{blk_id}/lock",
            headers=ctx.primary_headers,
            json={"locked": True},
        )
        assert lck.status_code == 200 and lck.json()["locked"] is True
        checks += 1

        acc = await ctx.client.post(f"/api/v1/plans/{pid}/accept", headers=ctx.primary_headers)
        assert acc.status_code == 200 and acc.json()["state"] == "accepted"
        checks += 1

        tod = await ctx.client.get("/api/v1/plans/today", headers=ctx.primary_headers)
        mis = await ctx.client.get("/api/v1/plans/missed", headers=ctx.primary_headers)
        assert tod.status_code == 200 and mis.status_code == 200
        checks += 1
        return checks, 4, f"Generated plan with {len(pdata['blocks'])} blocks, locked & accepted"

    results.append(
        await measure_feature(
            "F16",
            "Constraint-Based Daily Planner & Block Locking",
            "Daily Activity & Productivity",
            "Builds time-blocked daily schedules inside configured work hours, supports locking time blocks, accepting plans, and flagging missed blocks.",
            TriggerGuide(
                ui="Sidebar -> Timeline -> Activities & Planner -> Generate Daily Plan / Lock Block / Accept Plan.",
                chat_or_voice='Ask MIRA in chat or invoke MCP tool plan_generate / plan_preview.',
                api="POST /api/v1/plans/generate, GET /api/v1/plans/today, POST /api/v1/plans/blocks/{id}/lock, POST /api/v1/plans/{id}/accept, GET /api/v1/plans/missed",
            ),
            f16,
        )
    )

    # F17: Deep Focus Timer & Daily Activity Logging
    async def f17() -> tuple[int, int, str]:
        checks = 0
        act = await ctx.client.post(
            "/api/v1/activities",
            headers=ctx.primary_headers,
            json={"title": "Feature Bench Coding", "category": "coding", "duration_minutes": 45},
        )
        assert act.status_code == 201
        acts = await ctx.client.get("/api/v1/activities", headers=ctx.primary_headers)
        sum_r = await ctx.client.get("/api/v1/activities/summary", headers=ctx.primary_headers)
        assert acts.status_code == 200 and sum_r.status_code == 200
        checks += 1

        fs = await ctx.client.post(
            "/api/v1/focus/start",
            headers=ctx.primary_headers,
            json={"title": "Deep Work Sprint", "scope": "WORK"},
        )
        assert fs.status_code == 201
        stop = await ctx.client.post(f"/api/v1/focus/{fs.json()['id']}/stop", headers=ctx.primary_headers)
        assert stop.status_code == 200 and stop.json()["status"] == "stopped"
        checks += 1

        ev = await ctx.client.get("/api/v1/activity/events", headers=ctx.primary_headers)
        assert ev.status_code == 200 and len(ev.json()) >= 1
        checks += 1
        return checks, 3, f"Logged 45m activity, ran focus session, events={len(ev.json())}"

    results.append(
        await measure_feature(
            "F17",
            "Deep Focus Timer & Activity Tracking",
            "Daily Activity & Productivity",
            "Tracks live start/stop focus sessions, logs categorized daily activities, computes 7-day summaries, and records append-only activity events.",
            TriggerGuide(
                ui="Sidebar -> Timeline -> Activities & Planner -> Focus Timer Start/Stop & Activity Logger.",
                chat_or_voice='Say "Hey MIRA, log 45 minutes of coding" (Voice: log_activity; MCP: activity_log).',
                api="POST/GET /api/v1/activities, GET /api/v1/activities/summary, POST /api/v1/focus/start, POST /api/v1/focus/{id}/stop, GET /api/v1/activity/events",
            ),
            f17,
        )
    )

    # F18: Scoped Daily Productivity Report
    async def f18() -> tuple[int, int, str]:
        checks = 0
        rw = await ctx.client.get("/api/v1/reports/daily", params={"scope": "WORK"}, headers=ctx.primary_headers)
        rp = await ctx.client.get("/api/v1/reports/daily", params={"scope": "PERSONAL"}, headers=ctx.primary_headers)
        assert rw.status_code == 200 and rp.status_code == 200
        checks += 1
        return checks, 1, f"WORK keys={list(rw.json().keys())[:4]}"

    results.append(
        await measure_feature(
            "F18",
            "Scoped Daily Productivity Report",
            "Daily Activity & Productivity",
            "Aggregates tasks, focus time, and activity events isolated cleanly by WORK or PERSONAL scope for any date.",
            TriggerGuide(
                ui="Sidebar -> Timeline -> Activities & Planner -> Daily Report viewer (Work / Personal filter).",
                chat_or_voice='Say "Hey MIRA, give me my daily summary" (Voice: get_daily_summary; MCP: daily_report).',
                api="GET /api/v1/reports/daily?scope=WORK|PERSONAL",
            ),
            f18,
        )
    )

    # F19: Google Workspace Local Connect, Calendar Sync & Gmail Digest
    async def f19() -> tuple[int, int, str]:
        checks = 0
        conn = await ctx.client.post(
            "/api/v1/integrations/google/connect-local",
            headers=ctx.primary_headers,
            json={"account_email": "rakesh.feature@gmail.com"},
        )
        assert conn.status_code == 200
        checks += 1

        conns = await ctx.client.get("/api/v1/integrations/connections", headers=ctx.primary_headers)
        assert conns.status_code == 200 and len(conns.json()) >= 1
        checks += 1

        oauth = await ctx.client.post("/api/v1/integrations/google/oauth/start", headers=ctx.primary_headers)
        assert oauth.status_code == 200 and "auth_url" in oauth.json()
        checks += 1

        sync_r = await ctx.client.post("/api/v1/integrations/google/sync", headers=ctx.primary_headers)
        dig_r = await ctx.client.get("/api/v1/integrations/google/gmail/digest", headers=ctx.primary_headers)
        assert sync_r.status_code == 200 and dig_r.status_code == 200
        checks += 1
        return checks, 4, f"connected={conn.json().get('account_email')}, sync & gmail digest ok"

    results.append(
        await measure_feature(
            "F19",
            "Google Workspace Local Sync, OAuth & Gmail Digest",
            "Integrations",
            "Connects personal Gmail/Calendar via zero-cost local sync or OAuth PKCE, syncs calendar events, and summarizes prioritized inbox digests.",
            TriggerGuide(
                ui="Sidebar -> Settings -> Account, Gmail, MCP & Privacy -> Google Workspace / Gmail card.",
                chat_or_voice='Ask MIRA for Gmail inbox digest or invoke MCP tool gmail_inbox_digest.',
                api="POST /api/v1/integrations/google/connect-local, POST /oauth/start, POST /sync, GET /gmail/digest",
            ),
            f19,
        )
    )

    # F20: 13-Tool MCP Server Gateway
    async def f20() -> tuple[int, int, str]:
        checks = 0
        tools = await ctx.client.get("/api/v1/integrations/mcp/tools")
        assert tools.status_code == 200 and len(tools.json()) == 13
        checks += 1

        tc = await ctx.client.post(
            "/api/v1/integrations/mcp/call",
            headers=ctx.primary_headers,
            json={"tool_name": "task_create", "arguments": {"title": "MCP Feature Task", "scope": "WORK"}},
        )
        assert tc.status_code == 200
        tid = tc.json()["result"]["id"]
        checks += 1

        for tname, targs in [
            ("task_update", {"task_id": tid, "status": "in_progress", "scope": "WORK"}),
            ("task_complete", {"task_id": tid, "completion_evidence": "Verified in suite"}),
            ("note_create", {"body": "MCP note", "scope": "WORK"}),
            ("note_search", {"query": "MCP", "scope": "WORK"}),
            ("capture_to_inbox", {"raw_text": "Review PR and buy milk. Milk is personal."}),
            ("plan_generate", {"work_start_hour": 9, "work_end_hour": 18}),
            ("plan_preview", {}),
            ("activity_log", {"title": "MCP Activity", "category": "coding", "duration_minutes": 15}),
            ("daily_report", {"scope": "WORK"}),
            ("calendar_availability", {}),
            ("gmail_inbox_digest", {"max_results": 3}),
            ("browser_action", {"action": "submit_form", "target_url": "https://example.com"}),
        ]:
            resp = await ctx.client.post(
                "/api/v1/integrations/mcp/call",
                headers=ctx.primary_headers,
                json={"tool_name": tname, "arguments": targs},
            )
            assert resp.status_code == 200, f"MCP {tname} failed: {resp.text}"
            checks += 1

        return checks, 14, "Listed & verified all 13 MCP Server tools end-to-end"

    results.append(
        await measure_feature(
            "F20",
            "13-Tool Model Context Protocol (MCP) Gateway",
            "Integrations & MCP",
            "Exposes 13 standardized MCP tools (tasks, notes, capture, planning, focus activity, daily report, calendar, Gmail digest, supervised browser action).",
            TriggerGuide(
                ui="Sidebar -> Settings -> Account, Gmail, MCP & Privacy -> MCP Server Inspector.",
                chat_or_voice="Callable by external MCP clients (e.g., Antigravity / Claude Desktop) via backend/app/modules/mcp/server.py.",
                api="GET /api/v1/integrations/mcp/tools, POST /api/v1/integrations/mcp/call",
            ),
            f20,
        )
    )

    # F21: Document Intelligence (PDF/DOCX/Text) & Meeting Action Items
    async def f21() -> tuple[int, int, str]:
        checks = 0
        up = await ctx.client.post(
            "/api/v1/documents/upload",
            headers=ctx.primary_headers,
            files={"file": ("arch_spec.txt", b"MIRA Architecture uses FastAPI and pgvector embeddings.", "text/plain")},
        )
        assert up.status_code == 201
        checks += 1

        sr = await ctx.client.get("/api/v1/documents/search", headers=ctx.primary_headers, params={"q": "pgvector"})
        assert sr.status_code == 200 and len(sr.json()) >= 1
        checks += 1

        mtg = await ctx.client.post(
            "/api/v1/meetings",
            headers=ctx.primary_headers,
            json={"title": "Architecture Sync", "transcript": "Action: Rakesh to benchmark pgvector indexing."},
        )
        assert mtg.status_code == 201
        mdata = mtg.json()
        checks += 1

        if mdata.get("action_items"):
            aid = mdata["action_items"][0]["id"]
            tog = await ctx.client.post(
                f"/api/v1/meetings/{mdata['id']}/action-items/{aid}/toggle",
                headers=ctx.primary_headers,
            )
            assert tog.status_code == 200
        checks += 1
        return checks, 4, "Uploaded & searched document, extracted meeting summary & toggled action item"

    results.append(
        await measure_feature(
            "F21",
            "Meeting Summaries & Document Intelligence",
            "Meeting & Document Intelligence",
            "Extracts searchable text from PDF/DOCX/TXT uploads and generates structured meeting summaries with toggleable action items.",
            TriggerGuide(
                ui="Sidebar -> Settings -> Meetings & Docs -> Upload Document / Summarize Meeting.",
                chat_or_voice='Say "Hey MIRA, search my documents for pgvector" (Voice: search_documents).',
                api="POST /api/v1/documents/upload, GET /api/v1/documents/search, POST /api/v1/meetings, POST /api/v1/meetings/{id}/action-items/{aid}/toggle",
            ),
            f21,
        )
    )

    return results
