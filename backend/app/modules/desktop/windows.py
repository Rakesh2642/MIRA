"""Windows native desktop perception & semantic/coordinate UI Automation adapter."""

from __future__ import annotations

import asyncio
import base64
import ctypes
import json
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import suppress
from ctypes import wintypes
from io import BytesIO
from pathlib import Path
from typing import Any

from PIL import ImageGrab

from app.modules.automation.policy import scrub_text_secrets
from app.modules.desktop.adapter import DesktopActionOutcome
from app.modules.desktop.safety import is_protected_window, resolve_safe_app


def _query_process_name(pid: int) -> str:
    if sys.platform != "win32" or pid <= 0:
        return ""
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    k32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
    handle = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(512)
        size = wintypes.DWORD(512)
        if k32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return Path(buf.value).name
        return ""
    finally:
        k32.CloseHandle(handle)


def _sync_enum_windows() -> list[dict[str, Any]]:
    if sys.platform != "win32":
        return []
    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    fg_hwnd = user32.GetForegroundWindow()
    results: list[dict[str, Any]] = []

    EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def _callback(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        title = buf.value.strip()
        if not title:
            return True
        rect = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        w = max(0, rect.right - rect.left)
        h = max(0, rect.bottom - rect.top)
        if w < 20 or h < 20:
            return True
        pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        proc_name = _query_process_name(int(pid.value))
        protected, _ = is_protected_window(title, proc_name)
        safe_title = "[PROTECTED_WINDOW]" if protected else scrub_text_secrets(title)
        results.append(
            {
                "hwnd": int(hwnd),
                "pid": int(pid.value),
                "process_name": proc_name or "unknown",
                "title": safe_title,
                "bounds": [int(rect.left), int(rect.top), int(w), int(h)],
                "is_foreground": int(hwnd) == int(fg_hwnd),
                "protected": protected,
            }
        )
        return True

    user32.EnumWindows(EnumWindowsProc(_callback), 0)
    results.sort(key=lambda r: (not r["is_foreground"], r["title"].lower()))
    return results[:40]


def _sync_capture_screen(bbox: tuple[int, int, int, int] | None = None) -> dict[str, Any]:
    img = ImageGrab.grab(bbox=bbox, all_screens=True) if bbox is None else ImageGrab.grab(bbox=bbox)
    orig_w, orig_h = img.size
    if orig_w > 960:
        ratio = 960.0 / float(orig_w)
        img = img.resize((960, max(1, int(orig_h * ratio))))
    buf = BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return {
        "width": orig_w,
        "height": orig_h,
        "preview_width": img.size[0],
        "preview_height": img.size[1],
        "image_base64_png": b64,
    }


def _sync_switch_window(hwnd: int) -> bool:
    if sys.platform != "win32" or hwnd <= 0:
        return False
    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    k32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
    SW_RESTORE = 9
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    fg = user32.GetForegroundWindow()
    cur_tid = k32.GetCurrentThreadId()
    fg_tid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
    if fg_tid and fg_tid != cur_tid:
        user32.AttachThreadInput(fg_tid, cur_tid, True)
    ok = bool(user32.SetForegroundWindow(hwnd))
    user32.BringWindowToTop(hwnd)
    if fg_tid and fg_tid != cur_tid:
        user32.AttachThreadInput(fg_tid, cur_tid, False)
    return ok or int(user32.GetForegroundWindow()) == int(hwnd)


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [("ki", _KEYBDINPUT), ("padding", ctypes.c_ubyte * 28)]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUT_UNION)]


_VK_MAP: dict[str, int] = {
    "ctrl": 0x11,
    "control": 0x11,
    "alt": 0x12,
    "shift": 0x10,
    "win": 0x5B,
    "enter": 0x0D,
    "return": 0x0D,
    "tab": 0x09,
    "esc": 0x1B,
    "escape": 0x1B,
    "space": 0x20,
    "backspace": 0x08,
    "delete": 0x2E,
    "up": 0x26,
    "down": 0x28,
    "left": 0x25,
    "right": 0x27,
}


