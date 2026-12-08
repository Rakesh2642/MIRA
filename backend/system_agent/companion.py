"""Windows System-Wide Companion Agent for MIRA.

Provides:
- Global Win32 hotkeys (`Alt+Shift+M` summon/focus HUD from any app, `Alt+Shift+S` Emergency Stop)
- Always-on-top floating glass pill + expandable command HUD
- Live active window, synced browser tabs (`ego lite`), WinRT OCR screen read, window switch, & chat dispatch
- `--check-self` headless self-check mode for automated verification
"""

from __future__ import annotations

import argparse
import ctypes
import json
import logging
import os
import queue
import sys
import threading
from ctypes import wintypes
from typing import Any

import httpx

logger = logging.getLogger(__name__)

MOD_ALT = 0x0001
MOD_SHIFT = 0x0004
WM_HOTKEY = 0x0312
HOTKEY_SUMMON_ID = 1
HOTKEY_ESTOP_ID = 2

HOTKEY_SPEC = {
    "summon": {"id": HOTKEY_SUMMON_ID, "label": "Alt+Shift+M", "modifiers": MOD_ALT | MOD_SHIFT, "vk": ord("M")},
    "emergency_stop": {"id": HOTKEY_ESTOP_ID, "label": "Alt+Shift+S", "modifiers": MOD_ALT | MOD_SHIFT, "vk": ord("S")},
}


class MiraBackendClient:
    """Thin HTTP client talking to the local MIRA FastAPI server."""

    def __init__(self, base_url: str = "http://127.0.0.1:8000", token: str = "") -> None:
        self.base_url = base_url.rstrip("/")
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if token.strip():
            headers["Authorization"] = f"Bearer {token.strip()}"
        self._client = httpx.Client(base_url=self.base_url, headers=headers, timeout=12.0)

    def close(self) -> None:
        self._client.close()

    def get_active_window(self) -> dict[str, Any]:
        resp = self._client.get("/api/v1/desktop/active-window")
        resp.raise_for_status()
        return resp.json()

    def list_windows(self) -> list[dict[str, Any]]:
        resp = self._client.get("/api/v1/desktop/windows")
        resp.raise_for_status()
        return resp.json()

    def get_synced_tabs(self) -> dict[str, Any]:
        resp = self._client.get("/api/v1/automation/extension/tabs")
        resp.raise_for_status()
        return resp.json()

    def capture_ocr(self, window_title: str | None = None) -> dict[str, Any]:
        resp = self._client.post("/api/v1/desktop/ocr", json={"window_title": window_title})
        resp.raise_for_status()
        return resp.json()

    def switch_window(self, window_title: str) -> dict[str, Any]:
        resp = self._client.post("/api/v1/desktop/switch-window", json={"window_title": window_title})
        resp.raise_for_status()
        return resp.json()

    def enqueue_extension_command(self, command_type: str, payload: dict[str, Any]) -> dict[str, Any]:
        resp = self._client.post(
            "/api/v1/automation/extension/commands",
            json={"command_type": command_type, "payload": payload},
        )
        resp.raise_for_status()
        return resp.json()

    def ask_mira(self, content: str, conversation_id: str | None = None) -> dict[str, Any]:
        body: dict[str, Any] = {"content": content, "mode": "balanced"}
        if conversation_id:
            body["conversation_id"] = conversation_id
        resp = self._client.post("/api/v1/chat", json=body)
        resp.raise_for_status()
        return resp.json()

    def emergency_stop(self, reason: str = "Global Alt+Shift+S Emergency Stop") -> dict[str, Any]:
        resp = self._client.post("/api/v1/desktop/emergency-stop", params={"reason": reason})
        resp.raise_for_status()
        return resp.json()


def format_hud_summary(active_win: dict[str, Any] | None, tabs: list[dict[str, Any]]) -> str:
    win = (active_win or {}).get("window") or {}
    title = str(win.get("title") or "No active window").strip()
    if len(title) > 34:
        title = title[:31] + "..."
    return f"MIRA  |  {title}  |  {len(tabs)} tabs"


