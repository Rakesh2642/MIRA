"""Feature tests F08-F13: Personal Memory v2, Conflicts, Episodes, Research & Privacy."""

from __future__ import annotations

from testing.features.common import FeatureContext, FeatureResult, TriggerGuide, measure_feature


async def run_features(ctx: FeatureContext) -> list[FeatureResult]:
    results: list[FeatureResult] = []
    conv_id = ctx.shared_state["conv_id"]

    # F08: Memory v2 CRUD & Hybrid Lexical + RRF Search
    async def f08() -> tuple[int, int, str]:
        checks = 0
        m = await ctx.client.post(
            "/api/v1/memories",
            headers=ctx.primary_headers,
            json={"content": "Prefer pgvector HNSW cosine distance", "category": "tech"},
        )
        assert m.status_code == 201
        mid = m.json()["id"]
        checks += 1

        upd = await ctx.client.patch(
            f"/api/v1/memories/{mid}",
            headers=ctx.primary_headers,
            json={"content": "Prefer pgvector HNSW cosine distance with halfvec"},
        )
        assert upd.status_code == 200
        checks += 1

        sr = await ctx.client.get(
            "/api/v1/memories/search",
            headers=ctx.primary_headers,
            params={"q": "pgvector HNSW"},
        )
        assert sr.status_code == 200 and len(sr.json()) >= 1
        checks += 1

        kv = await ctx.client.put(
            "/api/v1/preferences",
            headers=ctx.primary_headers,
            json={"key": "digest", "value": "morning"},
        )
        assert kv.status_code == 200
        checks += 1

        d = await ctx.client.delete(f"/api/v1/memories/{mid}", headers=ctx.primary_headers)
        assert d.status_code == 200
        checks += 1
        return checks, 5, "Created, patched, RRF-searched, saved KV preference, and deleted memory"

    results.append(
        await measure_feature(
            "F08",
            "Governed Memory CRUD & Hybrid Semantic Search",
            "Personal Memory & Knowledge",
            "Stores, searches (hybrid lexical + RRF), updates, and deletes structured personal/technical memories and key-value preferences.",
            TriggerGuide(
                ui="Sidebar -> Memory -> Search bar / Add Memory card / Key-Value Preferences.",
                chat_or_voice='Say "Hey MIRA, remember that I prefer pgvector" or "What do I remember about pgvector?"',
                api="POST /api/v1/memories, GET /api/v1/memories/search, PATCH/DELETE /api/v1/memories/{id}, PUT /api/v1/preferences",
            ),
            f08,
        )
    )

    # F09: Sensitivity Gate, Candidate Approval & Archive
    async def f09() -> tuple[int, int, str]:
        checks = 0
        await ctx.client.post(
            "/api/v1/chat",
            headers=ctx.primary_headers,
            json={"message": "My API key is sk-test999888777666", "conversation_id": conv_id},
        )
        cands = await ctx.client.get(
            "/api/v1/memories",
            headers=ctx.primary_headers,
            params={"status": "candidate"},
        )
        assert cands.status_code == 200 and len(cands.json()) >= 1
        cid = cands.json()[0]["id"]
        checks += 1

        app_r = await ctx.client.post(f"/api/v1/memories/{cid}/approve", headers=ctx.primary_headers)
        assert app_r.status_code == 200 and app_r.json()["status"] == "active"
        checks += 1

        arc_r = await ctx.client.post(f"/api/v1/memories/{cid}/archive", headers=ctx.primary_headers)
        assert arc_r.status_code == 200 and arc_r.json()["status"] == "archived"
        checks += 1
        return checks, 3, f"Sensitive secret held -> approved -> archived ({cid[:8]}...)"

    results.append(
        await measure_feature(
            "F09",
            "Sensitivity Gate, Candidate Approval & Archive",
            "Personal Memory & Knowledge",
            "Automatically holds secrets/tokens as 'candidate' memories until the user explicitly approves or archives them.",
            TriggerGuide(
                ui="Sidebar -> Memory -> Candidate Queue -> Approve or Archive button.",
                chat_or_voice='Mention any sensitive token in chat; review pending candidates in Memory Vault.',
                api="GET /api/v1/memories?status=candidate, POST /api/v1/memories/{id}/approve, POST /api/v1/memories/{id}/archive",
            ),
            f09,
        )
    )

    # F10: Contradiction Conflict Detection, Resolution & Versioning + Cross-User Isolation
    async def f10() -> tuple[int, int, str]:
        checks = 0
        await ctx.client.post(
            "/api/v1/chat",
            headers=ctx.primary_headers,
            json={"message": "We use PostgreSQL for our MIRA backend database", "conversation_id": conv_id},
        )
        await ctx.client.post(
            "/api/v1/chat",
            headers=ctx.primary_headers,
            json={"message": "Actually I switched to SQLite for local dev storage", "conversation_id": conv_id},
        )
        confs = await ctx.client.get("/api/v1/memories/conflicts/open", headers=ctx.primary_headers)
        assert confs.status_code == 200 and len(confs.json()) >= 1
        conf_id = confs.json()[0]["id"]
        cand_id = confs.json()[0]["candidate"]["id"]
        checks += 1

        res = await ctx.client.post(
            f"/api/v1/memories/conflicts/{conf_id}/resolve",
            headers=ctx.primary_headers,
            json={"resolution": "resolved_use_new"},
        )
        assert res.status_code == 200
        checks += 1

        corr = await ctx.client.post(
            f"/api/v1/memories/{cand_id}/corrections",
            headers=ctx.primary_headers,
            json={"content": "SQLite locally, PostgreSQL+pgvector in production", "reason": "clarified"},
        )
        assert corr.status_code == 200
        checks += 1

        iso = await ctx.client.get(f"/api/v1/memories/{cand_id}", headers=ctx.secondary_headers)
        assert iso.status_code == 404
        checks += 1
        return checks, 4, "Detected contradiction -> resolved -> created version correction -> enforced 404 cross-user isolation"

    results.append(
        await measure_feature(
            "F10",
            "Memory Conflict Detection, Revision Ledger & Isolation",
            "Personal Memory & Knowledge",
            "Detects contradicting facts, queues conflict resolution, preserves append-only version history on edits, and isolates records per user.",
            TriggerGuide(
                ui="Sidebar -> Memory -> Open Conflicts panel -> Choose Old / Use New -> Correction Form.",
                chat_or_voice='Tell MIRA an updated fact (e.g., "Actually I switched to SQLite") to open a conflict.',
                api="GET /api/v1/memories/conflicts/open, POST /api/v1/memories/conflicts/{id}/resolve, POST /api/v1/memories/{id}/corrections",
            ),
            f10,
        )
    )

    # F11: Episodic Timeline, Routines & Consolidation
    async def f11() -> tuple[int, int, str]:
        checks = 0
        ep = await ctx.client.get("/api/v1/episodes", headers=ctx.primary_headers)
        assert ep.status_code == 200
        checks += 1
        rt = await ctx.client.get("/api/v1/routines", headers=ctx.primary_headers)
        assert rt.status_code == 200
        checks += 1
        ctx_proj = await ctx.client.get(f"/api/v1/conversations/{conv_id}/context", headers=ctx.primary_headers)
        assert ctx_proj.status_code == 200
        checks += 1
        con = await ctx.client.post("/api/v1/consolidation/run", headers=ctx.primary_headers)
        assert con.status_code == 200
        checks += 1
        return checks, 4, f"episodes={len(ep.json())}, routines={len(rt.json())}, consolidation=ok"

    results.append(
        await measure_feature(
            "F11",
            "Episodic Memory, Routine Detection & Consolidation",
            "Personal Memory & Knowledge",
            "Projects live WorkingContext per conversation, records timestamped episodic highlights, detects repeated routines, and consolidates episodes.",
            TriggerGuide(
                ui="Sidebar -> Memory -> Episodic & Consolidation cards -> Run Consolidation.",
                chat_or_voice="Maintained automatically during chat turns and surfaced into WorkingContext.",
                api="GET /api/v1/episodes, GET /api/v1/routines, GET /api/v1/conversations/{id}/context, POST /api/v1/consolidation/run",
            ),
            f11,
        )
    )

    # F12: Trust-Tiered Deep Research Jobs
    async def f12() -> tuple[int, int, str]:
        checks = 0
        job = await ctx.client.post(
            "/api/v1/research/jobs",
            headers=ctx.primary_headers,
            json={
                "topic": "pgvector",
                "question": "How does pgvector index vectors?",
                "supplied_sources": [
                    {
                        "title": "pgvector repo",
                        "href": "https://github.com/pgvector/pgvector",
                        "body": "pgvector supports HNSW and IVFFlat indexes.",
                    }
                ],
            },
        )
        assert job.status_code == 201
        jid = job.json()["job"]["id"]
        checks += 1
        lst = await ctx.client.get("/api/v1/research/jobs", headers=ctx.primary_headers)
        assert lst.status_code == 200 and any(j["id"] == jid for j in lst.json())
        checks += 1
        det = await ctx.client.get(f"/api/v1/research/jobs/{jid}", headers=ctx.primary_headers)
        assert det.status_code == 200 and len(det.json().get("sources", [])) >= 1
        checks += 1
        return checks, 3, f"research_job={jid[:8]}..., sources={len(det.json().get('sources', []))}"

    results.append(
        await measure_feature(
            "F12",
            "Trust-Tiered Deep Research Jobs",
            "Personal Memory & Knowledge",
            "Runs web/source-backed research jobs, scores source trust tiers, and stores verified claims linked to citations.",
            TriggerGuide(
                ui="Sidebar -> Memory -> Deep Research card -> Submit topic/question.",
                chat_or_voice='Ask "Hey MIRA, search the web for pgvector indexing best practices." (Voice: search_web)',
                api="POST /api/v1/research/jobs, GET /api/v1/research/jobs, GET /api/v1/research/jobs/{id}",
            ),
            f12,
        )
    )

    # F13: Privacy Export & Cascading Data Deletion
    async def f13() -> tuple[int, int, str]:
        checks = 0
        exp1 = await ctx.client.post("/api/v1/privacy/export", headers=ctx.primary_headers)
        assert exp1.status_code == 200
        checks += 1
        exp2 = await ctx.client.post("/api/v1/export", headers=ctx.primary_headers)
        assert exp2.status_code == 200
        checks += 1

        # Verify cascading deletion cleanly on secondary isolated user
        await ctx.client.post(
            "/api/v1/memories",
            headers=ctx.secondary_headers,
            json={"content": "Temp secret to wipe", "category": "temp"},
        )
        del_r = await ctx.client.post(
            "/api/v1/privacy/delete",
            headers=ctx.secondary_headers,
            json={"scope": "all"},
        )
        assert del_r.status_code == 200
        after_m = await ctx.client.get("/api/v1/memories", headers=ctx.secondary_headers)
        assert after_m.status_code == 200 and len(after_m.json()) == 0
        checks += 1
        return checks, 3, "Verified full JSON export and complete privacy data wipe on isolated account"

    results.append(
        await measure_feature(
            "F13",
            "Privacy Consent, JSON Export & Full Data Deletion",
            "Privacy & Governance",
            "Manages granular privacy consents, exports full structured JSON archives of user data, and performs cascading deletion across all user tables.",
            TriggerGuide(
                ui="Sidebar -> Settings -> Account, Gmail, MCP & Privacy -> Export My Data / Delete All Data.",
                chat_or_voice="Triggered through Settings privacy controls.",
                api="GET/PUT /api/v1/privacy/consent, POST /api/v1/privacy/export, POST /api/v1/export, POST /api/v1/privacy/delete",
            ),
            f13,
        )
    )

    return results
