"""Async DB-backed Desktop Perception, Supervised Native Control, Audit & Extension Bridge service."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlparse

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.core import (
    AutomationRun,
    BrowserExtensionTabSnapshot,
    DesktopActionApproval,
    DesktopAuditEvent,
    ExtensionCommand,
)
from app.modules.automation.policy import scrub_text_secrets
from app.modules.desktop.adapter import get_desktop_adapter
from app.modules.desktop.safety import (
    classify_desktop_operation,
    compute_desktop_fingerprint,
    mask_desktop_value,
    resolve_safe_app,
)

# Per-user in-memory emergency-stop registry (instant stop across pending actions & runs)
_EMERGENCY_STOPPED_USERS: dict[str, str] = {}


def is_emergency_stopped(user_id: str) -> tuple[bool, str]:
    reason = _EMERGENCY_STOPPED_USERS.get(user_id)
    return (reason is not None), (reason or "")


async def _record_desktop_audit(
    db: AsyncSession,
    *,
    user_id: str,
    event_type: str,
    app_name: str = "",
    window_title: str = "",
    action: str = "",
    policy_decision: str = "allow",
    result: str = "success",
    target_source: str = "",
    metadata: dict[str, Any] | None = None,
) -> DesktopAuditEvent:
    scrubbed_meta = {
        k: scrub_text_secrets(str(v)) if isinstance(v, str) else v
        for k, v in (metadata or {}).items()
    }
    evt = DesktopAuditEvent(
        user_id=user_id,
        event_type=event_type,
        app_name=app_name[:128],
        window_title=scrub_text_secrets(window_title)[:255],
        action=action[:64],
        policy_decision=policy_decision,
        result=result,
        target_source=target_source[:32],
        redaction_applied=True,
        metadata_redacted_json=json.dumps(scrubbed_meta),
    )
    db.add(evt)
    return evt


def get_desktop_capabilities_summary(user_id: str) -> dict[str, Any]:
    adapter = get_desktop_adapter()
    caps = adapter.capabilities()
    stopped, reason = is_emergency_stopped(user_id)
    caps["emergency_stopped"] = stopped
    caps["emergency_stop_reason"] = reason
    caps["platform_matrix"] = {
        "windows": "Full Win32 window enumeration, screenshots, UI Automation & semantic control",
        "macos": "Requires Darwin host with Swift/AXUIElement + Screen Recording permissions",
        "linux": "X11/XWayland windows + Wayland screenshot portal (no full input parity)",
    }
    return caps


async def list_windows_safe(db: AsyncSession, user_id: str) -> list[dict[str, Any]]:
    adapter = get_desktop_adapter()
    rows = await adapter.list_windows()
    await _record_desktop_audit(
        db,
        user_id=user_id,
        event_type="desktop.windows.list",
        action="list_windows",
        policy_decision="allow",
        metadata={"window_count": len(rows)},
    )
    await db.commit()
    return rows


async def get_active_window_safe(db: AsyncSession, user_id: str) -> dict[str, Any]:
    adapter = get_desktop_adapter()
    res = await adapter.get_active_window()
    win = res.get("window") or {}
    await _record_desktop_audit(
        db,
        user_id=user_id,
        event_type="desktop.window.active",
        app_name=str(win.get("process_name", "")),
        window_title=str(win.get("title", "")),
        action="get_active_window",
        policy_decision="block" if res.get("error_code") == "blocked_sensitive_app" else "allow",
        result="success" if res.get("ok") else str(res.get("error_code", "error")),
    )
    await db.commit()
    return res


async def capture_screen_safe(
    db: AsyncSession, user_id: str, window_title: str | None = None
) -> dict[str, Any]:
    stopped, stop_reason = is_emergency_stopped(user_id)
    if stopped:
        return {"ok": False, "error_code": "emergency_stopped", "message": stop_reason}

    if window_title:
        decision, reason = classify_desktop_operation(
            action="capture_screen", window_title=window_title
        )
        if decision == "block":
            await _record_desktop_audit(
                db,
                user_id=user_id,
                event_type="desktop.capture.blocked",
                window_title=window_title,
                action="capture_screen",
                policy_decision="block",
                result="blocked",
                metadata={"reason": reason},
            )
            await db.commit()
            return {"ok": False, "error_code": "blocked_sensitive_app", "message": reason}

    adapter = get_desktop_adapter()
    shot = await adapter.capture_screen(window_title=window_title)
    win = shot.get("window") or {}
    await _record_desktop_audit(
        db,
        user_id=user_id,
        event_type="desktop.capture",
        app_name=str(win.get("process_name", "")),
        window_title=str(win.get("title", window_title or "")),
        action="capture_screen",
        policy_decision="block" if shot.get("error_code") == "blocked_sensitive_app" else "allow",
        result="success" if shot.get("ok") else str(shot.get("error_code", "error")),
        metadata={"width": shot.get("width", 0), "height": shot.get("height", 0)},
    )
    await db.commit()
    return shot


async def inspect_controls_safe(
    db: AsyncSession, user_id: str, window_title: str | None = None
) -> dict[str, Any]:
    if window_title:
        decision, reason = classify_desktop_operation(
            action="inspect_accessibility", window_title=window_title
        )
        if decision == "block":
            return {"ok": False, "error_code": "blocked_sensitive_app", "controls": [], "message": reason}

    adapter = get_desktop_adapter()
    res = await adapter.inspect_accessibility(window_title=window_title)
    win = res.get("window") or {}
    await _record_desktop_audit(
        db,
        user_id=user_id,
        event_type="desktop.inspect",
        app_name=str(win.get("process_name", "")),
        window_title=str(win.get("title", window_title or "")),
        action="inspect_accessibility",
        policy_decision="block" if not res.get("ok") and res.get("error_code") == "blocked_sensitive_app" else "allow",
        result="success" if res.get("ok") else str(res.get("error_code", "error")),
        metadata={"controls_count": len(res.get("controls", []))},
    )
    await db.commit()
    return res


async def capture_and_ocr_safe(
    db: AsyncSession, user_id: str, window_title: str | None = None
) -> dict[str, Any]:
    stopped, stop_reason = is_emergency_stopped(user_id)
    if stopped:
        return {"ok": False, "error_code": "emergency_stopped", "text": "", "lines": [], "message": stop_reason}

    if window_title:
        decision, reason = classify_desktop_operation(
            action="capture_and_ocr", window_title=window_title
        )
        if decision == "block":
            await _record_desktop_audit(
                db,
                user_id=user_id,
                event_type="desktop.ocr.blocked",
                window_title=window_title,
                action="capture_and_ocr",
                policy_decision="block",
                result="blocked",
                metadata={"reason": reason},
            )
            await db.commit()
            return {"ok": False, "error_code": "blocked_sensitive_app", "text": "", "lines": [], "message": reason}

    adapter = get_desktop_adapter()
    ocr = await adapter.capture_and_ocr(window_title=window_title)
    win = ocr.get("window") or {}
    await _record_desktop_audit(
        db,
        user_id=user_id,
        event_type="desktop.ocr",
        app_name=str(win.get("process_name", "")),
        window_title=str(win.get("title", window_title or "")),
        action="capture_and_ocr",
        policy_decision="block" if ocr.get("error_code") == "blocked_sensitive_app" else "allow",
        result="success" if ocr.get("ok") else str(ocr.get("error_code", "error")),
        target_source="ocr",
        metadata={"line_count": len(ocr.get("lines", []))},
    )
    await db.commit()
    return ocr


async def switch_window_safe(
    db: AsyncSession, user_id: str, *, window_title: str
) -> dict[str, Any]:
    stopped, stop_reason = is_emergency_stopped(user_id)
    if stopped:
        return {"ok": False, "error_code": "emergency_stopped", "message": stop_reason}

    decision, reason = classify_desktop_operation(
        action="switch_window", window_title=window_title
    )
    if decision == "block":
        await _record_desktop_audit(
            db,
            user_id=user_id,
            event_type="desktop.switch_window.blocked",
            window_title=window_title,
            action="switch_window",
            policy_decision="block",
            result="blocked",
            metadata={"reason": reason},
        )
        await db.commit()
        return {"ok": False, "error_code": "blocked_sensitive_app", "message": reason}

    adapter = get_desktop_adapter()
    res = await adapter.switch_window(window_title)
    win = res.get("window") or {}
    await _record_desktop_audit(
        db,
        user_id=user_id,
        event_type="desktop.switch_window",
        app_name=str(win.get("process_name", "")),
        window_title=str(win.get("title", window_title)),
        action="switch_window",
        policy_decision="block" if res.get("error_code") == "blocked_sensitive_app" else "allow",
        result="success" if res.get("ok") else str(res.get("error_code", "error")),
    )
    await db.commit()
    return res


async def open_app_safe(
    db: AsyncSession, user_id: str, *, app_name: str
) -> dict[str, Any]:
    stopped, stop_reason = is_emergency_stopped(user_id)
    if stopped:
        return {"ok": False, "policy_decision": "block", "error_code": "emergency_stopped", "message": stop_reason}

    decision, _meta, reason = resolve_safe_app(app_name)
    if decision == "block":
        await _record_desktop_audit(
            db,
            user_id=user_id,
            event_type="desktop.open_app.blocked",
            app_name=app_name,
            action="open_app",
            policy_decision="block",
            result="blocked",
            metadata={"reason": reason},
        )
        await db.commit()
        return {"ok": False, "policy_decision": "block", "error_code": "blocked_sensitive_app", "message": reason}

    if decision == "ask":
        approval = await propose_desktop_action(
            db,
            user_id,
            action="open_app",
            window_title=app_name,
            process_name=app_name,
            target_name=app_name,
            target_role="application",
            target_source="os_launcher",
            value=app_name,
        )
        return {
            "ok": False,
            "policy_decision": "ask",
            "approval": approval,
            "message": f"App launch '{app_name}' requires confirmation in Desktop Approvals.",
        }

    adapter = get_desktop_adapter()
    res = await adapter.open_app(app_name)
    await _record_desktop_audit(
        db,
        user_id=user_id,
        event_type="desktop.open_app",
        app_name=app_name,
        action="open_app",
        policy_decision="allow",
        result="success" if res.get("ok") else str(res.get("error_code", "error")),
        target_source="os_launcher",
        metadata={"message": res.get("message", "")},
    )
    await db.commit()
    return {**res, "policy_decision": "allow"}


async def find_control_safe(
    db: AsyncSession,
    user_id: str,
    *,
    name: str,
    role: str | None = None,
    window_title: str | None = None,
) -> dict[str, Any]:
    adapter = get_desktop_adapter()
    res = await adapter.find_control(name=name, role=role, window_title=window_title)
    win = res.get("window") or {}
    await _record_desktop_audit(
        db,
        user_id=user_id,
        event_type="desktop.find_control",
        app_name=str(win.get("process_name", "")),
        window_title=str(win.get("title", window_title or "")),
        action="find_control",
        policy_decision="block" if res.get("error_code") == "blocked_sensitive_app" else "allow",
        result="success" if res.get("ok") else str(res.get("error_code", "error")),
        target_source=str(res.get("source", "")),
        metadata={"query_name": name, "role": role or ""},
    )
    await db.commit()
    return res


async def propose_desktop_action(
    db: AsyncSession,
    user_id: str,
    *,
    action: str,
    window_title: str,
    process_name: str = "",
    target_name: str = "",
    target_role: str = "control",
    target_source: str = "accessibility",
    bounds: list[int] | None = None,
    value: str = "",
) -> DesktopActionApproval:
    """Create a pending approval request for any desktop action (ASK/BLOCK enforced in code)."""
    stopped, stop_reason = is_emergency_stopped(user_id)
    if stopped:
        raise PermissionError(stop_reason)

    decision, reason = classify_desktop_operation(
        action=action, window_title=window_title, process_name=process_name
    )
    if decision == "block":
        await _record_desktop_audit(
            db,
            user_id=user_id,
            event_type="desktop.action.blocked",
            app_name=process_name,
            window_title=window_title,
            action=action,
            policy_decision="block",
            result="blocked",
            metadata={"reason": reason},
        )
        await db.commit()
        raise PermissionError(reason)

    norm_bounds = bounds if bounds and len(bounds) == 4 else [0, 0, 0, 0]
    masked_val = mask_desktop_value(action, value)
    payload_dict = {"value": value} if value else {}

    row = DesktopActionApproval(
        user_id=user_id,
        action=action.strip().lower(),
        window_title=scrub_text_secrets(window_title)[:255],
        process_name=process_name[:128],
        target_name=scrub_text_secrets(target_name)[:255],
        target_role=target_role[:64],
        target_source=target_source[:32],
        bounds_json=json.dumps(norm_bounds),
        value_masked=masked_val,
        payload_json=json.dumps(payload_dict),
        action_fingerprint="pending",
        status="pending",
        expires_at=datetime.now(UTC) + timedelta(minutes=15),
    )
    db.add(row)
    await db.flush()
    row.action_fingerprint = compute_desktop_fingerprint(
        approval_id=row.id,
        action=row.action,
        window_title=row.window_title,
        process_name=row.process_name,
        target_name=row.target_name,
        bounds=norm_bounds,
        payload=payload_dict,
    )
    await _record_desktop_audit(
        db,
        user_id=user_id,
        event_type="desktop.action.proposed",
        app_name=row.process_name,
        window_title=row.window_title,
        action=row.action,
        policy_decision="ask",
        result="pending_approval",
        target_source=row.target_source,
        metadata={"approval_id": row.id, "target_name": row.target_name},
    )
    await db.commit()
    await db.refresh(row)
    return row


async def decide_desktop_action(
    db: AsyncSession,
    user_id: str,
    *,
    approval_id: str,
    approved: bool,
    action_fingerprint: str,
) -> DesktopActionApproval:
    res = await db.execute(
        select(DesktopActionApproval).where(
            DesktopActionApproval.id == approval_id,
            DesktopActionApproval.user_id == user_id,
        )
    )
    row = res.scalar_one_or_none()
    if row is None:
        raise ValueError("Desktop action approval not found.")
    if row.status != "pending":
        raise ValueError(f"Approval already finalized with status '{row.status}'.")
    if row.action_fingerprint != action_fingerprint.strip():
        raise ValueError("Action fingerprint mismatch; approval payload altered or stale.")
    exp = row.expires_at if row.expires_at.tzinfo else row.expires_at.replace(tzinfo=UTC)
    if datetime.now(UTC) > exp:
        row.status = "cancelled"
        row.error_code = "stale_target"
        row.error_message = "Approval expired."
        await db.commit()
        raise ValueError("Approval expired.")

    row.decided_at = datetime.now(UTC)
    if not approved:
        row.status = "rejected"
        await _record_desktop_audit(
            db,
            user_id=user_id,
            event_type="desktop.action.rejected",
            app_name=row.process_name,
            window_title=row.window_title,
            action=row.action,
            policy_decision="ask",
            result="rejected",
            metadata={"approval_id": row.id},
        )
        await db.commit()
        await db.refresh(row)
        return row

    stopped, stop_reason = is_emergency_stopped(user_id)
    if stopped:
        row.status = "cancelled"
        row.error_code = "emergency_stopped"
        row.error_message = stop_reason
        await db.commit()
        raise PermissionError(stop_reason)

    # Execute verified native action and verify post-action state
    bounds = json.loads(row.bounds_json or "[0,0,0,0]")
    payload = json.loads(row.payload_json or "{}")
    adapter = get_desktop_adapter()
    outcome = await adapter.perform_action(
        action=row.action,
        window_title=row.window_title,
        process_name=row.process_name,
        target_name=row.target_name,
        target_role=row.target_role,
        bounds=bounds,
        value=str(payload.get("value", "")),
    )
    row.after_state_json = json.dumps(outcome.after_state)
    row.error_code = outcome.error_code
    row.error_message = outcome.message
    row.status = "consumed" if outcome.ok else "failed"

    await _record_desktop_audit(
        db,
        user_id=user_id,
        event_type="desktop.action.executed" if outcome.ok else "desktop.action.failed",
        app_name=row.process_name,
        window_title=row.window_title,
        action=row.action,
        policy_decision="ask",
        result=row.status,
        target_source=outcome.target_source or row.target_source,
        metadata={"approval_id": row.id, "message": outcome.message},
    )
    await db.commit()
    await db.refresh(row)
    return row


async def trigger_emergency_stop(
    db: AsyncSession, user_id: str, reason: str = "User triggered global emergency stop"
) -> dict[str, Any]:
    _EMERGENCY_STOPPED_USERS[user_id] = reason
    await db.execute(
        update(DesktopActionApproval)
        .where(
            DesktopActionApproval.user_id == user_id,
            DesktopActionApproval.status == "pending",
        )
        .values(status="cancelled", error_code="emergency_stopped", error_message=reason)
    )
    await db.execute(
        update(AutomationRun)
        .where(
            AutomationRun.user_id == user_id,
            AutomationRun.status.in_(["running", "awaiting_approval", "paused"]),
        )
        .values(status="cancelled", report_summary=f"Cancelled by emergency stop: {reason}")
    )
    await _record_desktop_audit(
        db,
        user_id=user_id,
        event_type="desktop.emergency_stop",
        action="emergency_stop",
        policy_decision="block",
        result="stopped",
        metadata={"reason": reason},
    )
    await db.commit()
    return {"emergency_stopped": True, "reason": reason}


async def resume_desktop_automation(db: AsyncSession, user_id: str) -> dict[str, Any]:
    _EMERGENCY_STOPPED_USERS.pop(user_id, None)
    await _record_desktop_audit(
        db,
        user_id=user_id,
        event_type="desktop.resumed",
        action="resume",
        policy_decision="allow",
        result="active",
    )
    await db.commit()
    return {"emergency_stopped": False, "reason": ""}


async def list_desktop_approvals(
    db: AsyncSession, user_id: str, limit: int = 30
) -> list[DesktopActionApproval]:
    res = await db.execute(
        select(DesktopActionApproval)
        .where(DesktopActionApproval.user_id == user_id)
        .order_by(DesktopActionApproval.created_at.desc())
        .limit(limit)
    )
    return list(res.scalars().all())


async def list_desktop_audit(
    db: AsyncSession, user_id: str, limit: int = 40
) -> list[DesktopAuditEvent]:
    res = await db.execute(
        select(DesktopAuditEvent)
        .where(DesktopAuditEvent.user_id == user_id)
        .order_by(DesktopAuditEvent.created_at.desc())
        .limit(limit)
    )
    return list(res.scalars().all())


async def save_extension_active_tab(
    db: AsyncSession,
    user_id: str,
    *,
    tab_url: str,
    title: str,
    selected_text: str = "",
    controls: list[dict[str, Any]] | None = None,
    browser_name: str = "ego_lite",
) -> BrowserExtensionTabSnapshot:
    parsed = urlparse(tab_url.strip())
    domain = (parsed.hostname or "").lower()
    snap = BrowserExtensionTabSnapshot(
        user_id=user_id,
        browser_name=browser_name[:64],
        tab_url=scrub_text_secrets(tab_url.strip())[:1024],
        domain=domain[:255],
        title=scrub_text_secrets(title.strip())[:255],
        selected_text=scrub_text_secrets(selected_text.strip())[:4000],
        controls_json=json.dumps((controls or [])[:25]),
    )
    db.add(snap)
    await _record_desktop_audit(
        db,
        user_id=user_id,
        event_type="extension.active_tab.reported",
        app_name=browser_name,
        window_title=snap.title,
        action="report_active_tab",
        policy_decision="allow",
        target_source="browser_extension",
        metadata={"domain": domain},
    )
    await db.commit()
    await db.refresh(snap)
    return snap


async def get_extension_active_tab(
    db: AsyncSession, user_id: str
) -> BrowserExtensionTabSnapshot | None:
    res = await db.execute(
        select(BrowserExtensionTabSnapshot)
        .where(BrowserExtensionTabSnapshot.user_id == user_id)
        .order_by(BrowserExtensionTabSnapshot.captured_at.desc())
        .limit(1)
    )
    return res.scalar_one_or_none()


_INTERNAL_BROWSER_SCHEMES = ("chrome://", "edge://", "ego://", "about:", "chrome-extension://", "moz-extension://")


async def save_extension_tabs_sync(
    db: AsyncSession,
    user_id: str,
    *,
    browser_name: str = "ego_lite",
    active_tab_url: str = "",
    active_title: str = "",
    selected_text: str = "",
    controls: list[dict[str, Any]] | None = None,
    tabs: list[dict[str, Any]] | None = None,
) -> BrowserExtensionTabSnapshot:
    cleaned_tabs: list[dict[str, Any]] = []
    for raw_tab in (tabs or [])[:60]:
        if bool(raw_tab.get("incognito")):
            continue
        url = str(raw_tab.get("url", "")).strip()
        if not url or url.lower().startswith(_INTERNAL_BROWSER_SCHEMES):
            continue
        parsed = urlparse(url)
        cleaned_tabs.append(
            {
                "tab_id": raw_tab.get("tab_id"),
                "window_id": raw_tab.get("window_id"),
                "url": scrub_text_secrets(url)[:1024],
                "domain": (parsed.hostname or "").lower()[:255],
                "title": scrub_text_secrets(str(raw_tab.get("title", "")).strip())[:255],
                "active": bool(raw_tab.get("active", False)),
            }
        )

    eff_url = active_tab_url.strip()
    eff_title = active_title.strip()
    if not eff_url and cleaned_tabs:
        act = next((t for t in cleaned_tabs if t.get("active")), cleaned_tabs[0])
        eff_url = str(act.get("url", ""))
        eff_title = eff_title or str(act.get("title", ""))

    parsed_active = urlparse(eff_url)
    domain = (parsed_active.hostname or "").lower()
    snap = BrowserExtensionTabSnapshot(
        user_id=user_id,
        browser_name=browser_name[:64],
        tab_url=scrub_text_secrets(eff_url)[:1024],
        domain=domain[:255],
        title=scrub_text_secrets(eff_title)[:255],
        selected_text=scrub_text_secrets(selected_text.strip())[:4000],
        controls_json=json.dumps((controls or [])[:25]),
        tabs_json=json.dumps(cleaned_tabs),
    )
    db.add(snap)
    await _record_desktop_audit(
        db,
        user_id=user_id,
        event_type="extension.tabs.synced",
        app_name=browser_name,
        window_title=snap.title,
        action="tabs_sync",
        policy_decision="allow",
        target_source="browser_extension",
        metadata={"tab_count": len(cleaned_tabs), "active_domain": domain},
    )
    await db.commit()
    await db.refresh(snap)
    return snap


async def get_synced_extension_tabs(
    db: AsyncSession, user_id: str
) -> dict[str, Any]:
    snap = await get_extension_active_tab(db, user_id)
    if snap is None:
        return {"active_snapshot": None, "tabs": []}
    try:
        tabs = json.loads(snap.tabs_json or "[]")
        if not isinstance(tabs, list):
            tabs = []
    except Exception:
        tabs = []
    if not tabs and snap.tab_url:
        tabs = [
            {
                "tab_id": None,
                "window_id": None,
                "url": snap.tab_url,
                "domain": snap.domain,
                "title": snap.title,
                "active": True,
            }
        ]
    return {"active_snapshot": snap, "tabs": tabs}


async def enqueue_extension_command(
    db: AsyncSession,
    user_id: str,
    *,
    command_type: str,
    payload: dict[str, Any] | None = None,
) -> ExtensionCommand:
    stopped, stop_reason = is_emergency_stopped(user_id)
    if stopped:
        raise PermissionError(stop_reason)
    cmd = ExtensionCommand(
        user_id=user_id,
        command_type=command_type.strip()[:64],
        payload_json=json.dumps(payload or {}),
        status="pending",
    )
    db.add(cmd)
    await _record_desktop_audit(
        db,
        user_id=user_id,
        event_type="extension.command.enqueued",
        app_name="ego_lite",
        action=command_type,
        policy_decision="allow",
        target_source="browser_extension",
        metadata={"command_type": command_type},
    )
    await db.commit()
    await db.refresh(cmd)
    return cmd


async def poll_next_extension_command(
    db: AsyncSession, user_id: str
) -> ExtensionCommand | None:
    stopped, _ = is_emergency_stopped(user_id)
    if stopped:
        return None
    res = await db.execute(
        select(ExtensionCommand)
        .where(
            ExtensionCommand.user_id == user_id,
            ExtensionCommand.status == "pending",
        )
        .order_by(ExtensionCommand.created_at.asc())
        .limit(1)
    )
    cmd = res.scalar_one_or_none()
    if cmd is not None:
        cmd.status = "in_progress"
        await db.commit()
        await db.refresh(cmd)
    return cmd


async def complete_extension_command(
    db: AsyncSession,
    user_id: str,
    *,
    command_id: str,
    ok: bool,
    result: dict[str, Any] | None = None,
) -> ExtensionCommand:
    res = await db.execute(
        select(ExtensionCommand).where(
            ExtensionCommand.id == command_id,
            ExtensionCommand.user_id == user_id,
        )
    )
    cmd = res.scalar_one_or_none()
    if cmd is None:
        raise ValueError("Extension command not found.")
    cmd.status = "completed" if ok else "failed"
    cmd.result_json = json.dumps(result or {})
    cmd.completed_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(cmd)
    return cmd


async def list_extension_commands(
    db: AsyncSession, user_id: str, limit: int = 20
) -> list[ExtensionCommand]:
    res = await db.execute(
        select(ExtensionCommand)
        .where(ExtensionCommand.user_id == user_id)
        .order_by(ExtensionCommand.created_at.desc())
        .limit(limit)
    )
    return list(res.scalars().all())