def _sync_send_unicode_text(text: str) -> bool:
    if sys.platform != "win32" or not text:
        return False
    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    INPUT_KEYBOARD = 1
    KEYEVENTF_UNICODE = 0x0004
    KEYEVENTF_KEYUP = 0x0002
    events: list[_INPUT] = []
    for ch in text[:500]:
        code = ord(ch)
        for flags in (KEYEVENTF_UNICODE, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP):
            ki = _KEYBDINPUT(wVk=0, wScan=code, dwFlags=flags, time=0, dwExtraInfo=0)
            events.append(_INPUT(type=INPUT_KEYBOARD, u=_INPUT_UNION(ki=ki)))
    arr = (_INPUT * len(events))(*events)
    sent = user32.SendInput(len(events), arr, ctypes.sizeof(_INPUT))
    return sent > 0


def _sync_send_hotkey(combo: str) -> bool:
    if sys.platform != "win32" or not combo:
        return False
    parts = [p.strip().lower() for p in combo.split("+") if p.strip()]
    vks: list[int] = []
    for part in parts:
        if part in _VK_MAP:
            vks.append(_VK_MAP[part])
        elif len(part) == 1 and part.isalnum():
            vks.append(ord(part.upper()))
        elif part.startswith("f") and part[1:].isdigit():
            fn = int(part[1:])
            if 1 <= fn <= 12:
                vks.append(0x6F + fn)
    if not vks:
        return False
    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    INPUT_KEYBOARD = 1
    KEYEVENTF_KEYUP = 0x0002
    events: list[_INPUT] = []
    for vk in vks:
        events.append(_INPUT(type=INPUT_KEYBOARD, u=_INPUT_UNION(ki=_KEYBDINPUT(wVk=vk, wScan=0, dwFlags=0, time=0, dwExtraInfo=0))))
    for vk in reversed(vks):
        events.append(_INPUT(type=INPUT_KEYBOARD, u=_INPUT_UNION(ki=_KEYBDINPUT(wVk=vk, wScan=0, dwFlags=KEYEVENTF_KEYUP, time=0, dwExtraInfo=0))))
    arr = (_INPUT * len(events))(*events)
    return user32.SendInput(len(events), arr, ctypes.sizeof(_INPUT)) > 0


def _sync_ocr_png(png_bytes: bytes) -> dict[str, Any]:
    """Run built-in Windows.Media.Ocr on a PNG buffer without external binaries."""
    if sys.platform != "win32" or not png_bytes:
        return {"text": "", "lines": [], "source": "ocr"}
    tmp_path = ""
    try:
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
            tf.write(png_bytes)
            tmp_path = str(Path(tf.name).resolve())
        safe_path = tmp_path.replace("'", "''")
        ps_ocr = f"""
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.Streams.IRandomAccessStream,Windows.Storage,ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics,ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.SoftwareBitmap,Windows.Graphics,ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrResult,Windows.Foundation,ContentType=WindowsRuntime]
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {{ $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' }})[0]
function AwaitOp($op, $resultType) {{
    $netTask = $asTaskGeneric.MakeGenericMethod($resultType).Invoke($null, @($op))
    $netTask.Wait(6000) | Out-Null
    return $netTask.Result
}}
$fs = [System.IO.File]::OpenRead('{safe_path}')
try {{
    $stream = [System.IO.WindowsRuntimeStreamExtensions]::AsRandomAccessStream($fs)
    $decoder = AwaitOp ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $bitmap = AwaitOp ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
    if ($null -eq $engine) {{ Write-Output '{{"text":"","lines":[]}}'; exit 0 }}
    $ocrResult = AwaitOp ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
    $lines = New-Object System.Collections.ArrayList
    foreach ($ln in $ocrResult.Lines) {{
        $words = $ln.Words
        if ($words.Count -eq 0) {{ continue }}
        $minX = [int][Math]::Floor(($words | ForEach-Object {{ $_.BoundingRect.X }} | Measure-Object -Minimum).Minimum)
        $minY = [int][Math]::Floor(($words | ForEach-Object {{ $_.BoundingRect.Y }} | Measure-Object -Minimum).Minimum)
        $maxR = [int][Math]::Ceiling(($words | ForEach-Object {{ $_.BoundingRect.X + $_.BoundingRect.Width }} | Measure-Object -Maximum).Maximum)
        $maxB = [int][Math]::Ceiling(($words | ForEach-Object {{ $_.BoundingRect.Y + $_.BoundingRect.Height }} | Measure-Object -Maximum).Maximum)
        [void]$lines.Add([PSCustomObject]@{{
            text = $ln.Text
            bounds = @($minX, $minY, [Math]::Max(1, $maxR - $minX), [Math]::Max(1, $maxB - $minY))
            source = "ocr"
        }})
    }}
    [PSCustomObject]@{{
        text = [string]$ocrResult.Text
        lines = $lines
    }} | ConvertTo-Json -Compress -Depth 4
}} finally {{
    $fs.Dispose()
}}
"""
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_ocr],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        raw = proc.stdout.strip()
        if not raw:
            return {"text": "", "lines": [], "source": "ocr"}
        parsed = json.loads(raw)
        lines = parsed.get("lines") or []
        if isinstance(lines, dict):
            lines = [lines]
        cleaned_lines = [
            {
                "text": scrub_text_secrets(str(ln.get("text", "")))[:240],
                "bounds": ln.get("bounds") or [0, 0, 0, 0],
                "source": "ocr",
            }
            for ln in lines[:40]
            if str(ln.get("text", "")).strip()
        ]
        return {
            "text": scrub_text_secrets(str(parsed.get("text", "")))[:4000],
            "lines": cleaned_lines,
            "source": "ocr",
        }
    except Exception:
        return {"text": "", "lines": [], "source": "ocr"}
    finally:
        if tmp_path:
            with suppress(Exception):
                os.unlink(tmp_path)