class HotkeyListener(threading.Thread):
    """Registers Win32 global hotkeys and emits events onto a thread-safe queue."""

    def __init__(self, event_queue: queue.Queue[str]) -> None:
        super().__init__(daemon=True, name="mira-hotkey-listener")
        self.event_queue = event_queue
        self._stop_event = threading.Event()
        self._thread_id: int | None = None

    def stop(self) -> None:
        self._stop_event.set()
        if sys.platform == "win32" and self._thread_id:
            ctypes.windll.user32.PostThreadMessageW(self._thread_id, 0x0012, 0, 0)  # WM_QUIT

    def run(self) -> None:
        if sys.platform != "win32":
            return
        user32 = ctypes.windll.user32
        k32 = ctypes.windll.kernel32
        self._thread_id = int(k32.GetCurrentThreadId())

        for spec in HOTKEY_SPEC.values():
            user32.RegisterHotKey(None, spec["id"], spec["modifiers"], spec["vk"])

        msg = wintypes.MSG()
        try:
            while not self._stop_event.is_set():
                ret = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if ret <= 0:
                    break
                if msg.message == WM_HOTKEY:
                    if msg.wParam == HOTKEY_SUMMON_ID:
                        self.event_queue.put("summon")
                    elif msg.wParam == HOTKEY_ESTOP_ID:
                        self.event_queue.put("emergency_stop")
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            for spec in HOTKEY_SPEC.values():
                user32.UnregisterHotKey(None, spec["id"])


