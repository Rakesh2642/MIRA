import asyncio
import json
import logging
import os
import subprocess
import sys
import threading
import urllib.request
from collections.abc import Callable, Coroutine
from contextlib import suppress
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus

from playwright.async_api import Browser, BrowserContext, Page, Playwright, async_playwright
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.core import AutomationLog
from app.modules.automation.policy import scrub_text_secrets, validate_destination_url

logger = logging.getLogger(__name__)
SENSITIVE_ACTIONS = {"submit_form", "delete", "purchase", "send_email", "apply_job"}

_SITE_HOME_URLS: dict[str, str] = {
    "youtube": "https://www.youtube.com",
    "google": "https://www.google.com",
    "github": "https://github.com",
    "amazon": "https://www.amazon.in",
    "flipkart": "https://www.flipkart.com",
    "linkedin": "https://www.linkedin.com",
    "reddit": "https://www.reddit.com",
    "wikipedia": "https://en.wikipedia.org",
    "stackoverflow": "https://stackoverflow.com",
    "huggingface": "https://huggingface.co",
    "pypi": "https://pypi.org",
    "npm": "https://www.npmjs.com",
    "imdb": "https://www.imdb.com",
    "bing": "https://www.bing.com",
    "duckduckgo": "https://duckduckgo.com",
}

_SITE_SEARCH_URLS: dict[str, str] = {
    "youtube": "https://www.youtube.com/results?search_query={q}",
    "google": "https://www.google.com/search?q={q}",
    "github": "https://github.com/search?q={q}",
    "amazon": "https://www.amazon.in/s?k={q}",
    "flipkart": "https://www.flipkart.com/search?q={q}",
    "linkedin": "https://www.linkedin.com/search/results/all/?keywords={q}",
    "reddit": "https://www.reddit.com/search/?q={q}",
    "wikipedia": "https://en.wikipedia.org/w/index.php?search={q}",
    "stackoverflow": "https://stackoverflow.com/search?q={q}",
    "huggingface": "https://huggingface.co/search/full-text?q={q}",
    "pypi": "https://pypi.org/search/?q={q}",
    "npm": "https://www.npmjs.com/search?q={q}",
    "imdb": "https://www.imdb.com/find/?q={q}",
    "bing": "https://www.bing.com/search?q={q}",
    "duckduckgo": "https://duckduckgo.com/?q={q}",
}


def _resolve_browse_url(
    site: str | None, query: str | None, target_url: str | None
) -> tuple[str, str, bool]:
    """Resolve (url, site_label, already_has_search_url) for any arbitrary website or query."""
    clean_site = (site or "").strip().lower().removeprefix("https://").removeprefix("http://").strip("/")
    clean_query = (query or "").strip()
    if target_url and target_url.strip():
        return target_url.strip(), clean_site or "web", False
    if clean_site in _SITE_SEARCH_URLS and clean_query:
        return _SITE_SEARCH_URLS[clean_site].format(q=quote_plus(clean_query)), clean_site, True
    if clean_site in _SITE_HOME_URLS:
        return _SITE_HOME_URLS[clean_site], clean_site, False
    if clean_site:
        if "." in clean_site and " " not in clean_site:
            return f"https://{clean_site}", clean_site, False
        token = clean_site.replace(" ", "")
        return f"https://www.{token}.com", token, False
    if clean_query:
        return _SITE_SEARCH_URLS["google"].format(q=quote_plus(clean_query)), "google", True
    raise ValueError("Provide target_url or site/query for browse_and_fetch.")


def resolve_ego_lite_path() -> str | None:
    """Locate Citro Labs ego lite binary on Windows if installed."""
    candidates = [
        get_settings().BROWSER_EXECUTABLE_PATH.strip(),
        r"C:\Program Files\Citro Labs\ego lite\Application\ego.exe",
        os.path.join(
            os.environ.get("LOCALAPPDATA", ""),
            r"Citro Labs\ego lite\Application\ego.exe",
        ),
    ]
    for cand in candidates:
        if cand and Path(cand).is_file():
            return cand
    return None


def resolve_ego_lite_user_data_dir() -> tuple[Path, str] | None:
    """Locate the user's existing configured Citro Labs ego lite User Data dir + profile name."""
    local_app = os.environ.get("LOCALAPPDATA", "")
    if not local_app:
        return None
    ud = Path(local_app) / "Citro Labs" / "ego lite" / "User Data"
    if not ud.is_dir():
        return None
    for prof in ("Profile 1", "Default"):
        if (ud / prof).is_dir():
            return ud, prof
    return ud, "Default"


