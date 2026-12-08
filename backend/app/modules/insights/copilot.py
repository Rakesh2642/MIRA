"""Evidence-first Work Intelligence, Blocker Lifecycle, Ranked Insights, Claim Ledger & DOCX Reports."""

from __future__ import annotations

import hashlib
import io
import json
import re
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import docx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.core import (
    AchievementClaim,
    ProactiveInsightRecord,
    Project,
    Reminder,
    Task,
    WorkActivityRecord,
    WorkBlocker,
    WorkReport,
    WorkSourceEvent,
)
from app.modules.reminders.service import resolve_user_timezone

_BLOCKER_SIGNAL_RE = re.compile(
    r"(?i)\b(blocked|waiting for|waiting on|pending access|pending approval|stuck on)\b"
)
_METRIC_CLAIM_RE = re.compile(r"(\d+(?:\.\d+)?\s*%|\b\d+x\b|\$\s?\d+|₹\s?\d+)", re.IGNORECASE)


def _safe_json(raw: str | None, default: object) -> object:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def compute_priority_score(
    *, urgency: float, impact: float, goal_alignment: float, actionability: float
) -> float:
    """Section 7.4 transparent weighted priority score (0..100)."""
    score = (
        0.35 * max(0.0, min(100.0, urgency))
        + 0.30 * max(0.0, min(100.0, impact))
        + 0.20 * max(0.0, min(100.0, goal_alignment))
        + 0.15 * max(0.0, min(100.0, actionability))
    )
    return round(score, 2)


def validate_claim_groundedness(
    *, claim_text: str, evidence_ids: list[str], impact_metric: dict[str, object]
) -> list[str]:
    """Enforce Section 5.4 & 15.3 groundedness rules against fabricated percentage/impact claims."""
    warnings: list[str] = []
    if not evidence_ids:
        warnings.append("Missing supporting evidence_ids; cannot confirm claim without provenance.")
    if _METRIC_CLAIM_RE.search(claim_text):
        has_baseline = bool(impact_metric.get("baseline")) and bool(
            impact_metric.get("observed") or impact_metric.get("value")
        )
        if not has_baseline:
            warnings.append(
                "Unsupported metric/percentage claim without measured baseline and observed value."
            )
    return warnings


