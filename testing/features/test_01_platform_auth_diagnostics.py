"""Feature tests F01-F03: Platform Health, Authentication & Read-Only Diagnostics."""

from __future__ import annotations

import asyncio

from testing.features.common import FeatureContext, FeatureResult, TriggerGuide, measure_feature


async def run_features(ctx: FeatureContext) -> list[FeatureResult]:
    results: list[FeatureResult] = []

    # F01: System Health & 10-Module Registry
    async def f01() -> tuple[int, int, str]:
        checks = 0
        h = await ctx.client.get("/api/v1/health")
        assert h.status_code == 200 and h.json().get("status") == "ok"
        checks += 1
        m = await ctx.client.get("/api/v1/modules")
        mods = m.json()
        assert m.status_code == 200 and len(mods) == 10
        assert all(item["status"] == "active" for item in mods)
        checks += 1
        return checks, 2, f"db={h.json().get('database_backend')}, active_modules={len(mods)}"

    results.append(
        await measure_feature(
            "F01",
            "System Health & Active Module Registry",
            "Core Platform",
            "Reports backend readiness, database backend, LiveKit/Gemini configuration, and all 10 active MIRA PRD modules.",
            TriggerGuide(
                ui="Open MIRA Overview -> Live status pill at top bar & 'About MIRA' showcase modal.",
                chat_or_voice="Ask: 'What modules are active?' or check system readiness banner.",
                api="GET /api/v1/health, GET /api/v1/modules",
            ),
            f01,
        )
    )

    # F02: User Registration, Argon2 Login & JWT Profile
    async def f02() -> tuple[int, int, str]:
        checks = 0
        email = "feature.auth@mira.ai"
        reg = await ctx.client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": "StrongPassword123!", "full_name": "Feature Auth User"},
        )
        assert reg.status_code == 201 and reg.json().get("access_token")
        checks += 1
        login = await ctx.client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "StrongPassword123!"},
        )
        assert login.status_code == 200 and login.json().get("access_token")
        checks += 1
        token = login.json()["access_token"]
        me = await ctx.client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200 and me.json()["email"] == email
        checks += 1
        return checks, 3, f"registered+logged in {email} via JWT + Argon2"

    results.append(
        await measure_feature(
            "F02",
            "User Registration, Login & JWT Session",
            "Auth & Security",
            "Creates isolated user accounts hashed with Argon2 and issues Bearer JWT tokens scoped per user across all APIs.",
            TriggerGuide(
                ui="Sidebar -> Settings -> Account, Gmail, MCP & Privacy -> Sign In / Register card.",
                chat_or_voice="N/A (authenticates Chat & Voice sessions via Bearer JWT).",
                api="POST /api/v1/auth/register, POST /api/v1/auth/login, GET /api/v1/auth/me",
            ),
            f02,
        )
    )

    # F03: Read-Only Source Code Diagnostics
    async def f03() -> tuple[int, int, str]:
        checks = 0
        s = await ctx.client.post(
            "/api/v1/diagnostics/search",
            headers=ctx.primary_headers,
            json={"query": "check_due_reminders", "folder": "backend"},
        )
        assert s.status_code == 200 and len(s.json().get("matches", [])) >= 1
        checks += 1
        r = await ctx.client.post(
            "/api/v1/diagnostics/read",
            headers=ctx.primary_headers,
            json={"path": "backend/app/modules/reminders/service.py", "start_line": 1, "end_line": 35},
        )
        assert r.status_code == 200 and "content" in r.json()
        checks += 1
        ins = await ctx.client.post(
            "/api/v1/diagnostics/inspect",
            headers=ctx.primary_headers,
            json={"issue": "why didn't my 3pm reminder fire?"},
        )
        assert ins.status_code == 200 and ins.json().get("read_only") is True
        checks += 1
        return checks, 3, f"matches={len(s.json().get('matches', []))}, read_only={ins.json().get('read_only')}"

    results.append(
        await measure_feature(
            "F03",
            "Read-Only Source Code Diagnostics",
            "Diagnostics",
            "Searches and reads MIRA source code to diagnose bugs (e.g., missed reminders) with strict read-only guardrails—never modifies files.",
            TriggerGuide(
                ui="Sidebar -> Voice -> Chat panel -> ask MIRA why an issue happened in source code.",
                chat_or_voice='Ask or say "Hey MIRA, inspect the codebase for why my 3pm reminder failed without modifying files." (Voice: diagnose_codebase_issue / search_codebase / read_code_file)',
                api="POST /api/v1/diagnostics/search, POST /api/v1/diagnostics/read, POST /api/v1/diagnostics/inspect",
            ),
            f03,
        )
    )

    return results


if __name__ == "__main__":
    from httpx import ASGITransport, AsyncClient
    from testing.features.common import FEATURE_DB_PATH, configure_isolated_test_env

    from app.core.config import get_settings
    from app.core.database import init_db
    from app.main import app

    configure_isolated_test_env(FEATURE_DB_PATH)

    async def _main() -> None:
        get_settings.cache_clear()
        await init_db()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            r1 = await client.post("/api/v1/auth/register", json={"email": "standalone01@mira.ai", "password": "StrongPassword123!", "full_name": "Standalone"})
            h1 = {"Authorization": f"Bearer {r1.json()['access_token']}"}
            await run_features(FeatureContext(client=client, primary_headers=h1, secondary_headers=h1))

    asyncio.run(_main())