def _ensure_persistent_ego_profile() -> Path:
    """Return a persistent MIRA browser profile dir with ego_config.json + First Run markers."""
    import tempfile

    workspace_profile = Path(__file__).resolve().parents[3] / ".mira_browser_profile"
    candidates = [workspace_profile, Path(tempfile.gettempdir()) / "mira_ego_lite_profile"]
    profile_dir = candidates[-1]
    for cand in candidates:
        try:
            default_dir = cand / "Default"
            default_dir.mkdir(parents=True, exist_ok=True)
            profile_dir = cand
            break
        except PermissionError:
            continue
    else:
        default_dir = profile_dir / "Default"
        default_dir.mkdir(parents=True, exist_ok=True)

    # Critical: Citro Labs ego(lite) checks ego_config.json for {"not_first_run": true}
    ego_cfg = profile_dir / "ego_config.json"
    with suppress(Exception):
        ego_cfg.write_text(json.dumps({"not_first_run": True}, indent=3) + "\n", encoding="utf-8")

    first_run = profile_dir / "First Run"
    if not first_run.exists():
        with suppress(Exception):
            first_run.write_text("", encoding="utf-8")
    prefs_file = default_dir / "Preferences"
    if not prefs_file.exists():
        with suppress(Exception):
            prefs_file.write_text(
                json.dumps(
                    {
                        "browser": {"has_seen_welcome_page": True, "check_default_browser": False},
                        "distribution": {"skip_first_run_ui": True, "suppress_first_run_bubble": True},
                    }
                ),
                encoding="utf-8",
            )
    local_state = profile_dir / "Local State"
    if not local_state.exists():
        with suppress(Exception):
            local_state.write_text(
                json.dumps({"user_experience_metrics": {"reporting_enabled": False}}),
                encoding="utf-8",
            )
    return profile_dir


