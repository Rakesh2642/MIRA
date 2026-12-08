"""Feature test F35: Live Full-Stack Browser UI Verification across All MIRA Sections & Tabs."""

from __future__ import annotations

import os
import socket
import subprocess
import time
from contextlib import suppress
from pathlib import Path

import httpx
from playwright.async_api import Route, async_playwright
from testing.features.common import (
    BACKEND_DIR,
    FEATURES_DIR,
    FRONTEND_DIR,
    FeatureResult,
    TriggerGuide,
    measure_feature,
)

UI_DB_PATH = FEATURES_DIR / "features_ui_test.db"
EGO_EXE = Path(r"C:\Program Files\Citro Labs\ego lite\Application\ego.exe")


def _alloc_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _wait_port(host: str, port: int, timeout_s: float = 30.0) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=1.0):
                return
        except OSError:
            time.sleep(0.25)
    raise RuntimeError(f"Timed out waiting for {host}:{port}")


def _start_servers() -> tuple[subprocess.Popen[bytes], subprocess.Popen[bytes], int, int]:
    if UI_DB_PATH.exists():
        UI_DB_PATH.unlink()

    be_port = _alloc_free_port()
    fe_port = _alloc_free_port()
    env_be = os.environ.copy()
    env_be["DATABASE_URL"] = f"sqlite+aiosqlite:///{UI_DB_PATH.as_posix()}"
    env_be["GEMINI_API_KEY"] = ""
    env_be["LLM_PROVIDER"] = "local"
    env_be["LIVEKIT_URL"] = ""
    env_be["ALLOW_ANONYMOUS_LOCAL"] = "true"
    env_be["CORS_ORIGINS"] = '["*"]'

    be_proc = subprocess.Popen(
        [
            str(BACKEND_DIR / ".venv" / "Scripts" / "python.exe"),
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(be_port),
        ],
        cwd=str(BACKEND_DIR),
        env=env_be,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    fe_proc = subprocess.Popen(
        [
            "node",
            str(FRONTEND_DIR / "node_modules" / "next" / "dist" / "bin" / "next"),
            "start",
            "-H",
            "127.0.0.1",
            "-p",
            str(fe_port),
        ],
        cwd=str(FRONTEND_DIR),
        env=os.environ.copy(),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    _wait_port("127.0.0.1", be_port, timeout_s=25.0)
    _wait_port("127.0.0.1", fe_port, timeout_s=25.0)
    return be_proc, fe_proc, be_port, fe_port


async def run_ui_feature() -> FeatureResult:
    async def f35() -> tuple[int, int, str]:
        be_proc, fe_proc, be_port, fe_port = _start_servers()

        console_errors: list[str] = []
        page_errors: list[str] = []
        checks = 0
        browser_label = "Playwright Chromium"
        try:

            async with (
                httpx.AsyncClient(base_url=f"http://127.0.0.1:{be_port}", trust_env=False, timeout=15.0) as api_client,
                async_playwright() as p,
            ):
                launch_kwargs: dict[str, object] = {"headless": True}
                if EGO_EXE.exists():
                    launch_kwargs["executable_path"] = str(EGO_EXE)
                    browser_label = "Citro Labs ego lite"
                try:
                    browser = await p.chromium.launch(**launch_kwargs)  # type: ignore[arg-type]
                except Exception:
                    browser = await p.chromium.launch(headless=True)
                    browser_label = "Playwright Chromium"

                context = await browser.new_context(viewport={"width": 1440, "height": 900})

                async def _bridge(route: Route) -> None:
                    req = route.request
                    suffix = req.url.replace("http://localhost:8000", "")
                    headers = {
                        k: v
                        for k, v in req.headers.items()
                        if k.lower() not in {"host", "content-length", "connection"}
                    }
                    try:
                        resp = await api_client.request(
                            req.method,
                            suffix,
                            headers=headers,
                            content=req.post_data_buffer or b"",
                        )
                    except Exception:
                        await route.abort()
                        return
                    if resp.status_code >= 400:
                        console_errors.append(f"HTTP {resp.status_code} {req.method} {suffix}")
                    with suppress(Exception):
                        await route.fulfill(
                            status=resp.status_code,
                            headers={
                                k: v
                                for k, v in resp.headers.items()
                                if k.lower() not in {"content-encoding", "transfer-encoding"}
                            },
                            body=resp.content,
                        )

                await context.route("http://localhost:8000/**", _bridge)
                page = await context.new_page()
                page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
                page.on("pageerror", lambda err: page_errors.append(str(err)))

                # 1. Load Dashboard + Ask MIRA quick wake bar
                await page.goto(f"http://127.0.0.1:{fe_port}", wait_until="domcontentloaded")
                nav = page.get_by_label("Primary navigation")
                await nav.get_by_role("button", name="Overview", exact=True).wait_for(timeout=15000)
                checks += 1

                # 2. Traverse Timeline & all 5 sub-tabs including AI Insights 4 studio tabs
                await nav.get_by_role("button", name="Timeline", exact=True).click()
                for sub_tab in ("Activities & Planner", "Projects", "Learning", "Reminders", "AI Insights"):
                    await page.get_by_role("button", name=sub_tab, exact=True).click()
                    await page.wait_for_timeout(150)
                for insights_tab in (
                    "Ranked Insights & Blockers",
                    "Weekly & Appraisal Reports",
                    "Achievement Claim Ledger",
                    "Work Capture & Review",
                ):
                    await page.get_by_role("button", name=insights_tab).first.click()
                    await page.wait_for_timeout(120)
                checks += 1

                # 3. Traverse Voice, Memory, Career, Settings + sub-tabs
                await nav.get_by_role("button", name="Voice", exact=True).click()
                await page.wait_for_timeout(150)
                await nav.get_by_role("button", name="Memory", exact=True).click()
                await page.wait_for_timeout(150)
                await nav.get_by_role("button", name="Career", exact=True).click()
                await page.wait_for_timeout(150)
                await nav.get_by_role("button", name="Settings", exact=True).click()
                for s_tab in ("Account, Gmail, MCP & Privacy", "Meetings & Docs", "ego lite Automation"):
                    await page.get_by_role("button", name=s_tab, exact=True).click()
                    await page.wait_for_timeout(150)
                checks += 1

                assert not console_errors, f"Console/HTTP errors: {console_errors}"
                assert not page_errors, f"Uncaught page errors: {page_errors}"
                checks += 1

                await browser.close()
        finally:
            for proc in (fe_proc, be_proc):
                with suppress(Exception):
                    proc.terminate()
                    proc.wait(timeout=5)
            with suppress(Exception):
                if UI_DB_PATH.exists():
                    UI_DB_PATH.unlink()

        return checks, 4, f"Verified all 6 Sidebar sections & sub-tabs in {browser_label} (0 console/page errors)"

    return await measure_feature(
        "F35",
        "Full-Stack Dashboard UI & Interactive Views (Live Browser)",
        "Frontend UI (Next.js)",
        "Renders Overview, Voice, Memory, Timeline (5 modules + AI Insights 4 studio tabs), Career Studio, and Settings (Account/Gmail/MCP/Docs/ego lite) with zero console or runtime errors.",
        TriggerGuide(
            ui="Open http://localhost:3000 -> Navigate via Left Sidebar (or Mobile Bottom Bar) across all 6 sections and sub-tabs.",
            chat_or_voice='Quick Command Bar at top of Overview or Sidebar -> Voice triggers live UI state updates.',
            api="Next.js App Router at / connected to FastAPI /api/v1/*",
        ),
        f35,
    )
