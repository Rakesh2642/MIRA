"""Deterministic desktop safety gateway: hands-off apps, ASK/ALLOW/BLOCK, & SHA-256 fingerprints."""

from __future__ import annotations

import hashlib
import json
import re

from app.modules.automation.policy import scrub_text_secrets

READ_ONLY_DESKTOP_OPS = {
    "capabilities",
    "list_windows",
    "get_active_window",
    "capture_screen",
    "capture_and_ocr",
    "inspect_accessibility",
    "find_control",
    "switch_window",
}

SUPERVISED_DESKTOP_ACTIONS = {
    "click",
    "invoke",
    "set_value",
    "focus",
    "type_text",
    "hotkey",
    "scroll",
    "open_app",
}

SAFE_LAUNCHABLE_APPS: dict[str, dict[str, str]] = {
    "notepad": {"exe": "notepad.exe", "label": "Notepad"},
    "calc": {"exe": "calc.exe", "label": "Calculator"},
    "calculator": {"exe": "calc.exe", "label": "Calculator"},
    "mspaint": {"exe": "mspaint.exe", "label": "Paint"},
    "paint": {"exe": "mspaint.exe", "label": "Paint"},
    "explorer": {"exe": "explorer.exe", "label": "File Explorer"},
    "files": {"exe": "explorer.exe", "label": "File Explorer"},
    "code": {"exe": "code", "label": "VS Code"},
    "vscode": {"exe": "code", "label": "VS Code"},
    "ego_lite": {"exe": "ego_lite", "label": "ego lite Browser"},
    "ego lite": {"exe": "ego_lite", "label": "ego lite Browser"},
    "edge": {"exe": "msedge.exe", "label": "Microsoft Edge"},
    "chrome": {"exe": "chrome.exe", "label": "Google Chrome"},
}

_BLOCKED_LAUNCH_APPS = {
    "powershell",
    "powershell.exe",
    "pwsh",
    "cmd",
    "cmd.exe",
    "regedit",
    "regedit.exe",
    "taskmgr",
    "taskmgr.exe",
    "1password",
    "1password.exe",
    "bitwarden",
    "bitwarden.exe",
    "keepass",
    "keepass.exe",
    "consent.exe",
    "credentialuibroker.exe",
}


def resolve_safe_app(app_name: str) -> tuple[str, dict[str, str] | None, str]:
    """Return ('allow'|'ask'|'block', app_meta, reason) for launching a desktop app."""
    cleaned = (app_name or "").strip().lower()
    if not cleaned:
        return "block", None, "Application name cannot be empty."
    if cleaned in _BLOCKED_LAUNCH_APPS or _BLOCKED_TITLE_RE.search(cleaned):
        return "block", None, f"Launching '{app_name}' is blocked by MIRA safety policy."
    if cleaned in SAFE_LAUNCHABLE_APPS:
        return "allow", SAFE_LAUNCHABLE_APPS[cleaned], f"Allowlisted productivity app '{SAFE_LAUNCHABLE_APPS[cleaned]['label']}' permitted."
    return "ask", {"exe": cleaned, "label": app_name.strip()}, f"Launching unrecognized app '{app_name}' requires explicit approval."

PROHIBITED_DESKTOP_ACTIONS = {
    "read_cookies",
    "read_keychain",
    "dump_credentials",
    "bypass_uac",
    "disable_defender",
    "shell_exec",
}

# Protected apps / windows MIRA refuses to read, screenshot, or control
_BLOCKED_PROCESS_NAMES = {
    "1password.exe",
    "bitwarden.exe",
    "keepass.exe",
    "keepassxc.exe",
    "lastpass.exe",
    "dashlane.exe",
    "consent.exe",
    "taskmgr.exe",
    "regedit.exe",
    "mmc.exe",
    "secpol.msc",
    "credwiz.exe",
}

_BLOCKED_TITLE_RE = re.compile(
    r"(?i)\b(1password|bitwarden|keepass|lastpass|keychain|credential manager|windows security|user account control|password vault|administrator:\s*windows powershell|registry editor|incognito|inprivate)\b|\.env\b"
)


def is_protected_window(window_title: str, process_name: str = "") -> tuple[bool, str]:
    """Check whether window belongs to the mandatory hands-off security blocklist."""
    proc = (process_name or "").strip().lower()
    if proc in _BLOCKED_PROCESS_NAMES:
        return True, f"Protected system/credential process '{process_name}' is blocked by MIRA desktop safety policy."
    title = (window_title or "").strip()
    if title and _BLOCKED_TITLE_RE.search(title):
        return True, f"Window matching protected credential/security context ('{scrub_text_secrets(title)[:60]}') is blocked by hands-off policy."
    return False, ""


def classify_desktop_operation(
    *,
    action: str,
    window_title: str = "",
    process_name: str = "",
) -> tuple[str, str]:
    """Return ('allow'|'ask'|'block', reason)."""
    act = action.strip().lower()
    if act in PROHIBITED_DESKTOP_ACTIONS:
        return "block", f"Action '{act}' is strictly prohibited by desktop safety policy."

    blocked, block_reason = is_protected_window(window_title, process_name)
    if blocked:
        return "block", block_reason

    if act in READ_ONLY_DESKTOP_OPS:
        return "allow", "Read-only desktop perception permitted."
    if act in SUPERVISED_DESKTOP_ACTIONS:
        return "ask", f"Desktop action '{act}' requires explicit human confirmation with verified target bounds."
    return "block", f"Unrecognized desktop action '{act}' blocked by default."


def mask_desktop_value(action: str, value: str) -> str:
    """Redact potential secret payloads in approval previews & audit logs."""
    cleaned = scrub_text_secrets(value or "")
    if len(cleaned) > 120:
        return cleaned[:117] + "..."
    return cleaned


def compute_desktop_fingerprint(
    *,
    approval_id: str,
    action: str,
    window_title: str,
    process_name: str,
    target_name: str,
    bounds: list[int],
    payload: dict[str, object],
) -> str:
    """Bind approval to exact verified target identity & bounding rectangle."""
    canonical = json.dumps(
        {
            "approval_id": approval_id,
            "action": action.strip().lower(),
            "window_title": window_title.strip(),
            "process_name": process_name.strip().lower(),
            "target_name": target_name.strip(),
            "bounds": bounds,
            "payload": payload,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return f"sha256:{hashlib.sha256(canonical.encode('utf-8')).hexdigest()}"