def run_companion_ui(api_url: str, token: str = "") -> None:
    import tkinter as tk
    from tkinter import scrolledtext

    client = MiraBackendClient(base_url=api_url, token=token)
    events: queue.Queue[str] = queue.Queue()
    listener = HotkeyListener(events)
    listener.start()

    root = tk.Tk()
    root.title("MIRA System Companion")
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    if sys.platform == "win32":
        root.attributes("-alpha", 0.95)
    root.configure(bg="#0d0920")

    screen_w = root.winfo_screenwidth()
    root.geometry(f"+{max(20, screen_w - 440)}+18")

    state: dict[str, Any] = {
        "expanded": False,
        "conversation_id": None,
        "tabs": [],
        "windows": [],
        "drag_x": 0,
        "drag_y": 0,
    }

    # --- Top Glass Pill ---
    pill_frame = tk.Frame(root, bg="#171033", highlightbackground="#7c3aed", highlightthickness=1, padx=10, pady=6)
    pill_frame.pack(fill="x")

    summary_var = tk.StringVar(value="MIRA  |  System Agent Ready (Alt+Shift+M)")
    summary_lbl = tk.Label(pill_frame, textvariable=summary_var, bg="#171033", fg="#ede9fe", font=("Segoe UI", 9, "bold"))
    summary_lbl.pack(side="left", padx=(0, 8))

    def _start_drag(event: tk.Event[Any]) -> None:
        state["drag_x"] = event.x
        state["drag_y"] = event.y

    def _on_drag(event: tk.Event[Any]) -> None:
        nx = root.winfo_x() + (event.x - state["drag_x"])
        ny = root.winfo_y() + (event.y - state["drag_y"])
        root.geometry(f"+{nx}+{ny}")

    pill_frame.bind("<Button-1>", _start_drag)
    pill_frame.bind("<B1-Motion>", _on_drag)
    summary_lbl.bind("<Button-1>", _start_drag)
    summary_lbl.bind("<B1-Motion>", _on_drag)

    hud_frame = tk.Frame(root, bg="#0d0920", highlightbackground="#4c1d95", highlightthickness=1, padx=10, pady=8)

    def toggle_hud(force_open: bool | None = None) -> None:
        next_open = (not state["expanded"]) if force_open is None else force_open
        state["expanded"] = next_open
        if next_open:
            hud_frame.pack(fill="both", expand=True, pady=(4, 0))
            cmd_entry.focus_set()
            refresh_live_context()
        else:
            hud_frame.pack_forget()

    def trigger_estop() -> None:
        def _worker() -> None:
            try:
                client.emergency_stop("Companion HUD / Alt+Shift+S Emergency Stop")
                root.after(0, lambda: append_log("EMERGENCY STOP triggered across desktop & browser runs."))
            except Exception as exc:
                msg = f"Emergency stop error: {exc}"
                root.after(0, lambda m=msg: append_log(m))

        threading.Thread(target=_worker, daemon=True).start()

    tk.Button(
        pill_frame, text="HUD", command=lambda: toggle_hud(None),
        bg="#6d28d9", fg="#ffffff", relief="flat", font=("Segoe UI", 8, "bold"), padx=8, pady=2, cursor="hand2"
    ).pack(side="left", padx=2)
    tk.Button(
        pill_frame, text="STOP", command=trigger_estop,
        bg="#be123c", fg="#ffffff", relief="flat", font=("Segoe UI", 8, "bold"), padx=8, pady=2, cursor="hand2"
    ).pack(side="left", padx=2)
    tk.Button(
        pill_frame, text="X", command=root.destroy,
        bg="#261c47", fg="#cbd5e1", relief="flat", font=("Segoe UI", 8), padx=6, pady=2, cursor="hand2"
    ).pack(side="left", padx=(4, 0))

    # --- Expandable Command HUD ---
    entry_row = tk.Frame(hud_frame, bg="#0d0920")
    entry_row.pack(fill="x", pady=(0, 6))
    cmd_entry = tk.Entry(entry_row, bg="#191236", fg="#f8fafc", insertbackground="#c4b5fd", relief="flat", font=("Segoe UI", 10), width=34)
    cmd_entry.pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 6))

    log_box = scrolledtext.ScrolledText(hud_frame, width=46, height=9, bg="#120c29", fg="#e2e8f0", relief="flat", font=("Consolas", 9), wrap="word")

    def append_log(text: str) -> None:
        log_box.configure(state="normal")
        log_box.insert("end", f"{text}\n")
        log_box.see("end")
        log_box.configure(state="disabled")

    def run_command() -> None:
        query = cmd_entry.get().strip()
        if not query:
            return
        cmd_entry.delete(0, "end")
        append_log(f"> {query}")

        def _worker() -> None:
            try:
                res = client.ask_mira(query, conversation_id=state["conversation_id"])
                state["conversation_id"] = res.get("conversation_id") or state["conversation_id"]
                reply = str((res.get("assistant_message") or {}).get("content") or res.get("reply") or "Done.")
                root.after(0, lambda r=reply: append_log(f"MIRA: {r}\n"))
            except Exception as exc:
                msg = f"Error: {exc}\n"
                root.after(0, lambda m=msg: append_log(m))

        threading.Thread(target=_worker, daemon=True).start()

    cmd_entry.bind("<Return>", lambda _e: run_command())
    tk.Button(
        entry_row, text="Send", command=run_command,
        bg="#7c3aed", fg="#ffffff", relief="flat", font=("Segoe UI", 9, "bold"), padx=10, pady=4, cursor="hand2"
    ).pack(side="left")

    actions_row = tk.Frame(hud_frame, bg="#0d0920")
    actions_row.pack(fill="x", pady=(0, 6))

    def run_ocr() -> None:
        def _worker() -> None:
            try:
                res = client.capture_ocr()
                snippet = str(res.get("text") or "").strip()[:500] or "(no OCR text recognized)"
                root.after(0, lambda s=snippet: append_log(f"[OCR Screen]\n{s}\n"))
            except Exception as exc:
                msg = f"OCR error: {exc}"
                root.after(0, lambda m=msg: append_log(m))

        threading.Thread(target=_worker, daemon=True).start()

    tk.Button(
        actions_row, text="Read Screen (OCR)", command=run_ocr,
        bg="#261c47", fg="#e9d5ff", relief="flat", font=("Segoe UI", 8), padx=8, pady=3, cursor="hand2"
    ).pack(side="left", padx=(0, 4))

    tabs_frame = tk.Frame(hud_frame, bg="#0d0920")
    tabs_frame.pack(fill="x", pady=(0, 6))
    tk.Label(tabs_frame, text="Synced Browser Tabs & Windows (click to switch):", bg="#0d0920", fg="#a78bfa", font=("Segoe UI", 8, "bold")).pack(anchor="w")
    tabs_list = tk.Listbox(tabs_frame, height=4, bg="#161032", fg="#e2e8f0", selectbackground="#6d28d9", relief="flat", font=("Segoe UI", 8))
    tabs_list.pack(fill="x", pady=(2, 0))

    def on_select_item(_evt: Any) -> None:
        sel = tabs_list.curselection()
        if not sel:
            return
        idx = sel[0]
        tabs: list[dict[str, Any]] = state["tabs"]
        if idx < len(tabs):
            t = tabs[idx]
            threading.Thread(
                target=lambda: client.enqueue_extension_command("switch_tab", {"tab_id": t.get("tab_id"), "url": t.get("url")}),
                daemon=True,
            ).start()
            append_log(f"Switching browser tab -> {t.get('title') or t.get('url')}")
        else:
            win_idx = idx - len(tabs)
            wins: list[dict[str, Any]] = state["windows"]
            if 0 <= win_idx < len(wins):
                w = wins[win_idx]
                threading.Thread(
                    target=lambda: client.switch_window(str(w.get("title", ""))),
                    daemon=True,
                ).start()
                append_log(f"Switching desktop window -> {w.get('title')}")

    tabs_list.bind("<<ListboxSelect>>", on_select_item)
    log_box.pack(fill="both", expand=True)
    append_log("Hotkeys active: Alt+Shift+M (toggle HUD), Alt+Shift+S (Emergency Stop).")

    def refresh_live_context() -> None:
        def _worker() -> None:
            try:
                active = client.get_active_window()
                tab_res = client.get_synced_tabs()
                wins = client.list_windows()
                tabs = tab_res.get("tabs") or []
                state["tabs"] = tabs
                state["windows"] = wins
                label_text = format_hud_summary(active, tabs)

                def _apply() -> None:
                    summary_var.set(label_text)
                    tabs_list.delete(0, "end")
                    for t in tabs[:8]:
                        mark = "*" if t.get("active") else "-"
                        tabs_list.insert("end", f"[Tab {mark}] {str(t.get('title') or t.get('domain'))[:44]}")
                    for w in wins[:6]:
                        if w.get("protected"):
                            continue
                        tabs_list.insert("end", f"[Win] {str(w.get('title'))[:44]}")

                root.after(0, _apply)
            except Exception as exc:
                logger.debug("HUD live refresh skipped: %s", exc)

        threading.Thread(target=_worker, daemon=True).start()

    def poll_events_and_refresh() -> None:
        try:
            while True:
                evt = events.get_nowait()
                if evt == "summon":
                    root.deiconify()
                    root.lift()
                    toggle_hud(True)
                elif evt == "emergency_stop":
                    trigger_estop()
        except queue.Empty:
            pass
        root.after(200, poll_events_and_refresh)

    def periodic_context() -> None:
        refresh_live_context()
        root.after(5000, periodic_context)

    root.after(200, poll_events_and_refresh)
    root.after(500, periodic_context)
    try:
        root.mainloop()
    finally:
        listener.stop()
        client.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="MIRA System-Wide Windows Companion Agent")
    parser.add_argument("--api-url", default=os.environ.get("MIRA_API_URL", "http://127.0.0.1:8000"))
    parser.add_argument("--token", default=os.environ.get("MIRA_API_TOKEN", ""))
    parser.add_argument("--check-self", action="store_true", help="Run headless self-check and exit cleanly.")
    args = parser.parse_args()

    if args.check_self:
        sample = format_hud_summary({"window": {"title": "YouTube - ego lite"}}, [{"title": "GitHub", "active": False}])
        payload = {
            "ok": True,
            "platform": sys.platform,
            "hotkeys": {k: v["label"] for k, v in HOTKEY_SPEC.items()},
            "sample_summary": sample,
            "api_url": args.api_url,
        }
        print(json.dumps(payload))
        return 0

    run_companion_ui(api_url=args.api_url, token=args.token)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