def _sync_open_app(app_name: str) -> tuple[bool, str, str]:
    decision, meta, reason = resolve_safe_app(app_name)
    if decision == "block" or meta is None:
        return False, "blocked_sensitive_app", reason
    exe = meta["exe"]
    if sys.platform != "win32":
        return False, "unsupported", f"Desktop app launch for '{app_name}' is only active on Windows."

    resolved: str | None = shutil.which(exe)
    if exe == "ego_lite" and not resolved:
        candidates = [
            Path(os.environ.get("PROGRAMFILES", "")) / "Citro Labs" / "ego lite" / "Application" / "ego.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Citro Labs" / "ego lite" / "Application" / "ego.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "EgoLite" / "Application" / "ego.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "ego-lite" / "ego-lite.exe",
            Path(os.environ.get("PROGRAMFILES", "")) / "EgoLite" / "Application" / "ego.exe",
            Path(os.environ.get("PROGRAMFILES(X86)", "")) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
        ]
        resolved = next((str(p) for p in candidates if str(p) and p.exists()), None)
    if not resolved and exe.endswith(".exe"):
        sys32 = Path(os.environ.get("WINDIR", "C:\\Windows")) / "System32" / exe
        if sys32.exists():
            resolved = str(sys32)
    if not resolved:
        resolved = shutil.which(exe) or exe

    try:
        flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        subprocess.Popen([resolved], creationflags=flags, close_fds=True)
        return True, "", f"Launched {meta['label']} ({Path(resolved).name})."
    except Exception as exc:
        return False, "target_not_found", f"Could not launch '{meta['label']}': {exc}"


def _sync_uia_controls(target_hwnd: int | None = None, limit: int = 25) -> list[dict[str, Any]]:
    """Query Windows UI Automation tree cleanly in an isolated PowerShell helper with timeout."""
    if sys.platform != "win32":
        return []
    hwnd_expr = (
        f"[IntPtr]{int(target_hwnd)}"
        if target_hwnd
        else "[WinFg]::GetForegroundWindow()"
    )
    ps_script = f"""
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class WinFg {{
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
}}
"@
$hwnd = {hwnd_expr}
if ($hwnd -eq [IntPtr]::Zero) {{ Write-Output "[]"; exit 0 }}
$root = [System.Windows.Automation.AutomationElement]::FromHandle($hwnd)
if ($null -eq $root) {{ Write-Output "[]"; exit 0 }}
$cond = [System.Windows.Automation.Condition]::TrueCondition
$elems = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond)
$out = New-Object System.Collections.ArrayList
foreach ($el in $elems) {{
    try {{
        $c = $el.Current
        $name = ($c.Name | Out-String).Trim()
        if ([string]::IsNullOrWhiteSpace($name)) {{ continue }}
        $rect = $c.BoundingRectangle
        if ($rect.IsEmpty -or $rect.Width -le 0 -or $rect.Height -le 0) {{ continue }}
        $obj = [PSCustomObject]@{{
            name = $name.Substring(0, [Math]::Min(120, $name.Length))
            role = ($c.ControlType.ProgrammaticName -replace '^ControlType\\.', '').ToLower()
            enabled = [bool]$c.IsEnabled
            bounds = @([int]$rect.Left, [int]$rect.Top, [int]$rect.Width, [int]$rect.Height)
            source = "accessibility"
        }}
        [void]$out.Add($obj)
        if ($out.Count -ge {int(limit)}) {{ break }}
    }} catch {{}}
}}
$out | ConvertTo-Json -Compress
"""
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=6,
            check=False,
        )
        raw = proc.stdout.strip()
        if not raw:
            return []
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return [parsed]
        return parsed if isinstance(parsed, list) else []
    except Exception:
        return []


