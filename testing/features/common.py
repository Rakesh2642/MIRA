"""Shared test harness, timing utilities, and report generator for testing/features."""

from __future__ import annotations

import os
import sys
import time
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

FEATURES_DIR = Path(__file__).resolve().parent
TESTING_DIR = FEATURES_DIR.parent
ROOT_DIR = TESTING_DIR.parent
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIR = ROOT_DIR / "frontend"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

FEATURE_DB_PATH = FEATURES_DIR / "features_test.db"


def configure_isolated_test_env(db_path: Path = FEATURE_DB_PATH) -> None:
    """Point DATABASE_URL at an isolated SQLite DB with deterministic local mode."""
    os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{db_path.as_posix()}"
    os.environ.setdefault("GEMINI_API_KEY", "")
    os.environ["LLM_PROVIDER"] = "local"
    os.environ.setdefault("LIVEKIT_URL", "")
    os.environ.setdefault("LIVEKIT_API_KEY", "")
    os.environ.setdefault("LIVEKIT_API_SECRET", "")


@dataclass
class TriggerGuide:
    ui: str
    chat_or_voice: str
    api: str


@dataclass
class FeatureResult:
    feature_id: str
    feature_name: str
    module: str
    what_it_does: str
    duration_ms: float
    passed: bool
    checks_passed: int
    checks_total: int
    trigger_ui: str
    trigger_chat_voice: str
    trigger_api: str
    observed_detail: str = ""
    error: str = ""


class DummyVoiceRunCtx:
    """Minimal RunContext stub for invoking LiveKit @function_tool methods directly."""


@dataclass
class FeatureContext:
    """Shared authenticated client context reused across sequential feature modules."""

    client: Any
    primary_headers: dict[str, str]
    secondary_headers: dict[str, str]
    primary_user: dict[str, Any] = field(default_factory=dict)
    shared_state: dict[str, Any] = field(default_factory=dict)


async def measure_feature(
    feature_id: str,
    feature_name: str,
    module: str,
    what_it_does: str,
    trigger: TriggerGuide,
    fn: Callable[[], Awaitable[tuple[int, int, str]]],
) -> FeatureResult:
    """Execute one feature verification coroutine, record wall-clock duration, and catch errors cleanly."""
    t0 = time.perf_counter()
    try:
        passed_count, total_count, detail = await fn()
        ok = passed_count == total_count and total_count > 0
        err = "" if ok else f"Only {passed_count}/{total_count} checks passed"
    except Exception as exc:
        passed_count = 0
        total_count = 1
        detail = ""
        ok = False
        err = f"{type(exc).__name__}: {exc}"
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    status_tag = "PASS" if ok else "FAIL"
    print(f"[{status_tag}] {feature_id} | {feature_name} | {elapsed_ms:.2f} ms | {detail or err}")
    return FeatureResult(
        feature_id=feature_id,
        feature_name=feature_name,
        module=module,
        what_it_does=what_it_does,
        duration_ms=elapsed_ms,
        passed=ok,
        checks_passed=passed_count,
        checks_total=total_count,
        trigger_ui=trigger.ui,
        trigger_chat_voice=trigger.chat_or_voice,
        trigger_api=trigger.api,
        observed_detail=detail,
        error=err,
    )


def render_feature_report_md(results: list[FeatureResult], total_ms: float) -> str:
    """Render clean Markdown feature report with name, purpose, timing, and user trigger guide."""
    passed = sum(1 for r in results if r.passed)
    total = len(results)
    now_ist = datetime.now(UTC).astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")

    lines: list[str] = [
        "# MIRA Feature-by-Feature Verification Report",
        "",
        f"- **Generated At**: {now_ist}",
        f"- **Features Passed**: `{passed}/{total}`",
        f"- **Total Cumulative Feature Execution Time**: `{total_ms:.2f} ms` (`{total_ms / 1000.0:.2f} s`)",
        "- **Suite Location**: `testing/features/`",
        "",
        "## Summary Matrix",
        "",
        "| ID | Feature Name | Module | Status | Checks | Time Consumed (ms) | What It Does | How User Can Trigger / Use It |",
        "| :--- | :--- | :--- | :---: | :---: | ---: | :--- | :--- |",
    ]
    for r in results:
        status_badge = "PASS" if r.passed else "FAIL"
        trigger_compact = (
            f"**UI:** {r.trigger_ui} <br> "
            f"**Chat/Voice:** {r.trigger_chat_voice} <br> "
            f"**API:** {r.trigger_api}"
        ).replace("|", "\\|")
        what_clean = r.what_it_does.replace("|", "\\|")
        lines.append(
            f"| {r.feature_id} | {r.feature_name} | {r.module} | {status_badge} | "
            f"{r.checks_passed}/{r.checks_total} | {r.duration_ms:.2f} | {what_clean} | {trigger_compact} |"
        )

    lines.extend(["", "## Detailed Feature Breakdown & Usage Guide", ""])
    for r in results:
        status_label = "PASS" if r.passed else "FAIL"
        lines.extend(
            [
                f"### {r.feature_id}. {r.feature_name} ({status_label} — {r.duration_ms:.2f} ms)",
                f"- **Module**: {r.module}",
                f"- **What It Does**: {r.what_it_does}",
                f"- **Time Consumed**: `{r.duration_ms:.2f} ms` ({r.checks_passed}/{r.checks_total} assertions verified)",
                "- **How User Can Trigger or Use It**:",
                f"  - **UI Path**: {r.trigger_ui}",
                f"  - **Chat / \"Hey MIRA\" Voice**: {r.trigger_chat_voice}",
                f"  - **API Endpoints**: `{r.trigger_api}`",
                f"- **Observed Output**: {r.observed_detail or r.error}",
                "",
            ]
        )

    return "\n".join(lines)


def result_to_dict(r: FeatureResult) -> dict[str, Any]:
    return asdict(r)
