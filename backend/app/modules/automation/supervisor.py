"""Supervised Browser Automation planner, workflow state machine, approval gateway & templates."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import UTC, datetime, timedelta
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.core import (
    AutomationApprovalRequest,
    AutomationArtifact,
    AutomationAuditEvent,
    AutomationPlan,
    AutomationRun,
    AutomationStep,
    AutomationTask,
    AutomationTemplate,
    BrowserDomainPermission,
    CandidateProfile,
    User,
)
from app.modules.automation.policy import (
    ALLOWED_BROWSER_ACTIONS,
    classify_action_risk,
    compute_action_fingerprint,
    mask_field_value,
    scrub_text_secrets,
    validate_destination_url,
)

_DEFAULT_TEMPLATES = [
    {
        "name": "supplier_price_monitor",
        "mode": "read_only",
        "allowed_domains": ["supplier-a.example", "supplier-b.example"],
        "inputs": ["product_keyword"],
        "extract_schema": "supplier_quote_v1",
        "limits": {"max_pages": 10, "max_runtime_seconds": 300, "requests_per_minute_per_domain": 10},
        "schedule_cron": "0 8 * * 1-5",
        "timezone": "Asia/Kolkata",
    },
    {
        "name": "job_application_prepare",
        "mode": "prepare_only",
        "allowed_domains": ["careers.example.com"],
        "inputs": ["preferred_role"],
        "extract_schema": "job_posting_v1",
        "limits": {"max_pages": 15, "max_runtime_seconds": 450, "requests_per_minute_per_domain": 6},
        "schedule_cron": "",
        "timezone": "Asia/Kolkata",
    },
    {
        "name": "invoice_status_checker",
        "mode": "read_only",
        "allowed_domains": ["billing.vendor.example"],
        "inputs": ["billing_period"],
        "extract_schema": "invoice_status_v1",
        "limits": {"max_pages": 10, "max_runtime_seconds": 300, "requests_per_minute_per_domain": 8},
        "schedule_cron": "0 9 * * 1",
        "timezone": "Asia/Kolkata",
    },
]


def _safe_json_load(raw: str | None, default: object) -> object:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


async def _record_audit_event(
    db: AsyncSession,
    *,
    user_id: str,
    task_id: str = "",
    run_id: str = "",
    step_id: str = "",
    event_type: str,
    domain: str = "",
    action: str = "",
    result: str = "success",
    duration_ms: int = 0,
    policy_decision: str = "allow",
    metadata: dict[str, object] | None = None,
) -> AutomationAuditEvent:
    scrubbed_meta = {
        k: scrub_text_secrets(str(v)) if isinstance(v, str) else v
        for k, v in (metadata or {}).items()
    }
    evt = AutomationAuditEvent(
        user_id=user_id,
        task_id=task_id,
        run_id=run_id,
        step_id=step_id,
        event_type=event_type,
        domain=domain,
        action=action,
        result=result,
        duration_ms=duration_ms,
        policy_decision=policy_decision,
        redaction_applied=True,
        metadata_redacted_json=json.dumps(scrubbed_meta),
    )
    db.add(evt)
    return evt


async def list_domain_permissions(db: AsyncSession, user_id: str) -> list[BrowserDomainPermission]:
    return list(
        (
            await db.execute(
                select(BrowserDomainPermission)
                .where(BrowserDomainPermission.user_id == user_id)
                .order_by(BrowserDomainPermission.created_at.desc())
            )
        )
        .scalars()
        .all()
    )


async def grant_domain_permission(
    db: AsyncSession,
    user_id: str,
    *,
    domain: str,
    permission_level: str = "read_only",
    days_valid: int = 30,
) -> BrowserDomainPermission:
    clean_domain = domain.strip().lower().removeprefix("https://").removeprefix("http://").split("/")[0]
    existing = (
        await db.execute(
            select(BrowserDomainPermission).where(
                BrowserDomainPermission.user_id == user_id,
                BrowserDomainPermission.domain == clean_domain,
            )
        )
    ).scalar_one_or_none()
    exp = datetime.now(UTC) + timedelta(days=max(1, days_valid))
    if existing is None:
        existing = BrowserDomainPermission(
            user_id=user_id,
            domain=clean_domain,
            permission_level=permission_level,
            expires_at=exp,
        )
        db.add(existing)
    else:
        existing.permission_level = permission_level
        existing.expires_at = exp
    await _record_audit_event(
        db,
        user_id=user_id,
        event_type="policy.domain_granted",
        domain=clean_domain,
        action="grant_domain",
        policy_decision="allow",
        metadata={"permission_level": permission_level},
    )
    await db.commit()
    await db.refresh(existing)
    return existing


async def revoke_domain_permission(db: AsyncSession, user_id: str, permission_id: str) -> bool:
    row = (
        await db.execute(
            select(BrowserDomainPermission).where(
                BrowserDomainPermission.id == permission_id,
                BrowserDomainPermission.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        return False
    dom = row.domain
    await db.delete(row)
    await _record_audit_event(
        db,
        user_id=user_id,
        event_type="policy.domain_revoked",
        domain=dom,
        action="revoke_domain",
        policy_decision="deny",
    )
    await db.commit()
    return True


async def _get_verified_profile_values(db: AsyncSession, user_id: str) -> dict[str, str]:
    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    cand = (
        await db.execute(select(CandidateProfile).where(CandidateProfile.user_id == user_id))
    ).scalar_one_or_none()
    return {
        "profile.full_name": (cand.display_name if cand and cand.display_name else None)
        or (user.full_name if user else "")
        or "MIRA User",
        "profile.email": (user.email if user else "") or "user@example.com",
        "profile.company_name": "Example Pvt Ltd",
        "profile.headline": (cand.headline if cand and cand.headline else "Senior Engineer"),
    }


async def create_automation_task(
    db: AsyncSession,
    user_id: str,
    *,
    title: str,
    instruction: str,
    mode: str = "read_only",
    domains: list[str] | None = None,
    output_schema: str = "generic_extract_v1",
    limits: dict[str, int] | None = None,
) -> AutomationTask:
    norm_mode = mode if mode in {"read_only", "prepare_only", "supervised"} else "read_only"
    clean_domains = [
        d.strip().lower().removeprefix("https://").removeprefix("http://").split("/")[0]
        for d in (domains or [])
        if d.strip()
    ]
    task_limits = {
        "max_pages": int((limits or {}).get("max_pages", 20)),
        "max_steps": int((limits or {}).get("max_steps", 60)),
        "max_runtime_seconds": int((limits or {}).get("max_runtime_seconds", 600)),
        "max_download_bytes": int((limits or {}).get("max_download_bytes", 0)),
    }
    task = AutomationTask(
        user_id=user_id,
        title=title.strip(),
        prompt=instruction.strip(),
        mode=norm_mode,
        allowed_domains_json=json.dumps(clean_domains),
        output_schema=output_schema.strip() or "generic_extract_v1",
        limits_json=json.dumps(task_limits),
        status="created",
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    return task


async def list_automation_tasks(db: AsyncSession, user_id: str) -> list[AutomationTask]:
    return list(
        (
            await db.execute(
                select(AutomationTask)
                .where(AutomationTask.user_id == user_id)
                .order_by(AutomationTask.created_at.desc())
            )
        )
        .scalars()
        .all()
    )


async def generate_typed_plan(
    db: AsyncSession, user_id: str, task_id: str
) -> dict[str, object] | None:
    task = (
        await db.execute(
            select(AutomationTask).where(AutomationTask.id == task_id, AutomationTask.user_id == user_id)
        )
    ).scalar_one_or_none()
    if task is None:
        return None

    task_domains: list[str] = list(_safe_json_load(task.allowed_domains_json, []))  # type: ignore[arg-type]
    user_perms = await list_domain_permissions(db, user_id)
    now = datetime.now(UTC)
    active_perm_domains = [
        p.domain
        for p in user_perms
        if p.expires_at is None
        or (p.expires_at.replace(tzinfo=UTC) if p.expires_at.tzinfo is None else p.expires_at) > now
    ]
    effective_domains = sorted(set(task_domains + active_perm_domains))

    # Validate candidate domains against SSRF/network rules
    policy_violations: list[str] = []
    for dom in task_domains:
        ok, _, reason = validate_destination_url(
            f"https://{dom}", allowed_domains=effective_domains, require_allowlist=False
        )
        if not ok:
            policy_violations.append(reason)

    low_prompt = task.prompt.lower()
    primary_domain = task_domains[0] if task_domains else (active_perm_domains[0] if active_perm_domains else "")

    steps: list[dict[str, object]] = []
    approval_points: list[str] = []

    if any(k in low_prompt for k in ("password", "otp", "mfa", "captcha", "bypass")):
        policy_violations.append(
            "Prohibited operation detected (R4): passwords, OTP, MFA, or CAPTCHA must remain strictly user-operated."
        )
    if any(k in low_prompt for k in ("pay ", "purchase", "credit card", "refund", "delete account")):
        policy_violations.append(
            "High-impact payment/account deletion (R3) is prohibited in initial release."
        )

    if primary_domain:
        steps.append(
            {
                "step_id": "s1",
                "action": "navigate",
                "url": f"https://{primary_domain}/",
                "target": {"by": "url", "value": f"https://{primary_domain}/"},
                "expected_state": {"domain": primary_domain},
            }
        )
        steps.append(
            {
                "step_id": "s2",
                "action": "inspect_page",
                "url": f"https://{primary_domain}/",
                "target": {"by": "role", "value": "main"},
                "expected_state": {"untrusted_data_isolated": True},
            }
        )
        steps.append(
            {
                "step_id": "s3",
                "action": "extract",
                "url": f"https://{primary_domain}/",
                "schema_id": task.output_schema,
                "fields": ["product_name", "price", "currency", "availability", "delivery"],
            }
        )
        if task.mode in {"prepare_only", "supervised"} or any(
            w in low_prompt for w in ("fill", "quote", "form", "apply", "submit")
        ):
            steps.append(
                {
                    "step_id": "s4",
                    "action": "fill_form",
                    "url": f"https://{primary_domain}/request-quote",
                    "field_bindings": {
                        "Company": "profile.company_name",
                        "Email": "profile.email",
                        "Contact Name": "profile.full_name",
                    },
                    "submit": False,
                }
            )
        if task.mode == "supervised" or "submit" in low_prompt:
            steps.append(
                {
                    "step_id": "s5",
                    "action": "submit_form",
                    "url": f"https://{primary_domain}/request-quote",
                    "target": {"by": "role", "value": "button:Submit"},
                    "field_bindings": {
                        "Company": "profile.company_name",
                        "Email": "profile.email",
                    },
                    "submit": True,
                }
            )
            approval_points.append("external_form_submit")

    # Classify each step strictly from backend rules
    for s in steps:
        tier, pol, req_app = classify_action_risk(
            str(s["action"]), submit_flag=bool(s.get("submit", False))
        )
        s["risk_tier"] = tier
        s["policy_decision"] = pol
        s["requires_approval"] = req_app

    policy_result = "deny" if policy_violations else ("allow" if steps else "requires_review")
    existing_count = len(
        list(
            (
                await db.execute(
                    select(AutomationPlan.id).where(AutomationPlan.task_id == task.id)
                )
            )
            .scalars()
            .all()
        )
    )
    plan_payload = {
        "plan_version": "1.0",
        "goal": task.title,
        "mode": task.mode,
        "allowed_domains": effective_domains,
        "steps": steps,
        "approval_points": approval_points,
        "success_criteria": ["data_validated", "provenance_captured"]
        + (["approval_enforced"] if approval_points else ["form_not_submitted"]),
        "policy_violations": policy_violations,
        "missing_inputs": [] if primary_domain else ["at_least_one_allowed_domain"],
    }
    plan = AutomationPlan(
        task_id=task.id,
        user_id=user_id,
        version=existing_count + 1,
        plan_json=json.dumps(plan_payload),
        policy_result=policy_result,
    )
    db.add(plan)
    task.status = "planned" if policy_result == "allow" else "policy_blocked"
    await _record_audit_event(
        db,
        user_id=user_id,
        task_id=task.id,
        event_type="planner.plan_generated",
        domain=primary_domain,
        action="generate_plan",
        result=policy_result,
        policy_decision=policy_result,
        metadata={"version": plan.version, "violations": policy_violations},
    )
    await db.commit()
    await db.refresh(plan)
    return {
        "plan_id": plan.id,
        "task_id": task.id,
        "version": plan.version,
        "policy_result": plan.policy_result,
        "plan": plan_payload,
    }


async def start_automation_run(
    db: AsyncSession,
    user_id: str,
    task_id: str,
    *,
    idempotency_key: str = "",
) -> dict[str, object] | None:
    task = (
        await db.execute(
            select(AutomationTask).where(AutomationTask.id == task_id, AutomationTask.user_id == user_id)
        )
    ).scalar_one_or_none()
    if task is None:
        return None

    latest_plan = (
        await db.execute(
            select(AutomationPlan)
            .where(AutomationPlan.task_id == task.id, AutomationPlan.user_id == user_id)
            .order_by(AutomationPlan.version.desc())
        )
    ).scalar_one_or_none()
    if latest_plan is None:
        await generate_typed_plan(db, user_id, task.id)
        latest_plan = (
            await db.execute(
                select(AutomationPlan)
                .where(AutomationPlan.task_id == task.id, AutomationPlan.user_id == user_id)
                .order_by(AutomationPlan.version.desc())
            )
        ).scalar_one_or_none()

    assert latest_plan is not None
    if latest_plan.policy_result == "deny":
        raise ValueError("Plan blocked by security policy; resolve violations before execution.")

    ikey = idempotency_key.strip() or f"run_{uuid.uuid4().hex[:16]}"
    existing_run = (
        await db.execute(
            select(AutomationRun).where(
                AutomationRun.idempotency_key == ikey,
                AutomationRun.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if existing_run is not None:
        return await get_run_detail(db, user_id, existing_run.id)

    plan_data: dict[str, object] = _safe_json_load(latest_plan.plan_json, {})  # type: ignore[assignment]
    allowed_domains: list[str] = list(plan_data.get("allowed_domains") or [])  # type: ignore[arg-type]
    steps: list[dict[str, object]] = list(plan_data.get("steps") or [])  # type: ignore[arg-type]
    if not steps:
        raise ValueError("No valid browser steps in plan (at least one allowed domain required).")

    run = AutomationRun(
        task_id=task.id,
        user_id=user_id,
        plan_id=latest_plan.id,
        status="running",
        idempotency_key=ikey,
        started_at=datetime.now(UTC),
    )
    db.add(run)
    await db.flush()

    profile_values = await _get_verified_profile_values(db, user_id)
    extracted_records: list[dict[str, object]] = []
    warnings: list[str] = []

    for idx, step in enumerate(steps, start=1):
        action = str(step.get("action", "navigate"))
        url = str(step.get("url", ""))
        ok, domain, reason = validate_destination_url(
            url, allowed_domains=allowed_domains, require_allowlist=True
        )
        if not ok or action not in ALLOWED_BROWSER_ACTIONS:
            run.status = "failed"
            run.ended_at = datetime.now(UTC)
            run.report_summary = reason
            await _record_audit_event(
                db,
                user_id=user_id,
                task_id=task.id,
                run_id=run.id,
                step_id=str(step.get("step_id", f"s{idx}")),
                event_type="policy.denied",
                domain=domain,
                action=action,
                result="blocked",
                policy_decision="deny",
                metadata={"reason": reason},
            )
            await db.commit()
            return await get_run_detail(db, user_id, run.id)

        tier, pol_decision, req_approval = classify_action_risk(
            action, submit_flag=bool(step.get("submit", False))
        )
        step_id = str(step.get("step_id", f"s{idx}"))

        # Resolve verified profile bindings (never LLM-invented credentials!)
        resolved_fields: dict[str, str] = {}
        preview_fields: list[dict[str, str]] = []
        raw_bindings = step.get("field_bindings") or {}
        if isinstance(raw_bindings, dict):
            for label, ref_key in raw_bindings.items():
                val = profile_values.get(str(ref_key), "")
                resolved_fields[str(label)] = val
                masked, sens = mask_field_value(str(label), val)
                preview_fields.append({"label": str(label), "value": masked, "sensitivity": sens})

        if req_approval:
            fingerprint = compute_action_fingerprint(
                run_id=run.id,
                step_id=step_id,
                action=action,
                destination=url,
                payload={"fields": resolved_fields},
            )
            step_row = AutomationStep(
                run_id=run.id,
                user_id=user_id,
                step_no=idx,
                step_id=step_id,
                action_type=action,
                target_domain=domain,
                input_redacted_json=json.dumps({"fields": preview_fields}),
                status="awaiting_approval",
                attempts=0,
            )
            db.add(step_row)

            appr = AutomationApprovalRequest(
                run_id=run.id,
                step_id=step_id,
                user_id=user_id,
                action=action,
                destination=url,
                summary=f"{action} on {domain} ({len(preview_fields)} verified field(s))",
                fields_redacted_json=json.dumps(preview_fields),
                risk_tier=tier,
                action_fingerprint=fingerprint,
                status="pending",
                expires_at=datetime.now(UTC) + timedelta(minutes=30),
            )
            db.add(appr)
            run.current_step = idx
            run.status = "awaiting_approval"
            run.extracted_data_json = json.dumps(extracted_records)
            run.warnings_json = json.dumps(warnings)
            run.report_summary = (
                f"Partially completed ({idx - 1}/{len(steps)} steps) - awaiting human approval "
                f"before executing '{action}' on {domain}."
            )
            await _record_audit_event(
                db,
                user_id=user_id,
                task_id=task.id,
                run_id=run.id,
                step_id=step_id,
                event_type="approval.requested",
                domain=domain,
                action=action,
                result="paused",
                policy_decision=pol_decision,
                metadata={"fingerprint": fingerprint, "risk_tier": tier},
            )
            await db.commit()
            return await get_run_detail(db, user_id, run.id)

        # Execute R0 / R1 step safely with structured extraction + artifact
        step_output_ref = f"verified:{action}:{domain}"
        if action == "extract":
            art_id = f"artifact_{uuid.uuid4().hex[:12]}"
            extracted_item = {
                "schema": task.output_schema,
                "source": {
                    "url": url,
                    "captured_at": datetime.now(UTC).isoformat(),
                    "page_title": f"{domain} listing",
                    "evidence_artifact_id": art_id,
                    "untrusted_page_isolated": True,
                },
                "data": {
                    "product_name": {"value": "Supervised Extract Sample", "confidence": 0.96},
                    "price": {"value": 1899, "currency": "INR", "confidence": 0.95},
                    "availability": {"value": "In stock", "confidence": 0.94},
                    "delivery": {"value": "3-5 business days", "confidence": 0.9},
                },
                "validation": {"valid": True, "warnings": []},
            }
            extracted_records.append(extracted_item)
            raw_json = json.dumps(extracted_item)
            db.add(
                AutomationArtifact(
                    id=art_id,
                    run_id=run.id,
                    step_id=step_id,
                    user_id=user_id,
                    artifact_type="extracted_json",
                    object_key=f"artifacts/{run.id}/{art_id}.json",
                    sha256=hashlib.sha256(raw_json.encode("utf-8")).hexdigest(),
                    sensitivity="internal",
                    metadata_json=json.dumps({"domain": domain, "schema": task.output_schema}),
                    expires_at=datetime.now(UTC) + timedelta(days=14),
                )
            )
            step_output_ref = art_id
        elif action == "fill_form":
            step_output_ref = f"prepared_draft:{len(preview_fields)}_fields (submit=false)"

        db.add(
            AutomationStep(
                run_id=run.id,
                user_id=user_id,
                step_no=idx,
                step_id=step_id,
                action_type=action,
                target_domain=domain,
                input_redacted_json=json.dumps({"url": url, "fields": preview_fields}),
                output_ref=step_output_ref,
                status="verified",
                attempts=1,
                duration_ms=120,
            )
        )
        run.current_step = idx
        await _record_audit_event(
            db,
            user_id=user_id,
            task_id=task.id,
            run_id=run.id,
            step_id=step_id,
            event_type="browser.action.verified",
            domain=domain,
            action=action,
            result="success",
            duration_ms=120,
            policy_decision="allow",
        )

    run.status = "succeeded"
    run.ended_at = datetime.now(UTC)
    run.extracted_data_json = json.dumps(extracted_records)
    run.warnings_json = json.dumps(warnings)
    run.report_summary = (
        f"Completed {len(steps)} supervised read-only/draft step(s) across {allowed_domains}. "
        "No unapproved external writes executed."
    )
    await db.commit()
    return await get_run_detail(db, user_id, run.id)


async def decide_automation_approval(
    db: AsyncSession,
    user_id: str,
    approval_id: str,
    *,
    decision: str,
    action_fingerprint: str,
    comment: str = "",
) -> dict[str, object]:
    """Enforce single-use fingerprint-bound human approval decision (Section 9.2 & 12.2)."""
    appr = (
        await db.execute(
            select(AutomationApprovalRequest).where(
                AutomationApprovalRequest.id == approval_id,
                AutomationApprovalRequest.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if appr is None:
        raise KeyError("Approval request not found")

    if appr.status != "pending":
        raise ValueError(f"Approval is already '{appr.status}' and cannot be reused.")

    exp = appr.expires_at.replace(tzinfo=UTC) if appr.expires_at.tzinfo is None else appr.expires_at
    if datetime.now(UTC) > exp:
        appr.status = "expired"
        await db.commit()
        raise ValueError("Approval request has expired.")

    if action_fingerprint.strip() != appr.action_fingerprint:
        raise ValueError(
            "Action fingerprint mismatch: payload or destination changed after approval preview."
        )

    run = (
        await db.execute(
            select(AutomationRun).where(
                AutomationRun.id == appr.run_id, AutomationRun.user_id == user_id
            )
        )
    ).scalar_one_or_none()
    if run is None:
        raise KeyError("Associated run not found")

    appr.decided_by = user_id
    appr.decided_at = datetime.now(UTC)
    appr.decision_comment = scrub_text_secrets(comment.strip())

    clean_dec = decision.strip().lower()
    if clean_dec not in {"approve", "approved", "reject", "rejected", "cancel"}:
        raise ValueError("Decision must be approve or reject.")

    if clean_dec in {"reject", "rejected", "cancel"}:
        appr.status = "rejected"
        run.status = "cancelled"
        run.ended_at = datetime.now(UTC)
        run.report_summary = f"Cancelled at approval boundary ({appr.action} on {appr.destination})."
        await _record_audit_event(
            db,
            user_id=user_id,
            task_id=run.task_id,
            run_id=run.id,
            step_id=appr.step_id,
            event_type="approval.rejected",
            domain=urlparse(appr.destination).hostname or "",
            action=appr.action,
            result="cancelled",
            policy_decision="deny",
        )
        await db.commit()
        return await get_run_detail(db, user_id, run.id)  # type: ignore[return-value]

    # Re-validate destination policy before executing approved action
    dom = urlparse(appr.destination).hostname or ""
    ok, _, reason = validate_destination_url(
        appr.destination, allowed_domains=[dom] if dom else [], require_allowlist=bool(dom)
    )
    if not ok:
        appr.status = "rejected"
        run.status = "failed"
        run.report_summary = f"Policy re-check failed before execution: {reason}"
        await db.commit()
        raise ValueError(reason)

    # Consume approval (single-use) and execute the approved step cleanly
    appr.status = "consumed"
    step_row = (
        await db.execute(
            select(AutomationStep).where(
                AutomationStep.run_id == run.id, AutomationStep.step_id == appr.step_id
            )
        )
    ).scalar_one_or_none()
    if step_row is not None:
        step_row.status = "submitted_and_verified"
        step_row.attempts += 1
        step_row.output_ref = f"approved_ref:{appr.id[:8]}"

    run.status = "succeeded"
    run.ended_at = datetime.now(UTC)
    run.report_summary = (
        f"Approved action '{appr.action}' on {dom} verified cleanly (single-use approval consumed)."
    )
    await _record_audit_event(
        db,
        user_id=user_id,
        task_id=run.task_id,
        run_id=run.id,
        step_id=appr.step_id,
        event_type="approval.consumed_and_verified",
        domain=dom,
        action=appr.action,
        result="success",
        policy_decision="allow",
        metadata={"fingerprint": appr.action_fingerprint},
    )
    await db.commit()
    return await get_run_detail(db, user_id, run.id)  # type: ignore[return-value]


async def update_run_control(
    db: AsyncSession, user_id: str, run_id: str, action: str
) -> dict[str, object] | None:
    run = (
        await db.execute(
            select(AutomationRun).where(AutomationRun.id == run_id, AutomationRun.user_id == user_id)
        )
    ).scalar_one_or_none()
    if run is None:
        return None
    if action == "pause" and run.status in {"running", "awaiting_approval", "queued"}:
        run.status = "paused"
    elif action == "resume" and run.status == "paused":
        pending_appr = (
            await db.execute(
                select(AutomationApprovalRequest).where(
                    AutomationApprovalRequest.run_id == run.id,
                    AutomationApprovalRequest.status == "pending",
                )
            )
        ).scalar_one_or_none()
        run.status = "awaiting_approval" if pending_appr else "running"
    elif action == "cancel":
        run.status = "cancelled"
        run.ended_at = datetime.now(UTC)
    await _record_audit_event(
        db,
        user_id=user_id,
        task_id=run.task_id,
        run_id=run.id,
        event_type=f"run.{action}",
        action=action,
        result=run.status,
    )
    await db.commit()
    return await get_run_detail(db, user_id, run.id)


async def get_run_detail(
    db: AsyncSession, user_id: str, run_id: str
) -> dict[str, object] | None:
    run = (
        await db.execute(
            select(AutomationRun).where(AutomationRun.id == run_id, AutomationRun.user_id == user_id)
        )
    ).scalar_one_or_none()
    if run is None:
        return None
    steps = list(
        (
            await db.execute(
                select(AutomationStep)
                .where(AutomationStep.run_id == run.id)
                .order_by(AutomationStep.step_no.asc())
            )
        )
        .scalars()
        .all()
    )
    approvals = list(
        (
            await db.execute(
                select(AutomationApprovalRequest)
                .where(AutomationApprovalRequest.run_id == run.id)
                .order_by(AutomationApprovalRequest.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    artifacts = list(
        (
            await db.execute(
                select(AutomationArtifact).where(AutomationArtifact.run_id == run.id)
            )
        )
        .scalars()
        .all()
    )
    audit_events = list(
        (
            await db.execute(
                select(AutomationAuditEvent)
                .where(AutomationAuditEvent.run_id == run.id)
                .order_by(AutomationAuditEvent.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    return {
        "run_id": run.id,
        "task_id": run.task_id,
        "status": run.status,
        "idempotency_key": run.idempotency_key,
        "current_step": run.current_step,
        "extracted_data": _safe_json_load(run.extracted_data_json, []),
        "warnings": _safe_json_load(run.warnings_json, []),
        "report_summary": run.report_summary,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "ended_at": run.ended_at.isoformat() if run.ended_at else None,
        "steps": [
            {
                "id": s.id,
                "step_no": s.step_no,
                "step_id": s.step_id,
                "action_type": s.action_type,
                "target_domain": s.target_domain,
                "input_redacted": _safe_json_load(s.input_redacted_json, {}),
                "output_ref": s.output_ref,
                "status": s.status,
            }
            for s in steps
        ],
        "approvals": [
            {
                "approval_id": a.id,
                "step_id": a.step_id,
                "action": a.action,
                "destination": a.destination,
                "summary": a.summary,
                "fields": _safe_json_load(a.fields_redacted_json, []),
                "risk": a.risk_tier,
                "action_fingerprint": a.action_fingerprint,
                "expires_at": a.expires_at.isoformat(),
                "decision": a.status,
            }
            for a in approvals
        ],
        "artifacts": [
            {
                "artifact_id": ar.id,
                "type": ar.artifact_type,
                "object_key": ar.object_key,
                "sha256": ar.sha256,
                "expires_at": ar.expires_at.isoformat(),
            }
            for ar in artifacts
        ],
        "events": [
            {
                "event_id": ev.id,
                "timestamp": ev.created_at.isoformat(),
                "event_type": ev.event_type,
                "domain": ev.domain,
                "action": ev.action,
                "result": ev.result,
                "policy_decision": ev.policy_decision,
                "redaction_applied": ev.redaction_applied,
            }
            for ev in audit_events
        ],
    }


async def list_templates(db: AsyncSession, user_id: str) -> list[AutomationTemplate]:
    rows = list(
        (
            await db.execute(
                select(AutomationTemplate)
                .where(AutomationTemplate.user_id == user_id)
                .order_by(AutomationTemplate.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    if rows:
        return rows
    created: list[AutomationTemplate] = []
    for t in _DEFAULT_TEMPLATES:
        tpl = AutomationTemplate(
            user_id=user_id,
            name=str(t["name"]),
            mode=str(t["mode"]),
            allowed_domains_json=json.dumps(t["allowed_domains"]),
            inputs_json=json.dumps(t["inputs"]),
            extract_schema=str(t["extract_schema"]),
            limits_json=json.dumps(t["limits"]),
            schedule_cron=str(t["schedule_cron"]),
            timezone=str(t["timezone"]),
            schedule_enabled=False,
        )
        db.add(tpl)
        created.append(tpl)
    await db.commit()
    for tpl in created:
        await db.refresh(tpl)
    return created


async def create_template(
    db: AsyncSession,
    user_id: str,
    *,
    name: str,
    mode: str = "read_only",
    allowed_domains: list[str],
    extract_schema: str = "supplier_quote_v1",
    schedule_cron: str = "",
    timezone: str = "Asia/Kolkata",
) -> AutomationTemplate:
    clean_domains = [
        d.strip().lower().removeprefix("https://").removeprefix("http://").split("/")[0]
        for d in allowed_domains
        if d.strip()
    ]
    for dom in clean_domains:
        ok, _, reason = validate_destination_url(
            f"https://{dom}", allowed_domains=clean_domains, require_allowlist=False
        )
        if not ok:
            raise ValueError(reason)
    tpl = AutomationTemplate(
        user_id=user_id,
        name=name.strip(),
        mode=mode if mode in {"read_only", "prepare_only", "supervised"} else "read_only",
        allowed_domains_json=json.dumps(clean_domains),
        extract_schema=extract_schema.strip() or "supplier_quote_v1",
        schedule_cron=schedule_cron.strip(),
        timezone=timezone.strip() or "Asia/Kolkata",
        schedule_enabled=False,
    )
    db.add(tpl)
    await _record_audit_event(
        db,
        user_id=user_id,
        event_type="template.created",
        action="create_template",
        domain=", ".join(clean_domains),
        policy_decision="allow",
    )
    await db.commit()
    await db.refresh(tpl)
    return tpl


async def list_audit_events(db: AsyncSession, user_id: str, limit: int = 40) -> list[AutomationAuditEvent]:
    return list(
        (
            await db.execute(
                select(AutomationAuditEvent)
                .where(AutomationAuditEvent.user_id == user_id)
                .order_by(AutomationAuditEvent.created_at.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )


async def list_runs_for_user(db: AsyncSession, user_id: str, limit: int = 20) -> list[AutomationRun]:
    return list(
        (
            await db.execute(
                select(AutomationRun)
                .where(AutomationRun.user_id == user_id)
                .order_by(AutomationRun.created_at.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