def _sync_invoke_or_click(
    *,
    action: str,
    hwnd: int,
    target_name: str,
    bounds: list[int],
    value: str,
) -> tuple[bool, str, str]:
    """Perform semantic UIA invoke/value first, falling back cleanly to verified coordinate click."""
    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    if hwnd > 0:
        with suppress(Exception):
            user32.SetForegroundWindow(hwnd)

    # Attempt semantic UI Automation invoke or set_value when target_name is known
    if action in {"invoke", "click", "set_value"} and target_name:
        safe_name = target_name.replace("'", "''")
        safe_val = value.replace("'", "''")
        ps_act = f"""
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$root = [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]{int(hwnd)})
if ($null -eq $root) {{ Write-Output "NOT_FOUND"; exit 0 }}
$prop = [System.Windows.Automation.AutomationElement]::NameProperty
$cond = New-Object System.Windows.Automation.PropertyCondition($prop, '{safe_name}')
$el = $root.FindFirst([System.Windows.Automation.TreeScope]::Descendants, $cond)
if ($null -eq $el) {{ Write-Output "NOT_FOUND"; exit 0 }}
try {{
    if ('{action}' -eq 'set_value') {{
        $vp = $el.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern)
        $vp.SetValue('{safe_val}')
        Write-Output "UIA_VALUE_OK"
        exit 0
    }}
    $ip = $el.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern)
    $ip.Invoke()
    Write-Output "UIA_INVOKE_OK"
}} catch {{
    Write-Output "UIA_FALLBACK"
}}
"""
        with suppress(Exception):
            res = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_act],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            out = res.stdout.strip()
            if out in {"UIA_INVOKE_OK", "UIA_VALUE_OK"}:
                return True, "accessibility", f"Semantic UIAutomation ({out}) executed on '{target_name}'."

    if action == "focus" and hwnd > 0:
        _sync_switch_window(hwnd)
        return True, "accessibility", f"Focused window HWND={hwnd}."

    if action == "type_text":
        if hwnd > 0:
            _sync_switch_window(hwnd)
        if _sync_send_unicode_text(value):
            return True, "accessibility", f"Typed {len(value)} character(s) via Win32 SendInput."
        return False, "accessibility", "Failed to inject unicode keyboard input."

    if action == "hotkey":
        if hwnd > 0:
            _sync_switch_window(hwnd)
        if _sync_send_hotkey(value):
            return True, "accessibility", f"Sent hotkey '{value}' via Win32 SendInput."
        return False, "accessibility", f"Invalid or unsupported hotkey '{value}'."

    if len(bounds) == 4 and bounds[2] > 0 and bounds[3] > 0:
        cx = int(bounds[0] + bounds[2] / 2)
        cy = int(bounds[1] + bounds[3] / 2)
        if action in {"click", "invoke"}:
            user32.SetCursorPos(cx, cy)
            user32.mouse_event(0x0002, 0, 0, 0, 0)  # MOUSEEVENTF_LEFTDOWN
            user32.mouse_event(0x0004, 0, 0, 0, 0)  # MOUSEEVENTF_LEFTUP
            return True, "coordinate_verified", f"Clicked verified center ({cx}, {cy}) inside target bounds."

    return False, "accessibility", "Control not found or semantic pattern unavailable."