async def capture_work_activity(
    db: AsyncSession,
    user_id: str,
    *,
    summary: str,
    project_ref: str = "",
    work_item_ref: str = "",
    actions: list[str] | None = None,
    outcome: str = "",
    blocker: str | None = None,
    source_type: str = "manual",
    capture_method: str = "text",
    external_object_id: str = "",
    source_url: str = "",
    timezone_name: str = "Asia/Kolkata",
    occurred_at: datetime | None = None,
    auto_confirm: bool = False,
) -> dict[str, object]:
    """Capture manual/voice/provider work activity with immutable source event + provenance."""
    now = datetime.now(UTC)
    occ_utc = (
        (occurred_at.replace(tzinfo=UTC) if occurred_at.tzinfo is None else occurred_at.astimezone(UTC))
        if occurred_at
        else now
    )

    # Resolve unambiguous project ref if user supplied hint or matching title; leave blank if ambiguous
    resolved_project = project_ref.strip()
    if resolved_project:
        projs = list(
            (await db.execute(select(Project).where(Project.user_id == user_id))).scalars().all()
        )
        matches = [p.name for p in projs if resolved_project.lower() in p.name.lower()]
        if len(matches) == 1:
            resolved_project = matches[0]

    norm_payload = {
        "summary": summary.strip(),
        "project_ref": resolved_project,
        "work_item_ref": work_item_ref.strip(),
        "actions": actions or [],
        "outcome": outcome.strip(),
    }
    chash = hashlib.sha256(
        json.dumps(norm_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

    ver_status = "confirmed" if auto_confirm else "unverified"
    ev_class = "A" if source_type in {"jira", "github"} else "B"

    src_ev = WorkSourceEvent(
        user_id=user_id,
        source_type=source_type,
        external_object_id=external_object_id.strip(),
        source_url=source_url.strip(),
        captured_by=capture_method if capture_method in {"connector", "user", "voice"} else "user",
        verification_status=ver_status,
        content_hash=f"sha256:{chash}",
        normalized_payload_json=json.dumps(norm_payload),
        occurred_at=occ_utc,
        observed_at=now,
    )
    db.add(src_ev)
    await db.flush()

    blocker_text = (blocker or "").strip()
    if not blocker_text and _BLOCKER_SIGNAL_RE.search(summary):
        blocker_text = summary.strip()

    act = WorkActivityRecord(
        user_id=user_id,
        source_event_id=src_ev.id,
        project_ref=resolved_project,
        work_item_ref=work_item_ref.strip(),
        summary=summary.strip(),
        actions_json=json.dumps(actions or []),
        outcome=outcome.strip(),
        blocker_text=blocker_text,
        evidence_class=ev_class,
        verification_status=ver_status,
        confidence=0.92 if resolved_project and outcome.strip() else 0.78,
        timezone=timezone_name,
        occurred_at=occ_utc,
    )
    db.add(act)
    await db.flush()

    created_blocker_id: str | None = None
    if blocker_text:
        blk = WorkBlocker(
            user_id=user_id,
            project_ref=resolved_project,
            title=blocker_text[:200],
            cause=blocker_text,
            impact="Requires clarification/unblocking" if not resolved_project else f"May delay {resolved_project}",
            owner="unknown",
            eta="unknown",
            severity="medium",
            status="active",
            evidence_ids_json=json.dumps([act.id, src_ev.id]),
        )
        db.add(blk)
        await db.flush()
        created_blocker_id = blk.id

    await db.commit()
    await db.refresh(act)
    return {
        "activity": act,
        "source_event_id": src_ev.id,
        "blocker_created_id": created_blocker_id,
    }


async def list_work_activities(
    db: AsyncSession,
    user_id: str,
    *,
    project_ref: str | None = None,
    verification_status: str | None = None,
    limit: int = 40,
) -> list[WorkActivityRecord]:
    stmt = select(WorkActivityRecord).where(WorkActivityRecord.user_id == user_id)
    if project_ref:
        stmt = stmt.where(WorkActivityRecord.project_ref == project_ref)
    if verification_status:
        stmt = stmt.where(WorkActivityRecord.verification_status == verification_status)
    stmt = stmt.order_by(WorkActivityRecord.occurred_at.desc()).limit(limit)
    return list((await db.execute(stmt)).scalars().all())


async def update_work_activity(
    db: AsyncSession,
    user_id: str,
    activity_id: str,
    *,
    verification_status: str | None = None,
    project_ref: str | None = None,
    outcome: str | None = None,
    summary: str | None = None,
) -> WorkActivityRecord | None:
    act = (
        await db.execute(
            select(WorkActivityRecord).where(
                WorkActivityRecord.id == activity_id, WorkActivityRecord.user_id == user_id
            )
        )
    ).scalar_one_or_none()
    if act is None:
        return None
    if verification_status and verification_status in {"unverified", "confirmed", "rejected"}:
        act.verification_status = verification_status
        if act.source_event_id:
            ev = (
                await db.execute(
                    select(WorkSourceEvent).where(WorkSourceEvent.id == act.source_event_id)
                )
            ).scalar_one_or_none()
            if ev is not None:
                ev.verification_status = verification_status
    if project_ref is not None:
        act.project_ref = project_ref.strip()
    if outcome is not None:
        act.outcome = outcome.strip()
    if summary is not None and summary.strip():
        act.summary = summary.strip()
    await db.commit()
    await db.refresh(act)
    return act


async def list_blockers(
    db: AsyncSession, user_id: str, *, status: str | None = None
) -> list[WorkBlocker]:
    stmt = select(WorkBlocker).where(WorkBlocker.user_id == user_id)
    if status:
        stmt = stmt.where(WorkBlocker.status == status)
    stmt = stmt.order_by(WorkBlocker.created_at.desc())
    return list((await db.execute(stmt)).scalars().all())


async def update_blocker(
    db: AsyncSession,
    user_id: str,
    blocker_id: str,
    *,
    owner: str | None = None,
    eta: str | None = None,
    cause: str | None = None,
    status: str | None = None,
    severity: str | None = None,
) -> WorkBlocker | None:
    blk = (
        await db.execute(
            select(WorkBlocker).where(WorkBlocker.id == blocker_id, WorkBlocker.user_id == user_id)
        )
    ).scalar_one_or_none()
    if blk is None:
        return None
    if owner is not None:
        blk.owner = owner.strip() or "unknown"
    if eta is not None:
        blk.eta = eta.strip() or "unknown"
    if cause is not None:
        blk.cause = cause.strip()
    if severity in {"low", "medium", "high", "critical"}:
        blk.severity = severity
    if status in {"active", "resolved", "dismissed"}:
        blk.status = status
        if status == "resolved":
            blk.resolved_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(blk)
    return blk


async def compute_and_list_ranked_insights(
    db: AsyncSession, user_id: str
) -> list[ProactiveInsightRecord]:
    """Evaluate active blockers, stale tasks (>48h), unconfirmed work & deadlines into ranked insights."""
    now = datetime.now(UTC)
    existing = list(
        (
            await db.execute(
                select(ProactiveInsightRecord).where(ProactiveInsightRecord.user_id == user_id)
            )
        )
        .scalars()
        .all()
    )
    by_dedupe = {row.dedupe_key: row for row in existing}

    candidates: list[dict[str, object]] = []

    # 1. Active Blockers
    blockers = await list_blockers(db, user_id, status="active")
    for b in blockers[:5]:
        candidates.append(
            {
                "dedupe_key": f"blocker:{b.id}",
                "insight_type": "blocker",
                "title": f"Blocker pending: {b.title[:90]}",
                "summary": f"Owner: {b.owner} | ETA: {b.eta}. {b.impact}",
                "why_it_matters": "Unresolved impediments risk downstream milestone slippage.",
                "evidence_ids": _safe_json(b.evidence_ids_json, [b.id]),
                "confidence": 0.9,
                "severity": b.severity,
                "score": compute_priority_score(
                    urgency=85 if b.severity in {"high", "critical"} else 70,
                    impact=80,
                    goal_alignment=75,
                    actionability=85,
                ),
                "recommended_action": {"type": "clarify_or_unblock", "requires_approval": True},
            }
        )

    # 2. Unconfirmed captured activities needing daily review
    unconfirmed = await list_work_activities(db, user_id, verification_status="unverified", limit=10)
    if unconfirmed:
        candidates.append(
            {
                "dedupe_key": f"daily_review:{now.date().isoformat()}",
                "insight_type": "follow_up",
                "title": f"{len(unconfirmed)} captured work item(s) awaiting your confirmation",
                "summary": f"Latest: '{unconfirmed[0].summary[:100]}'. Confirm attribution/outcome before reporting.",
                "why_it_matters": "Only verified items become confirmed deliverables in weekly and appraisal reports.",
                "evidence_ids": [a.id for a in unconfirmed[:5]],
                "confidence": 0.95,
                "severity": "medium",
                "score": compute_priority_score(
                    urgency=65, impact=70, goal_alignment=85, actionability=95
                ),
                "recommended_action": {"type": "daily_confirmation", "requires_approval": False},
            }
        )

    # 3. Stale tasks (>48h without completion) -> suggests stale-work check, NEVER asserts 'blocked'
    tasks = list(
        (
            await db.execute(
                select(Task).where(
                    Task.user_id == user_id,
                    Task.status.in_(["pending", "in_progress", "open"]),
                )
            )
        )
        .scalars()
        .all()
    )
    stale_cutoff = now - timedelta(hours=48)
    for t in tasks[:10]:
        created = t.created_at.replace(tzinfo=UTC) if t.created_at.tzinfo is None else t.created_at
        if created <= stale_cutoff:
            candidates.append(
                {
                    "dedupe_key": f"stale_task:{t.id}",
                    "insight_type": "pattern",
                    "title": f"Suggest stale-work check: '{t.title}'",
                    "summary": "No updates logged in >48h. Still active, deferred, or blocked?",
                    "why_it_matters": "Inactivity alone does not mean blocked; checking keeps your backlog honest.",
                    "evidence_ids": [t.id],
                    "confidence": 0.82,
                    "severity": "low",
                    "score": compute_priority_score(
                        urgency=45, impact=55, goal_alignment=60, actionability=80
                    ),
                    "recommended_action": {"type": "stale_work_check", "requires_approval": False},
                }
            )

    # 4. Due / Upcoming reminders
    rems = list(
        (
            await db.execute(
                select(Reminder).where(
                    Reminder.user_id == user_id, Reminder.status == "triggered"
                )
            )
        )
        .scalars()
        .all()
    )
    for r in rems[:3]:
        candidates.append(
            {
                "dedupe_key": f"triggered_rem:{r.id}",
                "insight_type": "deadline_risk",
                "title": f"Triggered reminder pending action: {r.title}",
                "summary": f"Priority={r.priority}; snooze or mark completed once handled.",
                "why_it_matters": "Clear triggered alerts to keep focus windows uninterrupted.",
                "evidence_ids": [r.id],
                "confidence": 0.98,
                "severity": "high" if r.priority in {"high", "critical"} else "medium",
                "score": compute_priority_score(
                    urgency=90, impact=75, goal_alignment=75, actionability=95
                ),
                "recommended_action": {"type": "complete_or_snooze", "requires_approval": False},
            }
        )

    for c in candidates:
        dkey = str(c["dedupe_key"])
        row = by_dedupe.get(dkey)
        if row is None:
            row = ProactiveInsightRecord(
                user_id=user_id,
                insight_type=str(c["insight_type"]),
                title=str(c["title"]),
                summary=str(c["summary"]),
                why_it_matters=str(c["why_it_matters"]),
                evidence_ids_json=json.dumps(c["evidence_ids"]),
                confidence=float(c["confidence"]),  # type: ignore[arg-type]
                severity=str(c["severity"]),
                priority_score=float(c["score"]),  # type: ignore[arg-type]
                recommended_action_json=json.dumps(c["recommended_action"]),
                status="new",
                dedupe_key=dkey,
                expires_at=now + timedelta(days=3),
            )
            db.add(row)
        elif row.status == "new":
            row.title = str(c["title"])
            row.summary = str(c["summary"])
            row.priority_score = float(c["score"])  # type: ignore[arg-type]

    await db.commit()

    active_rows = list(
        (
            await db.execute(
                select(ProactiveInsightRecord)
                .where(
                    ProactiveInsightRecord.user_id == user_id,
                    ProactiveInsightRecord.status.notin_(["dismissed", "incorrect"]),
                )
                .order_by(ProactiveInsightRecord.priority_score.desc())
            )
        )
        .scalars()
        .all()
    )
    return active_rows


async def submit_insight_feedback(
    db: AsyncSession, user_id: str, insight_id: str, *, action: str
) -> ProactiveInsightRecord | None:
    row = (
        await db.execute(
            select(ProactiveInsightRecord).where(
                ProactiveInsightRecord.id == insight_id,
                ProactiveInsightRecord.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        return None
    mapping = {
        "accept": "accepted",
        "dismiss": "dismissed",
        "snooze": "snoozed",
        "mark_incorrect": "incorrect",
    }
    row.status = mapping.get(action.strip().lower(), "dismissed")
    await db.commit()
    await db.refresh(row)
    return row


async def create_claim(
    db: AsyncSession,
    user_id: str,
    *,
    title: str,
    claim_text: str,
    claim_type: str = "delivery",
    project_ref: str = "",
    competency_tags: list[str] | None = None,
    evidence_ids: list[str] | None = None,
    impact_metric: dict[str, object] | None = None,
    period_start: str = "",
    period_end: str = "",
) -> AchievementClaim:
    ev_ids = evidence_ids or []
    metric = impact_metric or {}
    warnings = validate_claim_groundedness(
        claim_text=claim_text, evidence_ids=ev_ids, impact_metric=metric
    )
    claim = AchievementClaim(
        user_id=user_id,
        project_ref=project_ref.strip(),
        title=title.strip(),
        claim_text=claim_text.strip(),
        claim_type=claim_type,
        competency_tags_json=json.dumps(competency_tags or []),
        evidence_ids_json=json.dumps(ev_ids),
        impact_metric_json=json.dumps(metric),
        period_start=period_start,
        period_end=period_end,
        verification_status="disputed" if warnings else "needs_confirmation",
        grounding_warnings_json=json.dumps(warnings),
    )
    db.add(claim)
    await db.commit()
    await db.refresh(claim)
    return claim


async def list_claims(
    db: AsyncSession, user_id: str, *, status: str | None = None
) -> list[AchievementClaim]:
    stmt = select(AchievementClaim).where(AchievementClaim.user_id == user_id)
    if status:
        stmt = stmt.where(AchievementClaim.verification_status == status)
    stmt = stmt.order_by(AchievementClaim.created_at.desc())
    return list((await db.execute(stmt)).scalars().all())


async def update_claim(
    db: AsyncSession,
    user_id: str,
    claim_id: str,
    *,
    claim_text: str | None = None,
    verification_status: str | None = None,
    impact_metric: dict[str, object] | None = None,
    evidence_ids: list[str] | None = None,
) -> AchievementClaim:
    claim = (
        await db.execute(
            select(AchievementClaim).where(
                AchievementClaim.id == claim_id, AchievementClaim.user_id == user_id
            )
        )
    ).scalar_one_or_none()
    if claim is None:
        raise KeyError("Achievement claim not found")

    if claim_text is not None and claim_text.strip():
        claim.claim_text = claim_text.strip()
    if impact_metric is not None:
        claim.impact_metric_json = json.dumps(impact_metric)
    if evidence_ids is not None:
        claim.evidence_ids_json = json.dumps(evidence_ids)

    cur_ev: list[str] = list(_safe_json(claim.evidence_ids_json, []))  # type: ignore[arg-type]
    cur_metric: dict[str, object] = dict(_safe_json(claim.impact_metric_json, {}))  # type: ignore[arg-type]
    warnings = validate_claim_groundedness(
        claim_text=claim.claim_text, evidence_ids=cur_ev, impact_metric=cur_metric
    )
    claim.grounding_warnings_json = json.dumps(warnings)

    if verification_status:
        if verification_status == "confirmed" and warnings:
            raise ValueError(f"Cannot confirm claim until groundedness warnings resolved: {'; '.join(warnings)}")
        if verification_status in {"draft", "needs_confirmation", "confirmed", "disputed", "rejected"}:
            claim.verification_status = verification_status
            if verification_status == "confirmed":
                claim.user_approved_at = datetime.now(UTC)

    await db.commit()
    await db.refresh(claim)
    return claim


async def generate_work_report(
    db: AsyncSession,
    user_id: str,
    *,
    report_type: str = "weekly",
    period_start: str | None = None,
    period_end: str | None = None,
    timezone_name: str = "Asia/Kolkata",
) -> WorkReport:
    """Build evidence-grounded Weekly or Quarterly/Annual Appraisal report (Sections 9.1 & 9.2)."""
    try:
        tz = ZoneInfo(timezone_name)
    except Exception:
        tz = resolve_user_timezone(timezone_name)
    today_local = datetime.now(tz).date()
    if report_type == "weekly":
        start_d = date.fromisoformat(period_start) if period_start else (today_local - timedelta(days=today_local.weekday()))
        end_d = date.fromisoformat(period_end) if period_end else (start_d + timedelta(days=4))
    else:
        start_d = date.fromisoformat(period_start) if period_start else (today_local - timedelta(days=90))
        end_d = date.fromisoformat(period_end) if period_end else today_local

    activities = await list_work_activities(db, user_id, limit=100)
    blockers = await list_blockers(db, user_id, status="active")
    tasks = list(
        (await db.execute(select(Task).where(Task.user_id == user_id))).scalars().all()
    )
    claims = await list_claims(db, user_id)

    confirmed_acts = [a for a in activities if a.verification_status == "confirmed"]
    unconfirmed_acts = [a for a in activities if a.verification_status == "unverified"]
    done_tasks = [t for t in tasks if t.status == "completed"]
    in_prog_tasks = [t for t in tasks if t.status in {"in_progress", "ready_for_qa", "pending"}]
    confirmed_claims = [c for c in claims if c.verification_status == "confirmed"]

    if report_type in {"quarterly", "annual"}:
        sections = [
            {
                "key": "confirmed_achievements",
                "text": (
                    f"{len(confirmed_claims)} confirmed achievement claim(s) in {start_d.isoformat()} .. {end_d.isoformat()}: "
                    + ("; ".join(f"{c.title}: {c.claim_text}" for c in confirmed_claims) or "No confirmed claims yet—confirm draft claims before appraisal submission.")
                ),
                "evidence_ids": [c.id for c in confirmed_claims],
                "verification": "confirmed" if confirmed_claims else "unverified",
            },
            {
                "key": "gaps_needing_confirmation",
                "text": f"{len(unconfirmed_acts)} work activity record(s) and {len(claims) - len(confirmed_claims)} claim(s) still require user confirmation or baseline metrics.",
                "evidence_ids": [a.id for a in unconfirmed_acts[:5]],
                "verification": "needs_confirmation",
            },
        ]
    else:
        completed_lines = [
            f"{a.summary}" + (f" (Outcome: {a.outcome})" if a.outcome else " [outcome not recorded]")
            for a in confirmed_acts
        ] + [
            f"Ticket '{t.title}' status=completed [status change only; no measured business impact attached]"
            for t in done_tasks
            if not any(t.title.lower() in a.summary.lower() for a in confirmed_acts)
        ]
        sections = [
            {
                "key": "executive_summary",
                "text": (
                    f"Period {start_d.isoformat()} to {end_d.isoformat()} ({timezone_name}): "
                    f"{len(confirmed_acts)} confirmed activity outcome(s), {len(done_tasks)} completed task(s), "
                    f"{len(blockers)} active blocker(s)."
                ),
                "evidence_ids": [a.id for a in confirmed_acts[:5]],
                "verification": "confirmed" if confirmed_acts else "unverified",
            },
            {
                "key": "completed_work",
                "text": "; ".join(completed_lines) or "No confirmed completed deliverables logged in this period yet.",
                "evidence_ids": [a.id for a in confirmed_acts] + [t.id for t in done_tasks],
                "verification": "confirmed" if confirmed_acts else "mixed",
            },
            {
                "key": "in_progress",
                "text": "; ".join(f"{t.title} ({t.status})" for t in in_prog_tasks[:6]) or "No active WIP tasks.",
                "evidence_ids": [t.id for t in in_prog_tasks[:6]],
                "verification": "confirmed",
            },
            {
                "key": "blockers",
                "text": "; ".join(f"{b.title} (owner={b.owner}, eta={b.eta})" for b in blockers) or "No active blockers.",
                "evidence_ids": [b.id for b in blockers],
                "verification": "confirmed",
            },
        ]

    prior_versions = len(
        list(
            (
                await db.execute(
                    select(WorkReport.id).where(
                        WorkReport.user_id == user_id,
                        WorkReport.report_type == report_type,
                    )
                )
            )
            .scalars()
            .all()
        )
    )
    data_quality = {
        "unconfirmed_items": len(unconfirmed_acts),
        "confirmed_activities": len(confirmed_acts),
        "confirmed_claims": len(confirmed_claims),
        "active_blockers": len(blockers),
        "note": "Private draft by default; review and confirm before sharing.",
    }
    report = WorkReport(
        user_id=user_id,
        report_type=report_type,
        period_start=start_d.isoformat(),
        period_end=end_d.isoformat(),
        timezone=timezone_name,
        status="draft",
        version=prior_versions + 1,
        sections_json=json.dumps(sections),
        data_quality_json=json.dumps(data_quality),
        prompt_version="weekly-summary-v1" if report_type == "weekly" else "appraisal-portfolio-v1",
    )
    db.add(report)
    await db.commit()
    await db.refresh(report)
    return report


async def list_work_reports(db: AsyncSession, user_id: str) -> list[WorkReport]:
    return list(
        (
            await db.execute(
                select(WorkReport)
                .where(WorkReport.user_id == user_id)
                .order_by(WorkReport.created_at.desc())
            )
        )
        .scalars()
        .all()
    )


async def get_work_report(
    db: AsyncSession, user_id: str, report_id: str
) -> WorkReport | None:
    return (
        await db.execute(
            select(WorkReport).where(WorkReport.id == report_id, WorkReport.user_id == user_id)
        )
    ).scalar_one_or_none()


async def confirm_work_report(
    db: AsyncSession, user_id: str, report_id: str
) -> WorkReport | None:
    rep = await get_work_report(db, user_id, report_id)
    if rep is None:
        return None
    rep.status = "confirmed"
    await db.commit()
    await db.refresh(rep)
    return rep


def render_report_docx(report: WorkReport) -> bytes:
    """Export verified Weekly or Appraisal report as an immutable private DOCX document (Section 9.3)."""
    doc = docx.Document()
    doc.add_heading(f"MIRA {report.report_type.title()} Report (v{report.version})", level=1)
    doc.add_paragraph(
        f"Period: {report.period_start} to {report.period_end} ({report.timezone}) | "
        f"Status: {report.status} | Generated: {report.created_at.isoformat()}"
    )
    sections: list[dict[str, object]] = list(_safe_json(report.sections_json, []))  # type: ignore[arg-type]
    for sec in sections:
        doc.add_heading(str(sec.get("key", "Section")).replace("_", " ").title(), level=2)
        doc.add_paragraph(str(sec.get("text", "")))
        ev_ids = sec.get("evidence_ids") or []
        doc.add_paragraph(
            f"Verification: {sec.get('verification', 'unverified')} | Evidence IDs: {', '.join(str(x) for x in ev_ids) or 'None'}"
        )
    dq: dict[str, object] = dict(_safe_json(report.data_quality_json, {}))  # type: ignore[arg-type]
    doc.add_heading("Data Quality & Provenance Metadata", level=2)
    doc.add_paragraph(json.dumps(dq, indent=2))
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
