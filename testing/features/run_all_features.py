"""Master Sequential Feature-by-Feature Runner (F01 -> F35).

Executes every MIRA feature one by one against an isolated database + live Next.js/Chromium
instance, records exact latency (ms) and checks passed, and outputs:
- testing/features/FEATURE_REPORT.md
- testing/features/feature_results.json

Run from backend/ with the project virtualenv:
    cd d:\\InfoServices\\POC\\MIRA\\backend
    .venv\\Scripts\\python.exe ..\\testing\\features\\run_all_features.py
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from testing.features.common import (
    FEATURE_DB_PATH,
    FEATURES_DIR,
    FeatureContext,
    FeatureResult,
    configure_isolated_test_env,
    render_feature_report_md,
    result_to_dict,
)


async def run_all_features() -> int:
    configure_isolated_test_env(FEATURE_DB_PATH)

    from httpx import ASGITransport, AsyncClient
    from testing.features import (
        test_01_platform_auth_diagnostics,
        test_02_voice_chat_multilingual,
        test_03_memory_privacy,
        test_04_productivity_planning_integrations,
        test_05_career_interviews_learning,
        test_06_delivery_automation_scheduling_insights,
        test_07_live_ui_verification,
    )

    from app.core.config import get_settings
    from app.core.database import engine, init_db
    from app.main import app
    if FEATURE_DB_PATH.exists():
        FEATURE_DB_PATH.unlink()
    get_settings.cache_clear()
    await init_db()

    all_results: list[FeatureResult] = []

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Bootstrap isolated primary & secondary test users before sequential feature checks
        r1 = await client.post(
            "/api/v1/auth/register",
            json={"email": "features.primary@mira.ai", "password": "StrongPassword123!", "full_name": "Feature Primary"},
        )
        assert r1.status_code == 201, f"Primary bootstrap failed: {r1.text}"
        r2 = await client.post(
            "/api/v1/auth/register",
            json={"email": "features.secondary@mira.ai", "password": "StrongPassword123!", "full_name": "Feature Secondary"},
        )
        assert r2.status_code == 201, f"Secondary bootstrap failed: {r2.text}"

        ctx = FeatureContext(
            client=client,
            primary_headers={"Authorization": f"Bearer {r1.json()['access_token']}"},
            secondary_headers={"Authorization": f"Bearer {r2.json()['access_token']}"},
            primary_user=r1.json()["user"],
        )

        for mod in (
            test_01_platform_auth_diagnostics,
            test_02_voice_chat_multilingual,
            test_03_memory_privacy,
            test_04_productivity_planning_integrations,
            test_05_career_interviews_learning,
            test_06_delivery_automation_scheduling_insights,
        ):
            mod_results = await mod.run_features(ctx)
            all_results.extend(mod_results)

    await engine.dispose()

    # Live Playwright + Next.js full UI check as F35
    ui_res = await test_07_live_ui_verification.run_ui_feature()
    all_results.append(ui_res)

    total_ms = round(sum(r.duration_ms for r in all_results), 2)
    passed_count = sum(1 for r in all_results if r.passed)
    total_count = len(all_results)

    report_md = render_feature_report_md(all_results, total_ms)
    (FEATURES_DIR / "FEATURE_REPORT.md").write_text(report_md, encoding="utf-8")
    (FEATURES_DIR / "feature_results.json").write_text(
        json.dumps(
            {
                "passed": passed_count,
                "total": total_count,
                "total_duration_ms": total_ms,
                "features": [result_to_dict(r) for r in all_results],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    print(f"\nMIRA Feature Suite Complete: {passed_count}/{total_count} features passed (total={total_ms:.2f} ms)")
    return 0 if passed_count == total_count else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(run_all_features()))
