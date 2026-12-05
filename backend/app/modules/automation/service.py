import json
import logging
from typing import Any

from playwright.async_api import Browser, BrowserContext, Page, Playwright, async_playwright
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.core import AutomationLog

logger = logging.getLogger(__name__)
SENSITIVE_ACTIONS = {"submit_form", "delete", "purchase"}


class BrowserManager:
    """Async Playwright browser session manager for Module 8."""

    def __init__(self) -> None:
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None
        self._page: Page | None = None

    async def ensure_page(self, headless: bool = True) -> Page:
        if self._playwright is None:
            self._playwright = await async_playwright().start()
        if self._browser is None:
            try:
                self._browser = await self._playwright.chromium.launch(headless=headless)
            except Exception:
                for channel in ("chrome", "msedge"):
                    try:
                        self._browser = await self._playwright.chromium.launch(
                            channel=channel, headless=headless
                        )
                        break
                    except Exception as exc:
                        logger.debug("Playwright channel '%s' unavailable: %s", channel, exc)
                if self._browser is None:
                    raise
        if self._context is None:
            self._context = await self._browser.new_context()
        if self._page is None or self._page.is_closed():
            self._page = await self._context.new_page()
        return self._page

    async def execute(self, action: str, target_url: str | None, params: dict[str, Any]) -> str:
        headless = bool(params.get("headless", True))
        if action == "close_browser":
            await self.close()
            return "Browser session closed."

        page = await self.ensure_page(headless=headless)

        if action == "navigate":
            if not target_url:
                raise ValueError("target_url is required for navigate.")
            await page.goto(target_url, wait_until="domcontentloaded", timeout=20000)
            title = await page.title()
            return f"Navigated to {page.url} (Title: {title})."

        if action == "extract_text":
            if target_url:
                await page.goto(target_url, wait_until="domcontentloaded", timeout=20000)
            selector = str(params.get("selector", "body"))
            text = await page.inner_text(selector, timeout=10000)
            cleaned = " ".join(text.split())
            return cleaned[:1500] + ("..." if len(cleaned) > 1500 else "")

        if action == "click":
            selector = str(params.get("selector", ""))
            if not selector:
                raise ValueError("params.selector is required for click.")
            await page.click(selector, timeout=10000)
            return f"Clicked selector '{selector}' on {page.url}."

        if action in {"fill_form", "submit_form"}:
            if target_url:
                await page.goto(target_url, wait_until="domcontentloaded", timeout=20000)
            fields = params.get("fields", {})
            if isinstance(fields, dict):
                for sel, val in fields.items():
                    await page.fill(str(sel), str(val), timeout=10000)
            if action == "submit_form":
                submit_sel = str(params.get("submit_selector", "button[type='submit']"))
                await page.click(submit_sel, timeout=10000)
                return f"Filled and submitted form on {page.url}."
            return f"Filled {len(fields) if isinstance(fields, dict) else 0} form field(s) on {page.url}."

        if action == "open_tab":
            if self._context is None:
                await self.ensure_page(headless=headless)
            new_page = await self._context.new_page()  # type: ignore[union-attr]
            if target_url:
                await new_page.goto(target_url, wait_until="domcontentloaded", timeout=20000)
            self._page = new_page
            return f"Opened new tab ({new_page.url})."

        if action == "list_tabs":
            urls = [p.url for p in (self._context.pages if self._context else [])]
            return f"Open tabs ({len(urls)}): " + ", ".join(urls or ["none"])

        return f"Executed action '{action}'."

    async def close(self) -> None:
        if self._browser is not None:
            await self._browser.close()
        if self._playwright is not None:
            await self._playwright.stop()
        self._page = None
        self._context = None
        self._browser = None
        self._playwright = None


browser_manager = BrowserManager()


async def run_or_queue_automation(
    db: AsyncSession,
    user_id: str,
    action: str,
    target_url: str | None = None,
    parameters: dict[str, Any] | None = None,
    require_confirmation: bool | None = None,
) -> AutomationLog:
    params = parameters or {}
    is_sensitive = (
        require_confirmation if require_confirmation is not None else action in SENSITIVE_ACTIONS
    )

    if is_sensitive:
        log = AutomationLog(
            user_id=user_id,
            action=action,
            target_url=target_url,
            parameters_json=json.dumps(params),
            requires_confirmation=True,
            status="pending_confirmation",
            result_summary="Awaiting explicit user confirmation before executing sensitive action.",
        )
        db.add(log)
        await db.commit()
        await db.refresh(log)
        return log

    return await _execute_and_log(db, user_id, action, target_url, params)


async def _execute_and_log(
    db: AsyncSession,
    user_id: str,
    action: str,
    target_url: str | None,
    params: dict[str, Any],
    existing_log: AutomationLog | None = None,
) -> AutomationLog:
    status = "completed"
    try:
        summary = await browser_manager.execute(action, target_url, params)
    except Exception as exc:
        status = "failed"
        summary = f"Automation error: {exc}"

    if existing_log is None:
        existing_log = AutomationLog(
            user_id=user_id,
            action=action,
            target_url=target_url,
            parameters_json=json.dumps(params),
            requires_confirmation=action in SENSITIVE_ACTIONS,
            status=status,
            result_summary=summary,
        )
        db.add(existing_log)
    else:
        existing_log.status = status
        existing_log.result_summary = summary

    await db.commit()
    await db.refresh(existing_log)
    return existing_log


async def confirm_automation(
    db: AsyncSession,
    user_id: str,
    log_id: str,
    approved: bool,
) -> AutomationLog | None:
    res = await db.execute(
        select(AutomationLog).where(AutomationLog.id == log_id, AutomationLog.user_id == user_id)
    )
    log = res.scalar_one_or_none()
    if log is None:
        return None
    if log.status != "pending_confirmation":
        return log

    if not approved:
        log.status = "rejected"
        log.result_summary = "Cancelled by user."
        await db.commit()
        await db.refresh(log)
        return log

    params = json.loads(log.parameters_json) if log.parameters_json else {}
    return await _execute_and_log(
        db=db,
        user_id=user_id,
        action=log.action,
        target_url=log.target_url,
        params=params,
        existing_log=log,
    )


async def list_automation_logs(db: AsyncSession, user_id: str, limit: int = 30) -> list[AutomationLog]:
    res = await db.execute(
        select(AutomationLog)
        .where(AutomationLog.user_id == user_id)
        .order_by(AutomationLog.created_at.desc())
        .limit(limit)
    )
    return list(res.scalars().all())
