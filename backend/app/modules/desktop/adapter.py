"""Platform-agnostic DesktopAdapter protocol and OS capability matrix."""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class DesktopActionOutcome:
    ok: bool
    action: str
    error_code: str = ""  # permission_denied|unsupported|target_not_found|stale_target|blocked_sensitive_app|emergency_stopped
    message: str = ""
    target_source: str = ""
    after_state: dict[str, Any] = field(default_factory=dict)


class DesktopAdapter(Protocol):
    """Unified interface so the MIRA agent stays completely OS-agnostic."""

    def capabilities(self) -> dict[str, Any]: ...

    async def list_windows(self) -> list[dict[str, Any]]: ...

    async def get_active_window(self) -> dict[str, Any]: ...

    async def capture_screen(self, window_title: str | None = None) -> dict[str, Any]: ...

    async def capture_and_ocr(self, window_title: str | None = None) -> dict[str, Any]: ...

    async def switch_window(self, window_title: str) -> dict[str, Any]: ...

    async def open_app(self, app_name: str) -> dict[str, Any]: ...

    async def inspect_accessibility(
        self, window_title: str | None = None, limit: int = 30
    ) -> dict[str, Any]: ...

    async def find_control(
        self,
        *,
        name: str,
        role: str | None = None,
        window_title: str | None = None,
    ) -> dict[str, Any]: ...

    async def perform_action(
        self,
        *,
        action: str,
        window_title: str,
        process_name: str,
        target_name: str,
        target_role: str,
        bounds: list[int],
        value: str = "",
    ) -> DesktopActionOutcome: ...


class MacOSDesktopAdapter:
    """Honest capability reporter for macOS when running outside Darwin/AX host."""

    def capabilities(self) -> dict[str, Any]:
        return {
            "platform": "darwin",
            "active_host": sys.platform == "darwin",
            "window_discovery": False,
            "screenshots": False,
            "accessibility": False,
            "ocr": False,
            "native_actions": False,
            "permission_requirements": [
                "System Settings -> Privacy & Security -> Accessibility",
                "System Settings -> Privacy & Security -> Screen Recording",
            ],
            "note": "Requires macOS Swift/AXUIElement helper running on Darwin host.",
        }

    async def list_windows(self) -> list[dict[str, Any]]:
        return []

    async def get_active_window(self) -> dict[str, Any]:
        return {"ok": False, "error_code": "unsupported", "message": "macOS adapter not running on Darwin host."}

    async def capture_screen(self, window_title: str | None = None) -> dict[str, Any]:
        return {"ok": False, "error_code": "unsupported", "message": "Screen capture unsupported on this host for macOS adapter."}

    async def capture_and_ocr(self, window_title: str | None = None) -> dict[str, Any]:
        return {"ok": False, "error_code": "unsupported", "text": "", "lines": [], "message": "macOS Vision OCR unsupported outside Darwin host."}

    async def switch_window(self, window_title: str) -> dict[str, Any]:
        return {"ok": False, "error_code": "unsupported", "message": "macOS window switching unsupported outside Darwin host."}

    async def open_app(self, app_name: str) -> dict[str, Any]:
        return {"ok": False, "error_code": "unsupported", "message": "macOS app launch unsupported outside Darwin host."}

    async def inspect_accessibility(
        self, window_title: str | None = None, limit: int = 30
    ) -> dict[str, Any]:
        return {"ok": False, "error_code": "unsupported", "controls": []}

    async def find_control(
        self,
        *,
        name: str,
        role: str | None = None,
        window_title: str | None = None,
    ) -> dict[str, Any]:
        return {"ok": False, "error_code": "unsupported", "target": None}

    async def perform_action(
        self,
        *,
        action: str,
        window_title: str,
        process_name: str,
        target_name: str,
        target_role: str,
        bounds: list[int],
        value: str = "",
    ) -> DesktopActionOutcome:
        return DesktopActionOutcome(
            ok=False,
            action=action,
            error_code="unsupported",
            message="macOS AXUIElement action unsupported outside Darwin host.",
        )


class LinuxDesktopAdapter:
    """Honest capability reporter for Linux X11/Wayland session limits."""

    def capabilities(self) -> dict[str, Any]:
        return {
            "platform": "linux",
            "active_host": sys.platform.startswith("linux"),
            "window_discovery": False,
            "screenshots": False,
            "accessibility": False,
            "ocr": False,
            "native_actions": False,
            "note": "Linux path uses X11/XWayland windows + xdg-desktop-portal screenshots; native input varies by compositor.",
        }

    async def list_windows(self) -> list[dict[str, Any]]:
        return []

    async def get_active_window(self) -> dict[str, Any]:
        return {"ok": False, "error_code": "unsupported", "message": "Linux desktop helper not active on this host."}

    async def capture_screen(self, window_title: str | None = None) -> dict[str, Any]:
        return {"ok": False, "error_code": "unsupported", "message": "Linux screenshot portal adapter not active on this host."}

    async def capture_and_ocr(self, window_title: str | None = None) -> dict[str, Any]:
        return {"ok": False, "error_code": "unsupported", "text": "", "lines": [], "message": "Linux OCR helper not active on this host."}

    async def switch_window(self, window_title: str) -> dict[str, Any]:
        return {"ok": False, "error_code": "unsupported", "message": "Linux window switching unsupported on this host."}

    async def open_app(self, app_name: str) -> dict[str, Any]:
        return {"ok": False, "error_code": "unsupported", "message": "Linux app launch unsupported on this host."}

    async def inspect_accessibility(
        self, window_title: str | None = None, limit: int = 30
    ) -> dict[str, Any]:
        return {"ok": False, "error_code": "unsupported", "controls": []}

    async def find_control(
        self,
        *,
        name: str,
        role: str | None = None,
        window_title: str | None = None,
    ) -> dict[str, Any]:
        return {"ok": False, "error_code": "unsupported", "target": None}

    async def perform_action(
        self,
        *,
        action: str,
        window_title: str,
        process_name: str,
        target_name: str,
        target_role: str,
        bounds: list[int],
        value: str = "",
    ) -> DesktopActionOutcome:
        return DesktopActionOutcome(
            ok=False,
            action=action,
            error_code="unsupported",
            message="Linux desktop input injection unsupported on this host.",
        )


def get_desktop_adapter() -> DesktopAdapter:
    if sys.platform == "win32":
        from app.modules.desktop.windows import WindowsDesktopAdapter

        return WindowsDesktopAdapter()
    if sys.platform == "darwin":
        return MacOSDesktopAdapter()
    return LinuxDesktopAdapter()
