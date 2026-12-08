"""Policy engine, SSRF/URL guardrails, risk classification, redaction & action fingerprinting.

Follows OWASP GenAI / Agentic Security and Section 9-10 of the Smart Automation Blueprint:
- Enforces HTTPS-only destinations unless explicitly whitelisted.
- Blocks loopback, private, link-local, multicast, reserved, and cloud metadata IPs.
- Computes authoritative Risk Tiers (R0..R4) from actual operation + target (ignores LLM risk claims).
- Generates single-use SHA-256 Action Fingerprints bound to run_id, step_id, action, destination & fields.
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import re
import socket
from urllib.parse import urlparse

ALLOWED_SCHEMES = {"https"}
BLOCKED_SCHEMES = {"file", "javascript", "data", "chrome", "devtools", "ftp", "vbscript"}

ALLOWED_BROWSER_ACTIONS = {
    "navigate",
    "inspect_page",
    "click",
    "fill_form",
    "select",
    "scroll",
    "extract",
    "download",
    "submit_form",
    "send_email",
    "apply_job",
    "upload_file",
    "open_tab",
    "list_tabs",
    "close_browser",
    "browse_and_fetch",
}

PROHIBITED_ACTIONS = {
    "shell_exec",
    "arbitrary_js",
    "python_exec",
    "password_entry",
    "mfa",
    "otp",
    "captcha_bypass",
    "purchase",
    "payment",
    "refund",
    "delete",
    "account_change",
    "legal_accept",
}

_SENSITIVE_TEXT_RE = re.compile(
    r"(?i)(password|passcode|otp|api[_-]?key|secret|token|authorization|cvv|card[_-]?number|ssn)\s*[:=]\s*['\"]?[^\s'\";,]+['\"]?"
)


def scrub_text_secrets(text: str) -> str:
    return _SENSITIVE_TEXT_RE.sub(r"\1=[REDACTED]", text)


def mask_field_value(label: str, value: str) -> tuple[str, str]:
    """Return (masked_value, sensitivity) for human approval previews."""
    low = label.lower()
    if any(k in low for k in ("password", "otp", "mfa", "secret", "token", "cvv", "card")):
        return "[REDACTED]", "secret"
    if "email" in low and "@" in value:
        local, dom = value.split("@", 1)
        masked_local = (local[0] + "***") if local else "***"
        return f"{masked_local}@{dom}", "personal"
    if any(k in low for k in ("phone", "mobile")) and len(value) >= 4:
        return f"***-***-{value[-4:]}", "personal"
    return scrub_text_secrets(value), "business"


def is_ip_blocked(host: str) -> tuple[bool, str]:
    clean = host.strip().strip("[]").lower()
    if not clean:
        return True, "Empty hostname."
    if clean in {"localhost", "localhost.localdomain", "metadata.google.internal"}:
        return True, f"Blocked restricted hostname '{clean}'."

    candidates = [clean]
    try:
        ipaddress.ip_address(clean)
    except ValueError:
        try:
            infos = socket.getaddrinfo(clean, None, proto=socket.IPPROTO_TCP)
            for info in infos[:4]:
                addr = str(info[4][0])
                if addr not in candidates:
                    candidates.append(addr)
        except OSError:
            # Offline synthetic domains (e.g., supplier-a.example) cannot DNS-resolve offline;
            # keep non-IP domain allowed if hostname check & allowlist pass.
            return False, ""

    for item in candidates:
        try:
            ip = ipaddress.ip_address(item)
        except ValueError:
            continue
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
            or str(ip) == "169.254.169.254"
        ):
            return True, f"Blocked internal/private/metadata IP address '{ip}'."
    return False, ""


def extract_domain(url: str) -> str:
    parsed = urlparse(url.strip())
    return (parsed.hostname or "").lower()


def domain_matches_allowlist(domain: str, allowed_domains: list[str]) -> bool:
    if not domain:
        return False
    for pat in allowed_domains:
        clean_pat = pat.strip().lower().lstrip("*.")
        if not clean_pat:
            continue
        if domain == clean_pat or domain.endswith(f".{clean_pat}"):
            return True
    return False


def validate_destination_url(
    url: str,
    *,
    allowed_domains: list[str] | None = None,
    require_allowlist: bool = True,
) -> tuple[bool, str, str]:
    """Validate URL scheme, SSRF safety, and domain allowlist. Returns (ok, domain, reason)."""
    raw = url.strip()
    parsed = urlparse(raw)
    scheme = (parsed.scheme or "").lower()
    if scheme in BLOCKED_SCHEMES or scheme not in ALLOWED_SCHEMES:
        return (
            False,
            "",
            f"Unsupported or blocked URL scheme '{scheme or 'none'}'. Only HTTPS destinations are allowed.",
        )
    domain = (parsed.hostname or "").lower()
    blocked_ip, reason = is_ip_blocked(domain)
    if blocked_ip:
        return False, domain, reason
    if require_allowlist:
        allow = [d.strip().lower() for d in (allowed_domains or []) if d.strip()]
        if not allow or not domain_matches_allowlist(domain, allow):
            return (
                False,
                domain,
                f"Domain '{domain}' is not in the approved allowlist for this task.",
            )
    return True, domain, "allowed"


def classify_action_risk(action: str, submit_flag: bool = False) -> tuple[str, str, bool]:
    """Authoritative backend risk classification. Returns (tier, policy_decision, requires_approval)."""
    act = action.strip().lower()
    if act in PROHIBITED_ACTIONS or act not in ALLOWED_BROWSER_ACTIONS:
        return "R4", "deny", False
    if act in {"navigate", "inspect_page", "extract", "scroll", "open_tab", "list_tabs", "close_browser", "select", "browse_and_fetch"}:
        return "R0", "allow", False
    if act == "fill_form" and not submit_flag:
        return "R1", "allow", False
    # External side-effecting writes always require single-use fingerprint approval
    if act in {"submit_form", "send_email", "apply_job", "upload_file", "download"} or (
        act == "fill_form" and submit_flag
    ):
        return "R2", "requires_approval", True
    return "R3", "requires_approval", True


def compute_action_fingerprint(
    *,
    run_id: str,
    step_id: str,
    action: str,
    destination: str,
    payload: dict[str, object],
) -> str:
    """Compute immutable SHA-256 fingerprint bound to exact destination, action, and payload."""
    canonical = json.dumps(
        {
            "run_id": run_id,
            "step_id": step_id,
            "action": action,
            "destination": destination.strip().lower(),
            "payload": payload,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return f"sha256:{digest}"
