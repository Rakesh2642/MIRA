import base64
import hashlib
import json
import re
import secrets
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.core import IntegrationConnection
from app.modules.productivity.capture import emit_activity_event

# Ephemeral in-memory PKCE store keyed by OAuth state
_PKCE_PENDING: dict[str, dict[str, str]] = {}

GOOGLE_DEFAULT_SCOPES = [
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/calendar.readonly",
]


def _make_pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return (verifier, challenge)


def build_google_oauth_url(user_id: str, account_hint: str = "") -> dict[str, object]:
    """Generate a free Google OAuth 2.0 + PKCE authorization URL (RFC 9700)."""
    settings = get_settings()
    if not settings.GOOGLE_OAUTH_CLIENT_ID.strip():
        return {
            "configured": False,
            "auth_url": None,
            "message": (
                "Set GOOGLE_OAUTH_CLIENT_ID and GOOGLE_OAUTH_CLIENT_SECRET in .env "
                "(free in Google Cloud Console Testing mode for your personal Gmail), "
                "or connect your personal Gmail + .ics calendar feed in Local/ICS mode."
            ),
        }

    verifier, challenge = _make_pkce_pair()
    state = secrets.token_urlsafe(24)
    _PKCE_PENDING[state] = {
        "user_id": user_id,
        "code_verifier": verifier,
        "account_hint": account_hint,
    }
    params = {
        "client_id": settings.GOOGLE_OAUTH_CLIENT_ID.strip(),
        "redirect_uri": settings.GOOGLE_OAUTH_REDIRECT_URI.strip(),
        "response_type": "code",
        "scope": " ".join(GOOGLE_DEFAULT_SCOPES),
        "access_type": "offline",
        "prompt": "consent",
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "state": state,
    }
    if account_hint.strip():
        params["login_hint"] = account_hint.strip()

    return {
        "configured": True,
        "state": state,
        "auth_url": f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}",
        "message": "Open auth_url in browser to connect your personal Gmail & Calendar.",
    }