def _is_ego_lite_running() -> bool:
    """Return True if the user's desktop ego lite browser process is currently open."""
    if sys.platform != "win32":
        return False
    try:
        out = subprocess.check_output(
            ["tasklist", "/FI", "IMAGENAME eq ego.exe", "/NH"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2,
        )
        return "ego.exe" in out.lower()
    except Exception:
        return False


def _probe_cdp_url(candidate: str) -> str | None:
    url = candidate.strip().rstrip("/")
    if not url:
        return None
    try:
        with urllib.request.urlopen(f"{url}/json/version", timeout=0.4) as resp:
            if resp.status == 200:
                return url
    except Exception:
        return None
    return None


def _open_url_in_running_ego_lite(url: str) -> bool:
    """Open a URL as a new tab inside the user's already-running ego lite setup via SingleInstance IPC."""
    ego_path = resolve_ego_lite_path()
    if not ego_path or sys.platform != "win32":
        return False
    try:
        subprocess.Popen(
            [ego_path, url],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
        )
        return True
    except Exception:
        return False


class BrowserManager:
    """Async Playwright browser session manager prioritizing Citro Labs ego lite."""

    def __init__(self) -> None:
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None
        self._page: Page | None = None
        self._active_engine: str = "uninitialized"
        self._proactor_loop: asyncio.AbstractEventLoop | None = None
        self._proactor_thread: threading.Thread | None = None
        self._proactor_lock = threading.Lock()

    def _needs_proactor_worker(self) -> bool:
        if sys.platform != "win32":
            return False
        proactor_cls = getattr(asyncio, "ProactorEventLoop", None)
        if proactor_cls is None:
            return False
        return not isinstance(asyncio.get_running_loop(), proactor_cls)

    def _get_proactor_loop(self) -> asyncio.AbstractEventLoop:
        with self._proactor_lock:
            if self._proactor_loop is not None and not self._proactor_loop.is_closed():
                return self._proactor_loop
            ready = threading.Event()
            created: dict[str, asyncio.AbstractEventLoop] = {}

            def _runner() -> None:
                loop = asyncio.ProactorEventLoop()  # type: ignore[attr-defined]
                asyncio.set_event_loop(loop)
                created["loop"] = loop
                loop.call_soon(ready.set)
                loop.run_forever()

            t = threading.Thread(target=_runner, name="mira-proactor-browser", daemon=True)
            t.start()
            ready.wait(timeout=5.0)
            self._proactor_thread = t
            self._proactor_loop = created["loop"]
            return self._proactor_loop

    async def _run_on_proactor(self, fn: Callable[[], Coroutine[Any, Any, Any]]) -> Any:
        loop = self._get_proactor_loop()
        fut = asyncio.run_coroutine_threadsafe(fn(), loop)
        return await asyncio.wrap_future(fut)

    def status(self) -> dict[str, object]:
        settings = get_settings()
        ego_path = resolve_ego_lite_path()
        return {
            "configured_engine": settings.BROWSER_ENGINE,
            "executable_path": ego_path or settings.BROWSER_EXECUTABLE_PATH,
            "executable_exists": bool(ego_path),
            "headless_default": settings.BROWSER_HEADLESS,
            "cdp_url": settings.BROWSER_CDP_URL or None,
            "connected": self._browser is not None and self._browser.is_connected(),
            "active_engine": self._active_engine,
        }

    async def ensure_page(self, headless: bool | None = None, new_tab: bool = False) -> Page:
        settings = get_settings()
        effective_headless = settings.BROWSER_HEADLESS if headless is None else headless
        if self._playwright is None:
            self._playwright = await async_playwright().start()
        if self._browser is not None and not self._browser.is_connected():
            self._browser = None
            self._context = None
            self._page = None
        if self._context is not None:
            with suppress(Exception):
                if len(self._context.pages) == 0 and self._browser is None:
                    await self._context.close()
                    self._context = None
                    self._page = None
        if self._context is None:
            cdp_url = settings.BROWSER_CDP_URL.strip() or (_probe_cdp_url("http://127.0.0.1:9222") or "")
            if cdp_url:
                with suppress(Exception):
                    self._browser = await self._playwright.chromium.connect_over_cdp(cdp_url)
                    self._active_engine = "ego_lite_cdp"
                    contexts = self._browser.contexts
                    if contexts:
                        self._context = contexts[0]

            if self._context is None and settings.BROWSER_ENGINE in {"ego_lite", "auto"}:
                ego_path = resolve_ego_lite_path()
                if ego_path:
                    # If user's real ego lite window is already open, scrape cleanly in a persistent headless
                    # profile (with ego_config.json so zero onboarding splash!) & open tabs in user's running window.
                    ego_running = _is_ego_lite_running()
                    bg_scrape = effective_headless or ego_running
                    user_ud = None if bg_scrape else resolve_ego_lite_user_data_dir()
                    try:
                        if bg_scrape:
                            profile_dir = _ensure_persistent_ego_profile()
                            self._context = await self._playwright.chromium.launch_persistent_context(
                                user_data_dir=str(profile_dir),
                                executable_path=ego_path,
                                headless=True,
                                args=["--no-first-run", "--no-default-browser-check", "--disable-fre", "--metrics-recording-only"],
                            )
                            self._browser = self._context.browser
                            self._active_engine = (
                                f"ego_lite_existing_profile ({ego_path})"
                                if ego_running and not effective_headless
                                else f"ego_lite ({ego_path})"
                            )
                        elif user_ud is not None:
                            ud_path, prof_name = user_ud
                            self._context = await self._playwright.chromium.launch_persistent_context(
                                user_data_dir=str(ud_path),
                                executable_path=ego_path,
                                headless=False,
                                args=[
                                    f"--profile-directory={prof_name}",
                                    "--no-first-run",
                                    "--no-default-browser-check",
                                    "--disable-fre",
                                ],
                            )
                            self._browser = self._context.browser
                            self._active_engine = f"ego_lite_user_setup ({prof_name})"
                        else:
                            profile_dir = _ensure_persistent_ego_profile()
                            self._context = await self._playwright.chromium.launch_persistent_context(
                                user_data_dir=str(profile_dir),
                                executable_path=ego_path,
                                headless=False,
                                args=[
                                    "--no-first-run",
                                    "--no-default-browser-check",
                                    "--disable-fre",
                                    "--metrics-recording-only",
                                ],
                            )
                            self._browser = self._context.browser
                            self._active_engine = f"ego_lite ({ego_path})"
                    except Exception as exc:
                        logger.warning("ego lite launch failed (%s); falling back to persistent profile", exc)
                        if self._context is None:
                            with suppress(Exception):
                                profile_dir = _ensure_persistent_ego_profile()
                                self._context = await self._playwright.chromium.launch_persistent_context(
                                    user_data_dir=str(profile_dir),
                                    executable_path=ego_path,
                                    headless=bool(effective_headless),
                                    args=["--no-first-run", "--no-default-browser-check", "--disable-fre", "--metrics-recording-only"],
                                )
                                self._browser = self._context.browser
                                self._active_engine = f"ego_lite ({ego_path})"

            if self._context is None:
                try:
                    self._browser = await self._playwright.chromium.launch(headless=effective_headless)
                    self._active_engine = "chromium"
                except Exception:
                    for channel in ("chrome", "msedge"):
                        try:
                            self._browser = await self._playwright.chromium.launch(
                                channel=channel, headless=effective_headless
                            )
                            self._active_engine = channel
                            break
                        except Exception as exc:
                            logger.debug("Playwright channel '%s' unavailable: %s", channel, exc)
                    if self._browser is None:
                        raise
                self._context = await self._browser.new_context()
        if new_tab or self._page is None or self._page.is_closed():
            if not new_tab and self._context.pages:
                self._page = self._context.pages[0]
            else:
                self._page = await self._context.new_page()
            with suppress(Exception):
                await self._page.bring_to_front()
        return self._page

    async def _extract_youtube_videos(
        self, page: Page, query: str, sort_latest: bool
    ) -> list[dict[str, str]]:
        with suppress(Exception):
            await page.wait_for_selector(
                "ytd-video-renderer, ytd-channel-renderer, #video-title",
                timeout=8000,
            )
        if sort_latest and query:
            channel_href = await page.evaluate(
                """(qLower) => {
                    const ch = document.querySelector('ytd-channel-renderer a#main-link, ytd-channel-renderer a[href^="/@"]');
                    if (!ch) return "";
                    const titleEl = document.querySelector('ytd-channel-renderer #channel-title, ytd-channel-renderer yt-formatted-string#text');
                    const chName = (titleEl?.innerText || ch.innerText || "").toLowerCase();
                    const tokens = qLower.split(/\\s+/).filter(Boolean);
                    const matches = tokens.some(t => chName.includes(t) || (ch.getAttribute('href') || '').toLowerCase().includes(t));
                    return matches ? (ch.getAttribute('href') || "") : "";
                }""",
                query.lower(),
            )
            if channel_href:
                base_ch = (
                    channel_href
                    if channel_href.startswith("http")
                    else f"https://www.youtube.com{channel_href}"
                ).rstrip("/")
                videos_url = base_ch if base_ch.endswith("/videos") else f"{base_ch}/videos"
                ok, _, _ = validate_destination_url(videos_url, require_allowlist=False)
                if ok:
                    with suppress(Exception):
                        await page.goto(videos_url, wait_until="domcontentloaded", timeout=20000)
                        await page.wait_for_selector(
                            "ytd-rich-item-renderer, #video-title", timeout=8000
                        )

        raw_items = await page.evaluate(
            """() => {
                const rows = [];
                const seen = new Set();
                const renderers = document.querySelectorAll('ytd-rich-item-renderer, ytd-video-renderer');
                for (const r of renderers) {
                    const a = r.querySelector('a#video-title-link, a#video-title');
                    if (!a) continue;
                    const title = (a.innerText || a.getAttribute('title') || '').trim();
                    const href = a.getAttribute('href') || '';
                    if (!title || !href) continue;
                    const fullUrl = href.startsWith('http') ? href : ('https://www.youtube.com' + href.split('&pp=')[0]);
                    if (seen.has(fullUrl)) continue;
                    seen.add(fullUrl);
                    const metaNodes = Array.from(r.querySelectorAll('#metadata-line span, .inline-metadata-item'));
                    const meta = metaNodes.map(x => x.innerText.trim()).filter(Boolean).join(' · ');
                    const chEl = r.querySelector('#channel-name a, ytd-channel-name a');
                    const channel = (chEl?.innerText || '').trim();
                    rows.push({ title, channel, meta, url: fullUrl });
                    if (rows.length >= 5) break;
                }
                return rows;
            }"""
        )
        return raw_items if isinstance(raw_items, list) else []

    async def _perform_inpage_search(self, page: Page, query: str) -> bool:
        """Locate and submit a visible search input on any arbitrary loaded website."""
        selectors = (
            "input[type='search']",
            "[role='searchbox']",
            "input[name='q' i]",
            "input[name='k' i]",
            "input[name*='search' i]",
            "input[placeholder*='search' i]",
            "input[aria-label*='search' i]",
            "textarea[name='q' i]",
        )
        for sel in selectors:
            try:
                loc = page.locator(sel).first
                if await loc.is_visible(timeout=1200):
                    await loc.click(timeout=2000)
                    await loc.fill(query, timeout=3000)
                    await loc.press("Enter")
                    with suppress(Exception):
                        await page.wait_for_load_state("domcontentloaded", timeout=8000)
                    await page.wait_for_timeout(1200)
                    return True
            except Exception as exc:
                logger.debug("In-page search selector %s skipped: %s", sel, exc)
        return False

    async def _extract_universal_results(self, page: Page) -> dict[str, Any]:
        """Extract structured title, top clickable items/headings, and clean body text from any site."""
        with suppress(Exception):
            await page.wait_for_load_state("networkidle", timeout=4000)
        title = await page.title()
        items = await page.evaluate(
            """() => {
                const out = [];
                const seen = new Set();
                const nodes = document.querySelectorAll('main a[href], article a[href], h1, h2, h3, [data-component-type="s-search-result"] h2 a');
                for (const el of nodes) {
                    const txt = (el.innerText || '').trim().replace(/\\s+/g, ' ');
                    if (txt.length < 10 || seen.has(txt)) continue;
                    seen.add(txt);
                    const href = el.tagName === 'A' ? (el.href || '') : (el.closest('a')?.href || '');
                    out.push({ title: txt.slice(0, 140), url: href });
                    if (out.length >= 6) break;
                }
                return out;
            }"""
        )
        body_text = " ".join((await page.inner_text("body", timeout=8000)).split())[:900]
        return {
            "title": title,
            "url": page.url,
            "items": items if isinstance(items, list) else [],
            "body_text": body_text,
        }

    async def execute(self, action: str, target_url: str | None, params: dict[str, Any]) -> str:
        if self._needs_proactor_worker():
            return str(
                await self._run_on_proactor(
                    lambda: self._execute_impl(action, target_url, params)
                )
            )
        return await self._execute_impl(action, target_url, params)

    async def _execute_impl(self, action: str, target_url: str | None, params: dict[str, Any]) -> str:
        headless = params.get("headless")
        headless_arg = bool(headless) if headless is not None else None
        if action == "close_browser":
            await self.close()
            return "Browser session closed."

        if action == "browse_and_fetch":
            site = params.get("site")
            query = str(params.get("query") or "").strip()
            new_tab = bool(params.get("new_tab", True))
            sort_latest = bool(params.get("sort_latest", False))
            click_first = bool(params.get("click_first", False))
            resolved_url, resolved_site, already_search = _resolve_browse_url(
                str(site) if site else None,
                query,
                target_url,
            )
            ok, _, reason = validate_destination_url(resolved_url, require_allowlist=False)
            if not ok:
                raise ValueError(reason)

            page = await self.ensure_page(headless=headless_arg, new_tab=new_tab)
            navigated_ok = False
            try:
                await page.goto(resolved_url, wait_until="domcontentloaded", timeout=25000)
                navigated_ok = True
            except Exception:
                # Universal domain fallback: search via Google for any site/query inside ego lite
                if query or resolved_site:
                    fallback_q = f"{resolved_site} {query}".strip() if resolved_site != "web" else query
                    fb_url = _SITE_SEARCH_URLS["google"].format(q=quote_plus(fallback_q))
                    await page.goto(fb_url, wait_until="domcontentloaded", timeout=25000)
                    resolved_site = "google"
                    already_search = True
                    navigated_ok = True
                else:
                    raise

            if navigated_ok and query and not already_search and resolved_site != "youtube":
                searched = await self._perform_inpage_search(page, query)
                if not searched and not target_url:
                    fb_url = _SITE_SEARCH_URLS["google"].format(q=quote_plus(f"{resolved_site} {query}".strip()))
                    await page.goto(fb_url, wait_until="domcontentloaded", timeout=25000)

            if resolved_site == "youtube" or "youtube.com" in page.url.lower():
                videos = await self._extract_youtube_videos(page, query, sort_latest=sort_latest)
                if click_first and videos and videos[0].get("url"):
                    with suppress(Exception):
                        await page.goto(videos[0]["url"], wait_until="domcontentloaded", timeout=20000)
                title = await page.title()
                if videos:
                    if not effective_headless_override(headless_arg) and self._active_engine.startswith("ego_lite_existing_profile"):
                        _open_url_in_running_ego_lite(page.url)
                    lines = []
                    for idx, v in enumerate(videos[:5], start=1):
                        parts = [v.get("title", "Untitled")]
                        if v.get("channel"):
                            parts.append(f"by {v['channel']}")
                        if v.get("meta"):
                            parts.append(f"({v['meta']})")
                        lines.append(f"{idx}) {' '.join(parts)} — {v.get('url', '')}")
                    return scrub_text_secrets(
                        f"Opened in {self._active_engine} new tab ({page.url}). "
                        f"Page '{title}'. Recent videos:\n" + "\n".join(lines)
                    )

            extracted = await self._extract_universal_results(page)
            if click_first and extracted["items"]:
                first_href = next((it.get("url") for it in extracted["items"] if it.get("url", "").startswith("http")), "")
                if first_href:
                    ok_f, _, _ = validate_destination_url(first_href, require_allowlist=False)
                    if ok_f:
                        with suppress(Exception):
                            await page.goto(first_href, wait_until="domcontentloaded", timeout=20000)
                            extracted = await self._extract_universal_results(page)

            items = extracted["items"]
            if not effective_headless_override(headless_arg) and self._active_engine.startswith("ego_lite_existing_profile"):
                _open_url_in_running_ego_lite(extracted["url"])
            if items:
                formatted = "\n".join(
                    f"{idx}) {it['title']}" + (f" — {it['url']}" if it.get("url") else "")
                    for idx, it in enumerate(items[:5], start=1)
                )
                return scrub_text_secrets(
                    f"Opened in {self._active_engine} new tab ({extracted['url']}). "
                    f"Page '{extracted['title']}':\n{formatted}"
                )
            return scrub_text_secrets(
                f"Opened in {self._active_engine} new tab ({extracted['url']}). "
                f"Page '{extracted['title']}': {extracted['body_text']}"
            )

        new_tab_flag = bool(params.get("new_tab", False))
        page = await self.ensure_page(headless=headless_arg, new_tab=new_tab_flag)

        if action == "navigate":
            if not target_url:
                raise ValueError("target_url is required for navigate.")
            ok, _, reason = validate_destination_url(target_url, require_allowlist=False)
            if not ok:
                raise ValueError(reason)
            await page.goto(target_url, wait_until="domcontentloaded", timeout=20000)
            if not effective_headless_override(headless_arg) and self._active_engine.startswith("ego_lite_existing_profile"):
                _open_url_in_running_ego_lite(page.url)
            title = await page.title()
            return f"Navigated to {page.url} (Title: {title})."

        if action == "inspect_page":
            if target_url:
                ok, _, reason = validate_destination_url(target_url, require_allowlist=False)
                if not ok:
                    raise ValueError(reason)
                await page.goto(target_url, wait_until="domcontentloaded", timeout=20000)
            title = await page.title()
            headings = await page.eval_on_selector_all(
                "h1, h2, button, a, input",
                "els => els.slice(0, 20).map(e => (e.tagName + ':' + (e.innerText || e.getAttribute('aria-label') || e.getAttribute('name') || e.getAttribute('placeholder') || '').trim()).slice(0, 80))",
            )
            return scrub_text_secrets(f"Page '{title}' ({page.url}) controls: {headings}")

        if action == "extract_text":
            if target_url:
                ok, _, reason = validate_destination_url(target_url, require_allowlist=False)
                if not ok:
                    raise ValueError(reason)
                await page.goto(target_url, wait_until="domcontentloaded", timeout=20000)
            selector = str(params.get("selector", "body"))
            text = await page.inner_text(selector, timeout=10000)
            cleaned = scrub_text_secrets(" ".join(text.split()))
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
        if self._proactor_loop is not None and not self._proactor_loop.is_closed():
            await self._run_on_proactor(self._close_impl)
            return
        await self._close_impl()

    async def _close_impl(self) -> None:
        if self._context is not None:
            with suppress(Exception):
                await self._context.close()
        if self._browser is not None:
            with suppress(Exception):
                await self._browser.close()
        if self._playwright is not None:
            with suppress(Exception):
                await self._playwright.stop()
        self._page = None
        self._context = None
        self._browser = None
        self._playwright = None


def effective_headless_override(headless_arg: bool | None) -> bool:
    settings = get_settings()
    return bool(settings.BROWSER_HEADLESS if headless_arg is None else headless_arg)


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
        logger.exception("Browser automation '%s' failed", action)
        status = "failed"
        err_text = str(exc).strip() or repr(exc)
        summary = f"Automation error ({type(exc).__name__}): {err_text}"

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