class WindowsDesktopAdapter:
    """Windows desktop perception & guarded UI Automation implementation."""

    def capabilities(self) -> dict[str, Any]:
        return {
            "platform": "win32",
            "active_host": sys.platform == "win32",
            "window_discovery": True,
            "screenshots": True,
            "accessibility": True,
            "ocr": True,
            "native_actions": True,
            "note": "Win32 user32 + PIL.ImageGrab + System.Windows.Automation enabled.",
        }

    async def list_windows(self) -> list[dict[str, Any]]:
        return await asyncio.to_thread(_sync_enum_windows)

    async def get_active_window(self) -> dict[str, Any]:
        windows = await self.list_windows()
        fg = next((w for w in windows if w.get("is_foreground")), None)
        if fg is not None:
            return {"ok": True, "window": fg}
        return {"ok": False, "error_code": "target_not_found", "message": "No visible foreground window detected."}

    async def capture_screen(self, window_title: str | None = None) -> dict[str, Any]:
        windows = await self.list_windows()
        target_win: dict[str, Any] | None = None
        if window_title:
            low = window_title.strip().lower()
            target_win = next((w for w in windows if low in str(w.get("title", "")).lower()), None)
        else:
            target_win = next((w for w in windows if w.get("is_foreground")), None)

        # Refuse capture if any protected foreground/requested window is matched
        if target_win and target_win.get("protected"):
            return {
                "ok": False,
                "error_code": "blocked_sensitive_app",
                "message": "Screenshot refused: target window matches hands-off credential/security policy.",
            }
        # Also refuse whole-screen capture if foreground window is protected
        fg = next((w for w in windows if w.get("is_foreground")), None)
        if fg and fg.get("protected"):
            return {
                "ok": False,
                "error_code": "blocked_sensitive_app",
                "message": "Screenshot refused: foreground window is protected by desktop safety policy.",
            }

        bbox: tuple[int, int, int, int] | None = None
        if target_win and len(target_win.get("bounds", [])) == 4:
            x, y, w, h = target_win["bounds"]
            if w > 0 and h > 0:
                bbox = (x, y, x + w, y + h)

        try:
            shot = await asyncio.to_thread(_sync_capture_screen, bbox)
            return {
                "ok": True,
                "window": target_win or {"title": "Primary Display", "bounds": [0, 0, shot["width"], shot["height"]]},
                **shot,
            }
        except Exception as exc:
            return {
                "ok": False,
                "error_code": "permission_denied",
                "message": f"Screen capture unavailable ({type(exc).__name__}): {exc}",
            }

    async def capture_and_ocr(self, window_title: str | None = None) -> dict[str, Any]:
        shot = await self.capture_screen(window_title=window_title)
        if not shot.get("ok"):
            return {
                "ok": False,
                "error_code": shot.get("error_code", "permission_denied"),
                "message": shot.get("message", "Capture failed before OCR."),
                "text": "",
                "lines": [],
                "source": "ocr",
            }
        raw_png = base64.b64decode(shot.get("image_base64_png", "") or b"")
        ocr = await asyncio.to_thread(_sync_ocr_png, raw_png)
        return {
            "ok": True,
            "window": shot.get("window"),
            "width": shot.get("width", 0),
            "height": shot.get("height", 0),
            "text": ocr.get("text", ""),
            "lines": ocr.get("lines", []),
            "source": "ocr",
        }

    async def switch_window(self, window_title: str) -> dict[str, Any]:
        windows = await self.list_windows()
        needle = window_title.strip().lower()
        target_win = next(
            (w for w in windows if needle and needle in str(w.get("title", "")).lower()),
            None,
        )
        if target_win is None:
            target_win = next(
                (w for w in windows if needle and needle in str(w.get("process_name", "")).lower()),
                None,
            )
        if target_win is None:
            return {
                "ok": False,
                "error_code": "target_not_found",
                "message": f"No visible open window matched '{window_title}'.",
            }
        if target_win.get("protected"):
            return {
                "ok": False,
                "error_code": "blocked_sensitive_app",
                "message": "Refused to focus protected credential/security window.",
            }
        ok = await asyncio.to_thread(_sync_switch_window, int(target_win["hwnd"]))
        return {
            "ok": ok,
            "error_code": "" if ok else "permission_denied",
            "window": target_win,
            "message": f"Switched focus to '{target_win['title']}'." if ok else f"Windows blocked foreground switch for '{target_win['title']}'.",
        }

    async def open_app(self, app_name: str) -> dict[str, Any]:
        ok, err, msg = await asyncio.to_thread(_sync_open_app, app_name)
        return {
            "ok": ok,
            "error_code": err,
            "message": msg,
            "app_name": app_name,
        }

    async def inspect_accessibility(
        self, window_title: str | None = None, limit: int = 30
    ) -> dict[str, Any]:
        windows = await self.list_windows()
        target_win: dict[str, Any] | None = None
        if window_title:
            low = window_title.strip().lower()
            target_win = next((w for w in windows if low in str(w.get("title", "")).lower()), None)
        else:
            target_win = next((w for w in windows if w.get("is_foreground")), None)

        if target_win and target_win.get("protected"):
            return {
                "ok": False,
                "error_code": "blocked_sensitive_app",
                "controls": [],
                "message": "Accessibility inspection blocked on protected window.",
            }

        hwnd = int(target_win["hwnd"]) if target_win else 0
        controls = await asyncio.to_thread(_sync_uia_controls, hwnd or None, limit)
        for c in controls:
            if isinstance(c.get("name"), str):
                c["name"] = scrub_text_secrets(c["name"])
        return {
            "ok": True,
            "window": target_win,
            "controls": controls,
        }

    async def find_control(
        self,
        *,
        name: str,
        role: str | None = None,
        window_title: str | None = None,
    ) -> dict[str, Any]:
        inspected = await self.inspect_accessibility(window_title=window_title, limit=40)
        if not inspected.get("ok"):
            return inspected
        needle = name.strip().lower()
        role_needle = (role or "").strip().lower()
        controls = inspected.get("controls", [])
        for ctrl in controls:
            cname = str(ctrl.get("name", "")).lower()
            crole = str(ctrl.get("role", "")).lower()
            if needle in cname and (not role_needle or role_needle in crole):
                return {
                    "ok": True,
                    "window": inspected.get("window"),
                    "target": ctrl,
                    "source": ctrl.get("source", "accessibility"),
                }
        return {
            "ok": False,
            "error_code": "target_not_found",
            "window": inspected.get("window"),
            "target": None,
            "message": f"Control '{name}' not found in accessible controls.",
        }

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
        blocked, block_reason = is_protected_window(window_title, process_name)
        if blocked:
            return DesktopActionOutcome(
                ok=False,
                action=action,
                error_code="blocked_sensitive_app",
                message=block_reason,
            )

        if action.strip().lower() == "open_app":
            res = await self.open_app(target_name or value)
            after = await self.get_active_window()
            return DesktopActionOutcome(
                ok=bool(res.get("ok")),
                action="open_app",
                error_code=str(res.get("error_code", "")),
                message=str(res.get("message", "")),
                target_source="os_launcher",
                after_state=after.get("window") or {},
            )

        windows = await self.list_windows()
        low_title = window_title.strip().lower()
        matched_win = next(
            (w for w in windows if low_title and low_title in str(w.get("title", "")).lower()),
            None,
        )
        if matched_win is None:
            return DesktopActionOutcome(
                ok=False,
                action=action,
                error_code="stale_target",
                message=f"Target window '{window_title}' is no longer open or visible.",
            )

        # Verify coordinates lie within current window bounds before acting
        wb = matched_win.get("bounds", [0, 0, 0, 0])
        if len(bounds) == 4 and bounds[2] > 0 and bounds[3] > 0 and len(wb) == 4:
            cx, cy = bounds[0] + bounds[2] // 2, bounds[1] + bounds[3] // 2
            if not (wb[0] - 10 <= cx <= wb[0] + wb[2] + 10 and wb[1] - 10 <= cy <= wb[1] + wb[3] + 10):
                return DesktopActionOutcome(
                    ok=False,
                    action=action,
                    error_code="stale_target",
                    message="Target bounds shifted outside current window geometry; re-inspect required.",
                )

        ok, src, msg = await asyncio.to_thread(
            _sync_invoke_or_click,
            action=action,
            hwnd=int(matched_win["hwnd"]),
            target_name=target_name,
            bounds=bounds,
            value=value,
        )
        after = await self.get_active_window()
        return DesktopActionOutcome(
            ok=ok,
            action=action,
            error_code="" if ok else "target_not_found",
            message=msg,
            target_source=src,
            after_state=after.get("window") or {},
        )