async def complete_google_oauth_callback(
    db: AsyncSession, code: str, state: str
) -> IntegrationConnection:
    pending = _PKCE_PENDING.pop(state, None)
    if pending is None:
        raise ValueError("Invalid or expired OAuth state")

    settings = get_settings()
    async with httpx.AsyncClient(timeout=15.0) as client:
        tok_resp = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": settings.GOOGLE_OAUTH_CLIENT_ID.strip(),
                "client_secret": settings.GOOGLE_OAUTH_CLIENT_SECRET.strip(),
                "code": code,
                "code_verifier": pending["code_verifier"],
                "grant_type": "authorization_code",
                "redirect_uri": settings.GOOGLE_OAUTH_REDIRECT_URI.strip(),
            },
        )
        tok_resp.raise_for_status()
        tok = tok_resp.json()

        access_token = str(tok.get("access_token", ""))
        refresh_token = tok.get("refresh_token")
        expires_in = int(tok.get("expires_in", 3600))
        account_email = pending.get("account_hint", "")
        if access_token:
            uinfo = await client.get(
                "https://www.googleapis.com/oauth2/v2/userinfo",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if uinfo.status_code == 200:
                account_email = str(uinfo.json().get("email", account_email))

    user_id = pending["user_id"]
    existing = (
        await db.execute(
            select(IntegrationConnection).where(
                IntegrationConnection.user_id == user_id,
                IntegrationConnection.provider == "google_personal",
            )
        )
    ).scalar_one_or_none()
    now = datetime.now(UTC)
    if existing is None:
        existing = IntegrationConnection(
            user_id=user_id,
            provider="google_personal",
            account_email=account_email,
            scopes_json=json.dumps(GOOGLE_DEFAULT_SCOPES),
            access_token=access_token,
            refresh_token=str(refresh_token) if refresh_token else None,
            status="connected_oauth",
            expires_at=now + timedelta(seconds=expires_in),
            last_synced_at=now,
        )
        db.add(existing)
    else:
        existing.account_email = account_email or existing.account_email
        existing.access_token = access_token
        if refresh_token:
            existing.refresh_token = str(refresh_token)
        existing.status = "connected_oauth"
        existing.expires_at = now + timedelta(seconds=expires_in)
        existing.last_synced_at = now

    await db.commit()
    await db.refresh(existing)
    return existing


async def connect_personal_gmail_local(
    db: AsyncSession,
    user_id: str,
    account_email: str,
    ics_url: str | None = None,
) -> IntegrationConnection:
    """Zero-cost personal Gmail + optional RFC 5545 .ics calendar feed connection."""
    conn = (
        await db.execute(
            select(IntegrationConnection).where(
                IntegrationConnection.user_id == user_id,
                IntegrationConnection.provider == "google_personal",
            )
        )
    ).scalar_one_or_none()
    now = datetime.now(UTC)
    clean_email = account_email.strip().lower()
    clean_ics = ics_url.strip() if ics_url else None
    if conn is None:
        conn = IntegrationConnection(
            user_id=user_id,
            provider="google_personal",
            account_email=clean_email,
            scopes_json=json.dumps(["gmail:local_identity", "calendar:ics_feed"] if clean_ics else ["gmail:local_identity"]),
            ics_url=clean_ics,
            status="connected_ics" if clean_ics else "connected_identity",
            last_synced_at=now,
        )
        db.add(conn)
    else:
        conn.account_email = clean_email
        conn.ics_url = clean_ics
        conn.status = "connected_ics" if clean_ics else "connected_identity"
        conn.last_synced_at = now
    await db.commit()
    await db.refresh(conn)
    return conn


async def list_connections(db: AsyncSession, user_id: str) -> list[IntegrationConnection]:
    res = await db.execute(
        select(IntegrationConnection)
        .where(IntegrationConnection.user_id == user_id)
        .order_by(IntegrationConnection.created_at.desc())
    )
    return list(res.scalars().all())


def parse_ics_events(ics_text: str) -> list[dict[str, str]]:
    """Lightweight RFC 5545 VEVENT parser for free .ics Google Calendar feeds."""
    events: list[dict[str, str]] = []
    blocks = re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", ics_text, flags=re.DOTALL)
    for block in blocks[:30]:
        summary = ""
        dtstart = ""
        dtend = ""
        for raw_line in block.splitlines():
            line = raw_line.strip()
            if line.startswith("SUMMARY:"):
                summary = line.split(":", 1)[1].strip()
            elif line.startswith("DTSTART"):
                dtstart = line.split(":", 1)[1].strip()
            elif line.startswith("DTEND"):
                dtend = line.split(":", 1)[1].strip()
        if summary and dtstart:
            events.append({"summary": summary, "start": dtstart, "end": dtend or dtstart})
    return events


async def fetch_calendar_events(
    db: AsyncSession,
    user_id: str,
) -> dict[str, object]:
    """Fetch upcoming calendar events via Google Calendar incremental sync or free .ics feed."""
    conn = (
        await db.execute(
            select(IntegrationConnection).where(
                IntegrationConnection.user_id == user_id,
                IntegrationConnection.provider == "google_personal",
            )
        )
    ).scalar_one_or_none()
    if conn is None:
        return {"connected": False, "events": [], "source": "none"}

    if conn.access_token:
        headers = {"Authorization": f"Bearer {conn.access_token}"}
        params: dict[str, str] = {"singleEvents": "true", "maxResults": "15"}
        if conn.sync_cursor:
            params["syncToken"] = conn.sync_cursor
        else:
            params["timeMin"] = datetime.now(UTC).isoformat()

        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.get(
                "https://www.googleapis.com/calendar/v3/calendars/primary/events",
                headers=headers,
                params=params,
            )
            if resp.status_code == 410:
                # Section 9.1: HTTP 410 requires full resync & cursor reset
                conn.sync_cursor = None
                params.pop("syncToken", None)
                params["timeMin"] = datetime.now(UTC).isoformat()
                resp = await client.get(
                    "https://www.googleapis.com/calendar/v3/calendars/primary/events",
                    headers=headers,
                    params=params,
                )
            if resp.status_code == 200:
                data = resp.json()
                next_sync = data.get("nextSyncToken")
                if next_sync:
                    conn.sync_cursor = str(next_sync)
                conn.last_synced_at = datetime.now(UTC)
                await emit_activity_event(
                    db,
                    user_id=user_id,
                    event_type="calendar.external_changed",
                    entity_type="integration",
                    entity_id=conn.id,
                    scope="PERSONAL",
                    source_type="google_calendar",
                    outcome=f"synced_{len(data.get('items', []))}",
                )
                await db.commit()
                items = [
                    {
                        "id": ev.get("id", ""),
                        "summary": ev.get("summary", "(No title)"),
                        "start": (ev.get("start") or {}).get("dateTime") or (ev.get("start") or {}).get("date", ""),
                        "end": (ev.get("end") or {}).get("dateTime") or (ev.get("end") or {}).get("date", ""),
                    }
                    for ev in data.get("items", [])
                ]
                return {"connected": True, "account_email": conn.account_email, "events": items, "source": "google_oauth"}

    if conn.ics_url:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(conn.ics_url)
                resp.raise_for_status()
            events = parse_ics_events(resp.text)
            conn.last_synced_at = datetime.now(UTC)
            await db.commit()
            return {"connected": True, "account_email": conn.account_email, "events": events, "source": "ics_feed"}
        except Exception as exc:
            return {"connected": True, "account_email": conn.account_email, "events": [], "source": "ics_error", "error": str(exc)}

    return {
        "connected": True,
        "account_email": conn.account_email,
        "events": [],
        "source": conn.status,
    }


async def fetch_gmail_digest(
    db: AsyncSession,
    user_id: str,
    max_results: int = 5,
) -> dict[str, object]:
    """Read-only recent Gmail subject/snippet digest for an authorized personal Gmail account."""
    conn = (
        await db.execute(
            select(IntegrationConnection).where(
                IntegrationConnection.user_id == user_id,
                IntegrationConnection.provider == "google_personal",
            )
        )
    ).scalar_one_or_none()
    if conn is None:
        return {"connected": False, "messages": [], "note": "No personal Gmail connected yet."}

    if not conn.access_token:
        return {
            "connected": True,
            "account_email": conn.account_email,
            "messages": [],
            "note": (
                f"Personal Gmail {conn.account_email} is linked in local/ICS mode. "
                "Add free Google OAuth Client credentials to read live Gmail inbox threads."
            ),
        }

    headers = {"Authorization": f"Bearer {conn.access_token}"}
    async with httpx.AsyncClient(timeout=12.0) as client:
        list_resp = await client.get(
            "https://gmail.googleapis.com/gmail/v1/users/me/messages",
            headers=headers,
            params={"maxResults": str(min(10, max_results))},
        )
        if list_resp.status_code != 200:
            return {"connected": True, "account_email": conn.account_email, "messages": [], "note": f"Gmail API returned {list_resp.status_code}"}

        msg_refs = list_resp.json().get("messages", [])
        messages: list[dict[str, str]] = []
        for ref in msg_refs:
            detail_resp = await client.get(
                f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{ref['id']}",
                headers=headers,
                params={"format": "metadata", "metadataHeaders": ["Subject", "From", "Date"]},
            )
            if detail_resp.status_code != 200:
                continue
            payload = detail_resp.json()
            hdrs = {
                h["name"].lower(): h["value"]
                for h in (payload.get("payload") or {}).get("headers", [])
            }
            messages.append(
                {
                    "id": str(payload.get("id", "")),
                    "subject": hdrs.get("subject", "(No subject)"),
                    "from": hdrs.get("from", ""),
                    "date": hdrs.get("date", ""),
                    "snippet": str(payload.get("snippet", "")),
                }
            )
        return {"connected": True, "account_email": conn.account_email, "messages": messages}
