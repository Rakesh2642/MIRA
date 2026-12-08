"""Feature tests F28-F34: AI Delivery Copilot, Supervised Browser, IST Scheduling & AI Insights."""

from __future__ import annotations

from testing.features.common import FeatureContext, FeatureResult, TriggerGuide, measure_feature


async def run_features(ctx: FeatureContext) -> list[FeatureResult]:
    results: list[FeatureResult] = []

    # F28: AI Delivery Copilot (Projects, GitHub Sync, Assignment, Docs & Code Assist)
    async def f28() -> tuple[int, int, str]:
        checks = 0
        proj = await ctx.client.post(
            "/api/v1/projects",
            headers=ctx.primary_headers,
            json={"name": "Checkout Revamp"},
        )
        assert proj.status_code == 201
        pid = proj.json()["id"]
        checks += 1

        ms = await ctx.client.post(
            f"/api/v1/projects/{pid}/milestones",
            headers=ctx.primary_headers,
            json={"title": "Payment API UAT"},
        )
        assert ms.status_code == 201
        ms_id = ms.json()["milestones"][0]["id"]
        await ctx.client.post(f"/api/v1/projects/{pid}/milestones/{ms_id}/toggle", headers=ctx.primary_headers)
        checks += 1

        task = await ctx.client.post(
            "/api/v1/tasks",
            headers=ctx.primary_headers,
            json={"title": "PAY-123 Idempotency fix", "project_id": pid, "scope": "WORK", "priority": "high"},
        )
        assert task.status_code == 201
        tid = task.json()["id"]

        await ctx.client.put(
            "/api/v1/projects/team",
            headers=ctx.primary_headers,
            json={"name": "Ananya", "role": "Backend Lead", "skills": ["python", "payments"], "max_capacity": 5, "current_load": 1},
        )
        rec = await ctx.client.post(f"/api/v1/projects/{pid}/tasks/{tid}/recommend-assignee", headers=ctx.primary_headers)
        assert rec.status_code == 200
        dec = await ctx.client.post(
            f"/api/v1/projects/recommendations/{rec.json()['id']}/decide",
            headers=ctx.primary_headers,
            json={"approved": True},
        )
        assert dec.status_code == 200
        checks += 1

        gh = await ctx.client.post(
            f"/api/v1/projects/{pid}/github/events",
            headers=ctx.primary_headers,
            json={"event_type": "pull_request.closed", "pr_number": 123, "title": "PAY-123 Refund idempotency", "merged": True, "ci_status": "passing"},
        )
        intel = await ctx.client.get(f"/api/v1/projects/{pid}/intelligence", headers=ctx.primary_headers)
        assert gh.status_code == 200 and intel.status_code == 200
        checks += 1

        st = await ctx.client.post(f"/api/v1/projects/{pid}/status-update", headers=ctx.primary_headers, json={"audience": "executive"})
        doc = await ctx.client.post(f"/api/v1/projects/{pid}/docs/generate", headers=ctx.primary_headers, json={"doc_type": "api_docs", "focus_query": "projects"})
        ca = await ctx.client.post(f"/api/v1/projects/{pid}/code-assist", headers=ctx.primary_headers, json={"mode": "debug", "prompt": "500 duplicate refund"})
        qa = await ctx.client.post(f"/api/v1/projects/{pid}/ask", headers=ctx.primary_headers, json={"question": "What risks remain?"})
        aud = await ctx.client.get(f"/api/v1/projects/{pid}/audit", headers=ctx.primary_headers)
        assert all(r.status_code == 200 for r in [st, doc, ca, qa, aud])
        checks += 1
        return checks, 5, "Verified Project, Milestone, Team Assignment Approval, GitHub PR Sync, Status Update, Docs, Code Assist & Audit"

    results.append(
        await measure_feature(
            "F28",
            "AI Delivery Copilot (GitHub Sync, Assignment, Docs & Code Assist)",
            "Project & Delivery Management",
            "Links tasks, milestones, team capacity/skills, GitHub commits/PRs, repo-grounded docs, code debugging, executive status reports, and approval audit logs.",
            TriggerGuide(
                ui="Sidebar -> Timeline -> Projects -> Delivery Intelligence, Assignment, GitHub Sync, Docs & Code Assist tabs.",
                chat_or_voice='Say "Hey MIRA, give me a delivery update on Checkout Revamp" (Voice: get_project_delivery_update, ask_delivery_copilot).',
                api="POST/GET /api/v1/projects, /github/events, /tasks/{id}/recommend-assignee, /status-update, /docs/generate, /code-assist, /ask, /audit",
            ),
            f28,
        )
    )

    # F29: Smart Browser Automation (ego lite, Domain Allowlist & Approval Gates)
    async def f29() -> tuple[int, int, str]:
        checks = 0
        st = await ctx.client.get("/api/v1/automation/browser/status")
        assert st.status_code == 200 and st.json()["configured_engine"] == "ego_lite"
        checks += 1

        perm = await ctx.client.put(
            "/api/v1/automation/permissions/domains",
            headers=ctx.primary_headers,
            json={"domain": "supplier-feature.example", "permission_level": "supervised"},
        )
        assert perm.status_code == 200
        checks += 1

        task = await ctx.client.post(
            "/api/v1/automation/tasks",
            headers=ctx.primary_headers,
            json={"title": "Supplier Quote Form", "instruction": "Extract quote & prefill form", "mode": "supervised", "domains": ["supplier-feature.example"]},
        )
        assert task.status_code == 201
        tid = task.json()["id"]
        plan = await ctx.client.post(f"/api/v1/automation/tasks/{tid}/plan", headers=ctx.primary_headers)
        assert plan.status_code == 200
        checks += 1

        run = await ctx.client.post(f"/api/v1/automation/tasks/{tid}/runs", headers=ctx.primary_headers, json={})
        assert run.status_code == 200 and len(run.json()["approvals"]) >= 1
        rid = run.json()["run_id"]
        appr = run.json()["approvals"][0]
        checks += 1

        dec = await ctx.client.post(
            f"/api/v1/automation/approvals/{appr['approval_id']}/decision",
            headers=ctx.primary_headers,
            json={"decision": "approve", "action_fingerprint": appr["action_fingerprint"]},
        )
        art = await ctx.client.get(f"/api/v1/automation/runs/{rid}/artifacts", headers=ctx.primary_headers)
        tpl = await ctx.client.get("/api/v1/automation/templates", headers=ctx.primary_headers)
        aud = await ctx.client.get("/api/v1/automation/audit", headers=ctx.primary_headers)
        assert all(r.status_code == 200 for r in [dec, art, tpl, aud])
        checks += 1
        return checks, 5, f"ego_lite_exists={st.json()['executable_exists']}, approved hashed fingerprint & captured audit/artifacts"

    results.append(
        await measure_feature(
            "F29",
            "Supervised Smart Browser Automation (ego lite & Approval Gates)",
            "Smart Automation & Browser Control",
            "Generates policy-checked browser plans, pauses on sensitive submits/logins for exact-payload SHA-256 fingerprint approval, masks PII artifacts, and logs full audit trails.",
            TriggerGuide(
                ui="Sidebar -> Settings -> ego lite Automation -> Domain Permissions, Workflow Builder & Pending Approvals.",
                chat_or_voice='Say "Hey MIRA, open supplier portal and prepare quote form" (Voice: browser_control, run_supervised_browser_workflow).',
                api="GET /api/v1/automation/browser/status, PUT /permissions/domains, POST /tasks, /plan, /runs, /approvals/{id}/decision, GET /audit",
            ),
            f29,
        )
    )

    # F30: IST Natural-Language Scheduling, Snooze & RFC 5545 Recurrence
    async def f30() -> tuple[int, int, str]:
        checks = 0
        interp = await ctx.client.post(
            "/api/v1/assistant/interpret",
            headers=ctx.primary_headers,
            json={"message": "Remind me to review metrics every Monday and Wednesday at 7 PM"},
        )
        assert interp.status_code == 200 and "FREQ=" in interp.json().get("action", {}).get("rrule", "")
        checks += 1

        rem = await ctx.client.post(
            "/api/v1/reminders",
            headers=ctx.primary_headers,
            json={"title": "Teams Sync Call", "due_text": "3:00 p.m.", "timezone_iana": "Asia/Kolkata"},
        )
        assert rem.status_code == 201 and rem.json()["timezone_iana"] == "Asia/Kolkata"
        rid = rem.json()["id"]
        checks += 1

        due_check = await ctx.client.get("/api/v1/reminders/due", headers=ctx.primary_headers)
        assert due_check.status_code == 200
        snz = await ctx.client.post(
            f"/api/v1/reminders/{rid}/snooze",
            headers=ctx.primary_headers,
            json={"snooze_minutes": 15},
        )
        assert snz.status_code == 200
        checks += 1

        comp = await ctx.client.post(f"/api/v1/reminders/{rid}/complete", headers=ctx.primary_headers)
        assert comp.status_code == 200 and comp.json()["status"] == "completed"
        dele = await ctx.client.delete(f"/api/v1/reminders/{rid}", headers=ctx.primary_headers)
        assert dele.status_code == 200
        checks += 1
        return checks, 4, f"Parsed RRULE={interp.json()['action']['rrule']}, scheduled IST reminder, snoozed, completed & deleted"

    results.append(
        await measure_feature(
            "F30",
            "IST Clock Scheduling, RRULE Recurrence & Reminder Lifecycle",
            "Personal Scheduling & Reminders",
            "Parses IST natural-language dates/times (e.g., 3:00 p.m.) and RFC 5545 RRULE recurrences, with snooze, completion, and clean deletion.",
            TriggerGuide(
                ui="Sidebar -> Timeline -> Reminders -> NL Scheduler box, Snooze/Done/Delete buttons.",
                chat_or_voice='Say "Hey MIRA, remind me for Teams call at 3:00 p.m." (Voice: create_reminder, snooze_reminder_tool, complete_reminder, delete_reminder).',
                api="POST /api/v1/assistant/interpret, POST/GET/PATCH/DELETE /api/v1/reminders, POST /reminders/{id}/snooze|complete",
            ),
            f30,
        )
    )

    # F31: Calendar Availability, Event Proposals & Business-Day Follow-Ups
    async def f31() -> tuple[int, int, str]:
        checks = 0
        pref = await ctx.client.put(
            "/api/v1/scheduling/preferences",
            headers=ctx.primary_headers,
            json={"timezone": "Asia/Kolkata", "quiet_hours_start": "22:00", "quiet_hours_end": "07:00"},
        )
        assert pref.status_code == 200
        checks += 1

        avail = await ctx.client.post(
            "/api/v1/calendar/availability",
            headers=ctx.primary_headers,
            json={"duration_minutes": 30},
        )
        assert avail.status_code == 200 and len(avail.json().get("slots", [])) >= 1
        slot0 = avail.json()["slots"][0]
        checks += 1

        prop = await ctx.client.post(
            "/api/v1/calendar/events/proposals",
            headers=ctx.primary_headers,
            json={"title": "Design Review", "starts_at": slot0["start_utc"], "ends_at": slot0["end_utc"]},
        )
        assert prop.status_code == 201
        checks += 1

        fu = await ctx.client.post(
            "/api/v1/followups",
            headers=ctx.primary_headers,
            json={"title": "Vendor Proposal Check-in", "recipient": "vendor@example.com", "wait_business_days": 2},
        )
        assert fu.status_code == 201
        ev = await ctx.client.post(
            f"/api/v1/followups/{fu.json()['id']}/evaluate",
            headers=ctx.primary_headers,
            json={"force_deadline_elapsed": True},
        )
        apprs = await ctx.client.get("/api/v1/scheduling/approvals", headers=ctx.primary_headers)
        mets = await ctx.client.get("/api/v1/scheduling/metrics", headers=ctx.primary_headers)
        assert ev.status_code == 200 and apprs.status_code == 200 and mets.status_code == 200
        checks += 1
        return checks, 4, "Checked free/busy slots, drafted calendar proposal, evaluated follow-up & checked metrics"

    results.append(
        await measure_feature(
            "F31",
            "Calendar Availability, Event Proposals & Follow-Up Rules",
            "Personal Scheduling & Reminders",
            "Finds conflict-free calendar slots respecting quiet hours, drafts event proposals & business-day follow-up emails queued for user approval, and tracks delivery metrics.",
            TriggerGuide(
                ui="Sidebar -> Timeline -> Reminders -> Quiet Hours / Availability & Approvals sub-panels.",
                chat_or_voice='Ask "Hey MIRA, check my calendar availability for 30 minutes" (Voice: check_calendar_availability).',
                api="PUT /api/v1/scheduling/preferences, POST /calendar/availability, POST /calendar/events/proposals, POST /followups, GET /scheduling/approvals, GET /scheduling/metrics",
            ),
            f31,
        )
    )

    # F32: AI Insights Evidence-First Work Capture & Confirmation
    async def f32() -> tuple[int, int, str]:
        checks = 0
        wa = await ctx.client.post(
            "/api/v1/work-activities",
            headers=ctx.primary_headers,
            json={
                "summary": "Fixed SQLite lock timeout in worker; blocked waiting on DevOps staging secret",
                "outcome": "Verified locally in pytest",
                "evidence_class": "A",
            },
        )
        assert wa.status_code == 201
        wa_data = wa.json()["activity"]
        assert wa_data["verification_status"] == "unverified"
        ctx.shared_state["work_activity_id"] = wa_data["id"]
        checks += 1

        conf = await ctx.client.patch(
            f"/api/v1/work-activities/{wa_data['id']}",
            headers=ctx.primary_headers,
            json={"verification_status": "confirmed"},
        )
        assert conf.status_code == 200 and conf.json()["verification_status"] == "confirmed"
        checks += 1

        lst = await ctx.client.get("/api/v1/work-activities", headers=ctx.primary_headers)
        assert lst.status_code == 200 and any(row["id"] == wa_data["id"] for row in lst.json())
        assert wa.json().get("blocker_created_id") is not None
        checks += 1
        return checks, 3, f"Captured evidence-hashed work item & confirmed (blocker_id={str(wa.json().get('blocker_created_id'))[:8]}...)"

    results.append(
        await measure_feature(
            "F32",
            "Evidence-First Work Capture & Daily Confirmation",
            "AI Insights & Proactive Assistant",
            "Captures voice/manual work updates with SHA-256 content hashes and evidence classes A-E, auto-detects blockers, and requires user confirmation.",
            TriggerGuide(
                ui="Sidebar -> Timeline -> AI Insights -> Work Capture & Review tab.",
                chat_or_voice='Say "Hey MIRA, log my work update: fixed SQLite timeout; blocked on DevOps secret" (Voice: capture_work_update).',
                api="POST /api/v1/work-activities, GET /api/v1/work-activities, PATCH /api/v1/work-activities/{id}",
            ),
            f32,
        )
    )

    # F33: Explicit Blocker Lifecycle & Weighted Ranked Proactive Insights
    async def f33() -> tuple[int, int, str]:
        checks = 0
        blks = await ctx.client.get("/api/v1/blockers", headers=ctx.primary_headers)
        assert blks.status_code == 200 and len(blks.json()) >= 1
        bid = blks.json()[0]["id"]
        checks += 1

        ranked = await ctx.client.get("/api/v1/insights/ranked", headers=ctx.primary_headers)
        assert ranked.status_code == 200 and len(ranked.json()) >= 1
        top = ranked.json()[0]
        assert 0.0 < top["priority_score"] <= 100.0
        checks += 1

        fb = await ctx.client.post(
            f"/api/v1/insights/{top['id']}/feedback",
            headers=ctx.primary_headers,
            json={"action": "accept"},
        )
        assert fb.status_code == 200 and fb.json()["status"] == "accepted"
        checks += 1

        res_blk = await ctx.client.patch(
            f"/api/v1/blockers/{bid}",
            headers=ctx.primary_headers,
            json={"status": "resolved", "eta": "Resolved today"},
        )
        legacy = await ctx.client.get("/api/v1/insights", headers=ctx.primary_headers)
        assert res_blk.status_code == 200 and legacy.status_code == 200
        checks += 1
        return checks, 4, f"Ranked {len(ranked.json())} insights (top score={top['priority_score']}), accepted & resolved blocker"

    results.append(
        await measure_feature(
            "F33",
            "Explicit Blocker Lifecycle & Weighted Ranked Proactive Insights",
            "AI Insights & Proactive Assistant",
            "Separates true blockers (owner/ETA/cause/impact) from stale tasks, scores insights (0.35U + 0.30I + 0.20G + 0.15A), and learns from accept/dismiss/snooze feedback.",
            TriggerGuide(
                ui="Sidebar -> Timeline -> AI Insights -> Ranked Insights & Blockers tab.",
                chat_or_voice='Ask "Hey MIRA, what are my ranked proactive insights and blockers?"',
                api="GET /api/v1/blockers, PATCH /api/v1/blockers/{id}, GET /api/v1/insights/ranked, POST /insights/{id}/feedback, GET /api/v1/insights",
            ),
            f33,
        )
    )

    # F34: Grounded Achievement Claims & Versioned Weekly/Appraisal DOCX Reports
    async def f34() -> tuple[int, int, str]:
        checks = 0
        wa_id = ctx.shared_state["work_activity_id"]

        # Groundedness guard: ungrounded % claim starts disputed & confirmation is blocked until baseline/observed exist
        bad_cl = await ctx.client.post(
            "/api/v1/claims",
            headers=ctx.primary_headers,
            json={"title": "Ungrounded Boost", "claim_text": "Improved throughput by 45%", "evidence_ids": [wa_id]},
        )
        assert bad_cl.status_code == 201 and bad_cl.json()["verification_status"] == "disputed"
        bad_conf = await ctx.client.patch(
            f"/api/v1/claims/{bad_cl.json()['id']}",
            headers=ctx.primary_headers,
            json={"verification_status": "confirmed"},
        )
        assert bad_conf.status_code == 400
        checks += 1

        good_cl = await ctx.client.post(
            "/api/v1/claims",
            headers=ctx.primary_headers,
            json={
                "title": "Worker Stability",
                "claim_text": "Eliminated SQLite lock contention in background scheduler",
                "evidence_ids": [wa_id],
                "impact_metric": {"metric": "timeout_errors", "baseline": 4, "observed": 0},
            },
        )
        assert good_cl.status_code == 201
        conf_cl = await ctx.client.patch(
            f"/api/v1/claims/{good_cl.json()['id']}",
            headers=ctx.primary_headers,
            json={"verification_status": "confirmed"},
        )
        assert conf_cl.status_code == 200
        checks += 1

        wrep = await ctx.client.post(
            "/api/v1/reports/weekly/generate",
            headers=ctx.primary_headers,
            json={"timezone": "Asia/Kolkata"},
        )
        arep = await ctx.client.post(
            "/api/v1/reports/appraisal/generate",
            headers=ctx.primary_headers,
            json={"report_type": "quarterly", "timezone": "Asia/Kolkata"},
        )
        assert wrep.status_code == 201 and arep.status_code == 201
        wid = wrep.json()["id"]
        checks += 1

        wconf = await ctx.client.post(f"/api/v1/reports/{wid}/confirm", headers=ctx.primary_headers)
        wdoc = await ctx.client.get(f"/api/v1/reports/{wid}/export-docx", headers=ctx.primary_headers)
        assert wconf.status_code == 200 and wdoc.status_code == 200 and len(wdoc.content) > 500
        checks += 1
        return checks, 4, f"Rejected ungrounded metric, confirmed grounded claim, generated & exported Weekly DOCX ({len(wdoc.content)} bytes) + Appraisal report"

    results.append(
        await measure_feature(
            "F34",
            "Grounded Achievement Claims & Weekly/Appraisal DOCX Reports",
            "AI Insights & Proactive Assistant",
            "Blocks fabricated percentage/metric claims without baseline+observed evidence, builds versioned Weekly & Quarterly/Annual Appraisal reports, and exports Word (.docx).",
            TriggerGuide(
                ui="Sidebar -> Timeline -> AI Insights -> Weekly & Appraisal Reports / Achievement Claim Ledger tabs.",
                chat_or_voice='Say "Hey MIRA, generate my weekly work summary report" (Voice: generate_weekly_summary_report).',
                api="POST/PATCH /api/v1/claims, POST /api/v1/reports/weekly/generate, POST /reports/appraisal/generate, POST /reports/{id}/confirm, GET /reports/{id}/export-docx",
            ),
            f34,
        )
    )

    return results
