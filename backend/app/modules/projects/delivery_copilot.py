"""AI Delivery Copilot engine for Module 6 (Projects, GitHub events, Assignments, Docs & Code Assist).

Guardrails enforced here:
- Human-in-the-loop: assignments and release/closure require human approval; PR merge moves tasks to
  `ready_for_qa` rather than auto-closing as Done.
- Facts vs Suggestions: all status updates and answers separate verified facts from AI suggestions.
- Responsible engineering metrics: measures delivery flow (completion rate, CI pass rate, blocked count,
  cycle time, review wait, velocity, scope changes) rather than commit count / LOC per developer.
- Secret hygiene: source inspection strictly delegates to read-only `diagnostics.service` (blocks `.env`,
  `.git`, DBs) and scrubs credential-like patterns before returning output.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from google import genai
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.core import (
    AssignmentRecommendation,
    DeliveryAuditLog,
    GitHubDeliveryEvent,
    Project,
    Task,
    TeamMember,
)
from app.modules.diagnostics.service import PROJECT_ROOT, read_source_file, search_source_code

logger = logging.getLogger(__name__)

_SECRET_PATTERN = re.compile(
    r"(?i)(api[_-]?key|secret|password|token|authorization|private[_-]?key)\s*[:=]\s*['\"]?[^\s'\";]+['\"]?"
)
_TICKET_RE = re.compile(r"\b([A-Z]{2,8}-\d{1,6})\b")
_TRAILING_NUM_RE = re.compile(r"-(\d{2,6})(?:\b|$)")

_DEFAULT_TEAM = [
    {
        "name": "Rohan Sharma",
        "role": "Senior Backend & Payments Engineer",
        "skills": ["Python", "FastAPI", "Node.js", "PostgreSQL", "REST API", "Payments", "SQL"],
        "experience_level": "senior",
        "sprint_capacity_hours": 32,
        "assigned_hours": 16,
        "availability_status": "available",
        "timezone": "Asia/Kolkata",
        "domain_tags": ["payments", "backend", "api", "security"],
        "past_performance_notes": "Delivered Stripe/Razorpay ledger and retry architecture cleanly.",
        "github_username": "rohan-dev",
    },
    {
        "name": "Ananya Iyer",
        "role": "Staff Full-Stack & Review Lead",
        "skills": ["React", "TypeScript", "Python", "FastAPI", "Payments", "PostgreSQL", "System Design"],
        "experience_level": "lead",
        "sprint_capacity_hours": 28,
        "assigned_hours": 20,
        "availability_status": "limited",
        "timezone": "Asia/Kolkata",
        "domain_tags": ["payments", "refunds", "frontend", "architecture"],
        "past_performance_notes": "Led previous refund workflow hardening and idempotency reviews.",
        "github_username": "ananya-lead",
    },
    {
        "name": "Karthik Nair",
        "role": "Platform, DevOps & QA Engineer",
        "skills": ["Docker", "CI/CD", "GitHub Actions", "AWS", "Pytest", "Playwright", "QA"],
        "experience_level": "mid",
        "sprint_capacity_hours": 36,
        "assigned_hours": 12,
        "availability_status": "available",
        "timezone": "Asia/Kolkata",
        "domain_tags": ["infrastructure", "devops", "qa", "ci"],
        "past_performance_notes": "Maintains CI runners, E2E suites, and deployment pipelines.",
        "github_username": "karthik-ops",
    },
]


def _scrub_secrets(text: str) -> str:
    return _SECRET_PATTERN.sub(r"\1=[REDACTED]", text)


def _safe_json_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return [str(x) for x in parsed] if isinstance(parsed, list) else []
    except json.JSONDecodeError:
        return []


async def _log_audit(
    db: AsyncSession,
    project_id: str,
    user_id: str,
    *,
    action: str,
    actor: str = "ai_copilot",
    fact_vs_suggestion: str = "fact",
    detail: str = "",
    citations: list[str] | None = None,
) -> DeliveryAuditLog:
    row = DeliveryAuditLog(
        project_id=project_id,
        user_id=user_id,
        action=action,
        actor=actor,
        fact_vs_suggestion=fact_vs_suggestion,
        detail=_scrub_secrets(detail)[:2000],
        citations_json=json.dumps(citations or []),
    )
    db.add(row)
    return row


async def list_team_members(db: AsyncSession, user_id: str) -> list[TeamMember]:
    rows = list(
        (
            await db.execute(
                select(TeamMember)
                .where(TeamMember.user_id == user_id)
                .order_by(TeamMember.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    if rows:
        return rows

    created: list[TeamMember] = []
    for member in _DEFAULT_TEAM:
        tm = TeamMember(
            user_id=user_id,
            name=str(member["name"]),
            role=str(member["role"]),
            skills_json=json.dumps(member["skills"]),
            experience_level=str(member["experience_level"]),
            sprint_capacity_hours=int(member["sprint_capacity_hours"]),  # type: ignore[arg-type]
            assigned_hours=int(member["assigned_hours"]),  # type: ignore[arg-type]
            availability_status=str(member["availability_status"]),
            timezone=str(member["timezone"]),
            domain_tags_json=json.dumps(member["domain_tags"]),
            past_performance_notes=str(member["past_performance_notes"]),
            github_username=str(member["github_username"]),
        )
        db.add(tm)
        created.append(tm)
    await db.commit()
    for tm in created:
        await db.refresh(tm)
    return created


async def upsert_team_member(
    db: AsyncSession,
    user_id: str,
    *,
    name: str,
    role: str = "Software Engineer",
    skills: list[str] | None = None,
    experience_level: str = "mid",
    sprint_capacity_hours: int = 32,
    assigned_hours: int = 0,
    availability_status: str = "available",
    domain_tags: list[str] | None = None,
    github_username: str = "",
) -> TeamMember:
    existing = (
        await db.execute(
            select(TeamMember).where(TeamMember.user_id == user_id, TeamMember.name == name.strip())
        )
    ).scalar_one_or_none()
    if existing is None:
        existing = TeamMember(
            user_id=user_id,
            name=name.strip(),
            role=role,
            skills_json=json.dumps(skills or []),
            experience_level=experience_level,
            sprint_capacity_hours=sprint_capacity_hours,
            assigned_hours=assigned_hours,
            availability_status=availability_status,
            domain_tags_json=json.dumps(domain_tags or []),
            github_username=github_username,
        )
        db.add(existing)
    else:
        existing.role = role
        if skills is not None:
            existing.skills_json = json.dumps(skills)
        existing.experience_level = experience_level
        existing.sprint_capacity_hours = sprint_capacity_hours
        existing.assigned_hours = assigned_hours
        existing.availability_status = availability_status
        if domain_tags is not None:
            existing.domain_tags_json = json.dumps(domain_tags)
        if github_username:
            existing.github_username = github_username
    await db.commit()
    await db.refresh(existing)
    return existing


def _extract_ticket_key(text: str) -> str:
    m = _TICKET_RE.search(text.upper())
    if m:
        return m.group(1)
    num_m = _TRAILING_NUM_RE.search(text)
    if num_m:
        return num_m.group(1)
    return ""


async def _find_matching_task(
    db: AsyncSession, user_id: str, project_id: str, ticket_hint: str, title_hint: str = ""
) -> Task | None:
    tasks = list(
        (
            await db.execute(
                select(Task).where(Task.user_id == user_id, Task.project_id == project_id)
            )
        )
        .scalars()
        .all()
    )
    if not tasks:
        return None
    if ticket_hint:
        low_hint = ticket_hint.lower()
        for t in tasks:
            if t.ticket_key and t.ticket_key.lower() == low_hint:
                return t
        for t in tasks:
            if t.ticket_key and low_hint.isdigit() and t.ticket_key.lower().endswith(f"-{low_hint}"):
                return t
    if title_hint:
        low_title = title_hint.lower()
        for t in tasks:
            if any(w in t.title.lower() for w in low_title.split() if len(w) > 3):
                return t
    return None


async def recommend_task_assignment(
    db: AsyncSession, user_id: str, project_id: str, task_id: str
) -> AssignmentRecommendation | None:
    proj = (
        await db.execute(select(Project).where(Project.id == project_id, Project.user_id == user_id))
    ).scalar_one_or_none()
    task = (
        await db.execute(select(Task).where(Task.id == task_id, Task.user_id == user_id))
    ).scalar_one_or_none()
    if proj is None or task is None:
        return None

    team = await list_team_members(db, user_id)
    req_skills = [s.lower() for s in _safe_json_list(task.required_skills_json)]
    if not req_skills:
        words = re.findall(r"[a-zA-Z0-9+#.-]{3,}", f"{task.title} {task.description or ''}".lower())
        req_skills = words[:8]

    exp_weight = {"junior": 6, "mid": 12, "senior": 18, "lead": 20}
    scored: list[tuple[float, TeamMember, dict[str, object]]] = []
    for tm in team:
        if tm.availability_status == "on_leave":
            continue
        tm_skills = [s.lower() for s in _safe_json_list(tm.skills_json)]
        tm_domains = [d.lower() for d in _safe_json_list(tm.domain_tags_json)]
        skill_hits = [s for s in req_skills if any(s in ts or ts in s for ts in tm_skills)]
        domain_hits = [d for d in req_skills if any(d in td or td in d for td in tm_domains)]
        free_hours = max(0, tm.sprint_capacity_hours - tm.assigned_hours)
        est_hours = max(1.0, round((task.estimated_minutes or 60) / 60.0, 1))

        skill_score = len(skill_hits) * 20.0 + len(domain_hits) * 12.0
        capacity_score = min(25.0, free_hours * 1.2)
        if free_hours < est_hours:
            capacity_score -= 10.0
        avail_bonus = 10.0 if tm.availability_status == "available" else 3.0
        prio_bonus = exp_weight.get(tm.experience_level, 10) if task.priority in {"high", "urgent"} else 10
        total = round(skill_score + capacity_score + avail_bonus + prio_bonus, 1)
        scored.append(
            (
                total,
                tm,
                {
                    "skill_hits": skill_hits,
                    "domain_hits": domain_hits,
                    "free_hours": free_hours,
                    "availability": tm.availability_status,
                    "total_score": total,
                },
            )
        )

    scored.sort(key=lambda item: item[0], reverse=True)
    if not scored:
        return None

    best_score, assignee, best_meta = scored[0]
    reviewer_name = scored[1][1].name if len(scored) > 1 else assignee.name
    hits_text = ", ".join(best_meta["skill_hits"]) or assignee.role  # type: ignore[arg-type]
    rationale = (
        f"Recommend assigning '{task.title}' to {assignee.name} ({best_meta['free_hours']}h available this sprint, "
        f"matched {hits_text}; score={best_score}). Suggest {reviewer_name} as code reviewer. "
        "Awaiting human manager approval before committing workload."
    )
    rec = AssignmentRecommendation(
        project_id=proj.id,
        task_id=task.id,
        user_id=user_id,
        recommended_assignee=assignee.name,
        recommended_reviewer=reviewer_name,
        rationale=rationale,
        score_breakdown_json=json.dumps({tm.name: meta for _, tm, meta in scored}),
        status="pending",
    )
    db.add(rec)
    await _log_audit(
        db,
        proj.id,
        user_id,
        action="assignment_recommended",
        actor="ai_copilot",
        fact_vs_suggestion="suggestion",
        detail=rationale,
        citations=[f"task:{task.ticket_key or task.id}"],
    )
    await db.commit()
    await db.refresh(rec)
    return rec


async def decide_task_assignment(
    db: AsyncSession,
    user_id: str,
    recommendation_id: str,
    *,
    approved: bool,
    override_assignee: str | None = None,
    decided_by: str = "manager",
) -> AssignmentRecommendation | None:
    rec = (
        await db.execute(
            select(AssignmentRecommendation).where(
                AssignmentRecommendation.id == recommendation_id,
                AssignmentRecommendation.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if rec is None:
        return None

    rec.status = "approved" if approved else "rejected"
    rec.decided_by = decided_by
    rec.decided_at = datetime.now(UTC)

    final_assignee = (override_assignee or "").strip() or rec.recommended_assignee
    if approved:
        task = (
            await db.execute(select(Task).where(Task.id == rec.task_id, Task.user_id == user_id))
        ).scalar_one_or_none()
        if task is not None:
            task.assignee_name = final_assignee
            task.reviewer_name = rec.recommended_reviewer
            tm = (
                await db.execute(
                    select(TeamMember).where(
                        TeamMember.user_id == user_id, TeamMember.name == final_assignee
                    )
                )
            ).scalar_one_or_none()
            if tm is not None:
                tm.assigned_hours += max(1, round((task.estimated_minutes or 60) / 60))

    await _log_audit(
        db,
        rec.project_id,
        user_id,
        action="assignment_decision",
        actor=decided_by,
        fact_vs_suggestion="human_decision",
        detail=(
            f"Human {'approved' if approved else 'rejected'} assignment for task {rec.task_id}"
            + (f" -> assigned to {final_assignee}" if approved else "")
        ),
        citations=[f"recommendation:{rec.id}"],
    )
    await db.commit()
    await db.refresh(rec)
    return rec


async def ingest_github_event(
    db: AsyncSession,
    user_id: str,
    project_id: str,
    *,
    event_type: str,
    payload: dict[str, object],
) -> dict[str, object] | None:
    proj = (
        await db.execute(select(Project).where(Project.id == project_id, Project.user_id == user_id))
    ).scalar_one_or_none()
    if proj is None:
        return None

    repo_name = str(payload.get("repo_name") or proj.github_repo or "org/repo")
    actor = str(payload.get("actor") or payload.get("sender") or "developer")
    branch_name = str(payload.get("branch_name") or payload.get("ref") or "")
    commit_sha = str(payload.get("commit_sha") or payload.get("sha") or "")
    pr_number_raw = payload.get("pr_number")
    pr_number = int(pr_number_raw) if isinstance(pr_number_raw, int) else None
    title = str(payload.get("title") or payload.get("message") or event_type)
    ticket_hint = str(payload.get("ticket_key") or "").strip() or _extract_ticket_key(
        f"{branch_name} {title}"
    )
    ci_status = str(payload.get("ci_status") or ("failing" if event_type == "ci_failed" else "none"))
    files_changed = int(payload.get("files_changed_count") or 0)
    merged = bool(payload.get("merged", False))

    linked_task = await _find_matching_task(db, user_id, proj.id, ticket_hint, title)
    actions_taken: list[str] = []

    if event_type == "issues.opened" and linked_task is None:
        urgent = any(k in title.lower() for k in ("payment", "500", "crash", "security", "urgent"))
        new_key = ticket_hint or f"PROJ-{int(datetime.now(UTC).timestamp()) % 1000}"
        linked_task = Task(
            user_id=user_id,
            project_id=proj.id,
            title=title[:240],
            description=str(payload.get("body") or "Auto-drafted from GitHub issue"),
            priority="high" if urgent else "medium",
            status="pending",
            scope="WORK",
            ticket_key=new_key,
            task_type="bug" if "bug" in title.lower() or "error" in title.lower() else "task",
        )
        db.add(linked_task)
        await db.flush()
        actions_taken.append(f"Created task {new_key} (priority={linked_task.priority})")
    elif event_type in {"create_branch", "create"} and linked_task is not None:
        linked_task.linked_branch = branch_name
        if linked_task.status in {"pending", "proposed", "open"}:
            linked_task.status = "in_progress"
        actions_taken.append(f"Linked branch '{branch_name}' and moved {linked_task.ticket_key or linked_task.title} to In Progress")
    elif event_type == "push":
        if linked_task is not None and commit_sha:
            linked_task.status = "in_progress" if linked_task.status == "pending" else linked_task.status
        if files_changed >= 12:
            proj.scope_changes_count += 1
            actions_taken.append("Detected large push (>=12 files) and incremented scope change tracking")
    elif event_type == "pull_request.opened":
        if linked_task is not None:
            if pr_number is not None:
                linked_task.linked_pr_number = pr_number
            if branch_name:
                linked_task.linked_branch = branch_name
            actions_taken.append(f"Linked PR #{pr_number or '?'} and queued reviewer check")
    elif event_type in {"workflow_run", "ci_failed"} and ci_status == "failing":
        proj.health_status = "at_risk"
        proj.risk_summary = f"CI failure on {branch_name or repo_name}: {title}"
        if linked_task is not None:
            linked_task.ci_status = "failing"
            linked_task.status = "blocked"
            linked_task.blocker_reason = f"CI failed: {title}"
        actions_taken.append("Flagged CI failure risk and marked linked task blocked")
    elif event_type == "workflow_run" and ci_status == "passing":
        if linked_task is not None:
            linked_task.ci_status = "passing"
            if linked_task.status == "blocked":
                linked_task.status = "in_progress"
                linked_task.blocker_reason = ""
        actions_taken.append("Verified CI passing")
    elif event_type == "pull_request.closed" and merged:
        if linked_task is not None:
            # Guardrail: PR merge moves task to ready_for_qa, NOT auto-closed to completed!
            linked_task.status = "ready_for_qa"
            linked_task.ci_status = "passing" if ci_status != "failing" else "failing"
            actions_taken.append(
                f"PR #{pr_number or '?'} merged -> moved {linked_task.ticket_key or linked_task.title} to ready_for_qa (human QA/release approval still required)"
            )
    elif event_type == "deployment":
        actions_taken.append(f"Deployment recorded ({ci_status or 'completed'}) for {repo_name}")

    summary_text = (
        f"[{event_type}] {title}"
        + (f" ({'; '.join(actions_taken)})" if actions_taken else "")
    )
    ev = GitHubDeliveryEvent(
        project_id=proj.id,
        user_id=user_id,
        event_type=event_type,
        repo_name=repo_name,
        actor=actor,
        branch_name=branch_name,
        commit_sha=commit_sha,
        pr_number=pr_number,
        title=title[:250],
        summary=summary_text,
        linked_ticket_key=(linked_task.ticket_key if linked_task else ticket_hint),
        ci_status=ci_status,
        files_changed_count=files_changed,
        raw_payload_json=_scrub_secrets(json.dumps(payload)),
    )
    db.add(ev)
    await _log_audit(
        db,
        proj.id,
        user_id,
        action=f"github:{event_type}",
        actor=actor,
        fact_vs_suggestion="fact",
        detail=summary_text,
        citations=[f"repo:{repo_name}"] + ([f"pr:{pr_number}"] if pr_number else []),
    )
    await db.commit()
    await db.refresh(ev)
    return {
        "event_id": ev.id,
        "event_type": ev.event_type,
        "linked_ticket_key": ev.linked_ticket_key,
        "actions_taken": actions_taken,
        "summary": ev.summary,
    }


def _read_local_git_sync() -> tuple[str, list[tuple[str, str, str]]]:
    branch = "main"
    commits: list[tuple[str, str, str]] = []
    try:
        br = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            check=False,
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            timeout=5,
        )
        if br.returncode == 0 and br.stdout.strip():
            branch = br.stdout.strip()
        log_res = subprocess.run(
            ["git", "log", "-n", "5", "--pretty=format:%h|%an|%s"],
            check=False,
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            timeout=5,
        )
        if log_res.returncode == 0:
            for line in log_res.stdout.splitlines():
                parts = line.split("|", 2)
                if len(parts) == 3:
                    commits.append((parts[0].strip(), parts[1].strip(), parts[2].strip()))
    except Exception as exc:
        logger.debug("Local git read skipped: %s", exc)
    return branch, commits


async def sync_local_git_activity(
    db: AsyncSession, user_id: str, project_id: str
) -> dict[str, object] | None:
    """Safely read local git commits & active branch (read-only) into GitHubDeliveryEvent."""
    proj = (
        await db.execute(select(Project).where(Project.id == project_id, Project.user_id == user_id))
    ).scalar_one_or_none()
    if proj is None:
        return None

    existing_shas = set(
        (
            await db.execute(
                select(GitHubDeliveryEvent.commit_sha).where(
                    GitHubDeliveryEvent.project_id == proj.id,
                    GitHubDeliveryEvent.commit_sha != "",
                )
            )
        )
        .scalars()
        .all()
    )

    branch, commits = await asyncio.to_thread(_read_local_git_sync)

    added = 0
    for sha, author, msg in commits:
        if sha in existing_shas:
            continue
        ev = GitHubDeliveryEvent(
            project_id=proj.id,
            user_id=user_id,
            event_type="push",
            repo_name=proj.github_repo or Path(PROJECT_ROOT).name,
            actor=author,
            branch_name=branch,
            commit_sha=sha,
            title=msg[:240],
            summary=f"Local git commit {sha} on {branch}: {_scrub_secrets(msg)}",
            linked_ticket_key=_extract_ticket_key(msg),
            ci_status="none",
        )
        db.add(ev)
        added += 1

    if added:
        await _log_audit(
            db,
            proj.id,
            user_id,
            action="local_git_sync",
            actor="ai_copilot",
            fact_vs_suggestion="fact",
            detail=f"Synced {added} recent commit(s) from local branch {branch}.",
            citations=[f"branch:{branch}"],
        )
        await db.commit()

    return {"synced_commits": added, "branch": branch}


async def compute_project_intelligence(
    db: AsyncSession, user_id: str, project_id: str
) -> dict[str, object] | None:
    proj = (
        await db.execute(select(Project).where(Project.id == project_id, Project.user_id == user_id))
    ).scalar_one_or_none()
    if proj is None:
        return None

    tasks = list(
        (
            await db.execute(
                select(Task).where(Task.user_id == user_id, Task.project_id == proj.id)
            )
        )
        .scalars()
        .all()
    )
    events = list(
        (
            await db.execute(
                select(GitHubDeliveryEvent)
                .where(GitHubDeliveryEvent.project_id == proj.id, GitHubDeliveryEvent.user_id == user_id)
                .order_by(GitHubDeliveryEvent.created_at.desc())
                .limit(25)
            )
        )
        .scalars()
        .all()
    )
    recs = list(
        (
            await db.execute(
                select(AssignmentRecommendation)
                .where(
                    AssignmentRecommendation.project_id == proj.id,
                    AssignmentRecommendation.user_id == user_id,
                )
                .order_by(AssignmentRecommendation.created_at.desc())
                .limit(15)
            )
        )
        .scalars()
        .all()
    )

    total_tasks = len(tasks)
    completed_count = sum(1 for t in tasks if t.status == "completed")
    qa_ready_count = sum(1 for t in tasks if t.status == "ready_for_qa")
    blocked_list = [t for t in tasks if t.status == "blocked"]
    in_progress_count = sum(1 for t in tasks if t.status == "in_progress")

    completion_pct = round(((completed_count + qa_ready_count * 0.75) / total_tasks) * 100) if total_tasks else 0
    ci_runs = [e for e in events if e.ci_status in {"passing", "failing"}]
    ci_pass_rate = (
        round((sum(1 for e in ci_runs if e.ci_status == "passing") / len(ci_runs)) * 100)
        if ci_runs
        else 100
    )
    pr_count = sum(1 for e in events if e.event_type.startswith("pull_request"))
    deploy_count = sum(1 for e in events if e.event_type == "deployment")

    if blocked_list or any(e.ci_status == "failing" for e in ci_runs[:2]):
        computed_health = "blocked" if len(blocked_list) >= 2 else "at_risk"
    else:
        computed_health = "on_track"

    risk_notes = []
    if blocked_list:
        risk_notes.append(
            f"{len(blocked_list)} blocked task(s): "
            + ", ".join(t.blocker_reason or t.title for t in blocked_list[:3])
        )
    if ci_pass_rate < 100:
        risk_notes.append(f"CI pass rate at {ci_pass_rate}% across recent runs")
    if proj.risk_summary and proj.risk_summary not in " | ".join(risk_notes):
        risk_notes.append(proj.risk_summary)

    return {
        "project_id": proj.id,
        "name": proj.name,
        "goal": proj.objectives or proj.description or proj.name,
        "business_outcome": proj.business_outcome or proj.objectives or "",
        "sprint_name": proj.sprint_name,
        "deadline": proj.deadline,
        "health_status": computed_health,
        "completion_percent": completion_pct,
        "risk_summary": " | ".join(risk_notes) if risk_notes else "No active delivery blockers detected.",
        "metrics": {
            "task_completion_rate_pct": completion_pct,
            "completed_tasks": completed_count,
            "ready_for_qa_tasks": qa_ready_count,
            "in_progress_tasks": in_progress_count,
            "blocked_tasks_count": len(blocked_list),
            "ci_pass_rate_pct": ci_pass_rate,
            "pull_requests_tracked": pr_count,
            "deployments_tracked": deploy_count,
            "scope_change_count": proj.scope_changes_count,
            "metrics_policy": "Delivery flow metrics only (excludes raw commit count/LOC per developer).",
        },
        "tasks": [
            {
                "id": t.id,
                "ticket_key": t.ticket_key,
                "title": t.title,
                "task_type": t.task_type,
                "priority": t.priority,
                "status": t.status,
                "assignee_name": t.assignee_name,
                "reviewer_name": t.reviewer_name,
                "linked_branch": t.linked_branch,
                "linked_pr_number": t.linked_pr_number,
                "ci_status": t.ci_status,
                "blocker_reason": t.blocker_reason,
                "required_skills": _safe_json_list(t.required_skills_json),
                "estimated_minutes": t.estimated_minutes,
            }
            for t in tasks
        ],
        "recent_events": [
            {
                "id": e.id,
                "event_type": e.event_type,
                "actor": e.actor,
                "branch_name": e.branch_name,
                "pr_number": e.pr_number,
                "title": e.title,
                "summary": e.summary,
                "linked_ticket_key": e.linked_ticket_key,
                "ci_status": e.ci_status,
                "created_at": e.created_at.isoformat(),
            }
            for e in events
        ],
        "pending_recommendations": [
            {
                "id": r.id,
                "task_id": r.task_id,
                "recommended_assignee": r.recommended_assignee,
                "recommended_reviewer": r.recommended_reviewer,
                "rationale": r.rationale,
                "status": r.status,
            }
            for r in recs
        ],
    }


async def generate_audience_update(
    db: AsyncSession, user_id: str, project_id: str, audience: str = "team_lead"
) -> dict[str, object] | None:
    intel = await compute_project_intelligence(db, user_id, project_id)
    if intel is None:
        return None
    metrics: dict[str, object] = intel["metrics"]  # type: ignore[assignment]
    tasks: list[dict[str, object]] = intel["tasks"]  # type: ignore[assignment]
    events: list[dict[str, object]] = intel["recent_events"]  # type: ignore[assignment]

    facts = [
        f"Completion: {intel['completion_percent']}% ({metrics['completed_tasks']} completed, {metrics['ready_for_qa_tasks']} ready for QA).",
        f"Health status: {intel['health_status']} | Blocked tasks: {metrics['blocked_tasks_count']} | CI pass rate: {metrics['ci_pass_rate_pct']}%.",
        f"Tracked GitHub activity: {len(events)} event(s), {metrics['pull_requests_tracked']} PR event(s), {metrics['deployments_tracked']} deployment(s).",
    ]
    blocked_titles = [t["title"] for t in tasks if t["status"] == "blocked"]
    suggestions = []
    if blocked_titles:
        suggestions.append(f"AI Suggestion: Unblock '{blocked_titles[0]}' and schedule owner pairing before QA freeze.")
    unassigned = [t["title"] for t in tasks if not t["assignee_name"] and t["status"] != "completed"]
    if unassigned:
        suggestions.append(f"AI Suggestion: Generate skill-matched assignment recommendations for unassigned task '{unassigned[0]}'.")
    if not suggestions:
        suggestions.append("AI Suggestion: Maintain current review turnaround and proceed to QA sign-off on ready items.")

    style_map = {
        "developer": f"Daily Standup ({intel['sprint_name']}): Done={metrics['completed_tasks']}, QA Ready={metrics['ready_for_qa_tasks']}, In Progress={metrics['in_progress_tasks']}. Blockers: {', '.join(blocked_titles) or 'None'}.",
        "team_lead": f"Sprint Status — {intel['name']} ({intel['sprint_name']}): {intel['completion_percent']}% complete ({intel['health_status']}). CI pass rate {metrics['ci_pass_rate_pct']}%, scope changes={metrics['scope_change_count']}. {intel['risk_summary']}",
        "product_manager": f"Feature & Release Readiness — {intel['name']}: {metrics['ready_for_qa_tasks']} item(s) merged & awaiting QA verification. Outcome target: {intel['business_outcome'] or intel['goal']}.",
        "executive": f"Executive Brief — {intel['name']}: Status={intel['health_status']} ({intel['completion_percent']}% complete, deadline={intel['deadline'] or 'TBD'}). Primary risk: {intel['risk_summary']}",
        "client": f"Client Milestone Update — {intel['name']}: {metrics['completed_tasks']} deliverable(s) completed and {metrics['ready_for_qa_tasks']} entering final QA demo verification.",
    }
    summary = style_map.get(audience, style_map["team_lead"])
    await _log_audit(
        db,
        project_id,
        user_id,
        action=f"status_update:{audience}",
        actor="ai_copilot",
        fact_vs_suggestion="suggestion",
        detail=summary,
        citations=[f"project:{project_id}"],
    )
    await db.commit()
    return {
        "project_id": project_id,
        "audience": audience,
        "summary": summary,
        "verified_facts": facts,
        "ai_suggestions": suggestions,
        "citations": [f"project:{intel['name']}"] + [f"event:{e['id']}" for e in events[:3]],
    }


async def generate_technical_doc(
    db: AsyncSession,
    user_id: str,
    project_id: str,
    doc_type: str = "api_docs",
    focus_query: str = "router",
) -> dict[str, object] | None:
    intel = await compute_project_intelligence(db, user_id, project_id)
    if intel is None:
        return None

    hits = search_source_code(focus_query.strip() or "projects", folder="backend", limit=8)
    matches: list[dict[str, object]] = hits.get("matches", [])  # type: ignore[assignment]
    citations = sorted({str(m["file"]) for m in matches[:4]})
    snippets: list[str] = []
    for rel in citations[:2]:
        excerpt = read_source_file(rel, start_line=1, end_line=45)
        if excerpt.get("found"):
            snippets.append(f"### Source: {rel}\n```python\n{_scrub_secrets(str(excerpt['content'])[:900])}\n```")

    events: list[dict[str, object]] = intel["recent_events"]  # type: ignore[assignment]
    tasks: list[dict[str, object]] = intel["tasks"]  # type: ignore[assignment]
    title_map = {
        "api_docs": f"API Documentation — {intel['name']} ({focus_query})",
        "architecture": f"System Architecture — {intel['name']}",
        "onboarding": f"Developer Onboarding Guide — {intel['name']}",
        "deployment_runbook": f"Deployment & Incident Runbook — {intel['name']}",
        "release_notes": f"Release Notes — {intel['name']} ({intel['sprint_name']})",
        "decision_record": f"Architecture Decision Record (ADR) — {intel['name']}",
        "test_plan": f"Verification & QA Test Plan — {intel['name']}",
    }
    doc_title = title_map.get(doc_type, title_map["api_docs"])
    markdown = (
        f"# {doc_title}\n\n"
        f"- **Project Goal:** {intel['goal']}\n"
        f"- **Health / Completion:** {intel['health_status']} ({intel['completion_percent']}%)\n"
        f"- **Tracked PRs / Events:** {len(events)} | **Ready for QA:** {sum(1 for t in tasks if t['status'] == 'ready_for_qa')}\n\n"
        f"## Grounded Scope & Evidence\n"
        + "\n".join(f"- Task `{t['ticket_key'] or t['id'][:6]}` ({t['status']}): {t['title']}" for t in tasks[:6])
        + "\n\n## Verified Repository Context (Secrets Redacted)\n"
        + ("\n\n".join(snippets) if snippets else f"Matched query `{focus_query}` across repository citations.")
    )

    settings = get_settings()
    if settings.gemini_configured:
        try:
            client = genai.Client(api_key=settings.GEMINI_API_KEY)
            prompt = (
                f"Generate concise, citation-backed {doc_type} markdown for '{intel['name']}' "
                f"focused on '{focus_query}'. Ground strictly in these facts (never invent endpoints or secrets):\n{markdown[:3500]}"
            )
            resp = await client.aio.models.generate_content(model=settings.GEMINI_TEXT_MODEL, contents=prompt)
            if resp.text:
                markdown = _scrub_secrets(resp.text.strip())
        except Exception as exc:
            logger.debug("Gemini doc enhancement skipped: %s", exc)

    await _log_audit(
        db,
        project_id,
        user_id,
        action=f"doc_generated:{doc_type}",
        actor="ai_copilot",
        fact_vs_suggestion="suggestion",
        detail=f"Generated {doc_type} grounded in {len(citations)} file citation(s).",
        citations=citations,
    )
    await db.commit()
    return {
        "project_id": project_id,
        "doc_type": doc_type,
        "title": doc_title,
        "markdown": _scrub_secrets(markdown),
        "citations": citations,
        "secrets_redacted": True,
    }


async def run_code_assistance(
    db: AsyncSession,
    user_id: str,
    project_id: str,
    *,
    mode: str = "debug",
    prompt: str,
    file_path: str = "",
) -> dict[str, object] | None:
    proj = (
        await db.execute(select(Project).where(Project.id == project_id, Project.user_id == user_id))
    ).scalar_one_or_none()
    if proj is None:
        return None

    citations: list[str] = []
    code_excerpt = ""
    if file_path.strip():
        res = read_source_file(file_path.strip(), start_line=1, end_line=80)
        if res.get("found"):
            citations.append(str(res["file"]))
            code_excerpt = _scrub_secrets(str(res["content"]))
    else:
        kw = next((w for w in prompt.split() if len(w) >= 4), "projects")
        search_res = search_source_code(kw, folder="backend", limit=5)
        for m in search_res.get("matches", [])[:3]:  # type: ignore[union-attr]
            citations.append(f"{m['file']}:{m['line']}")

    low = prompt.lower()
    if mode == "debug" and ("500" in low or "duplicate" in low or "payment" in low or "refresh" in low):
        analysis = (
            "Likely duplicate / non-idempotent write submission on retry or refresh. "
            "Add an idempotency key check, wrap the state mutation inside an atomic DB transaction, "
            "and return HTTP 409 Conflict (or the stored prior response) on duplicate submissions."
        )
        suggestion = (
            "# Idempotency guardrail pattern\n"
            "existing = await db.execute(select(Record).where(Record.idempotency_key == key))\n"
            "if existing.scalar_one_or_none():\n"
            "    raise HTTPException(status_code=409, detail='Duplicate request already processed')"
        )
    elif mode == "test_cases":
        analysis = f"Recommended unit & integration test matrix for '{prompt[:120]}':"
        suggestion = (
            "1. Happy path returns 200/201 and persists expected state.\n"
            "2. Duplicate/idempotent retry returns 409 without side-effect duplication.\n"
            "3. Secret/unauthorized access check enforces 401/403 & redacts sensitive config."
        )
    else:
        analysis = (
            f"Repo-contextual {mode} guidance for '{prompt[:140]}' grounded in project '{proj.name}'. "
            + (f"Inspected {citations[0]}." if citations else "No write operations performed (read-only analysis).")
        )
        suggestion = code_excerpt[:800] or f"# Targeted {mode} checklist:\n- Keep mutations transactional\n- Validate inputs at FastAPI boundary\n- Add regression pytest before merge"

    settings = get_settings()
    if settings.gemini_configured:
        try:
            client = genai.Client(api_key=settings.GEMINI_API_KEY)
            llm_prompt = (
                f"Provide concise {mode} engineering advice for project '{proj.name}'. Question: {prompt}. "
                f"Context snippet (redacted): {code_excerpt[:1500]}"
            )
            resp = await client.aio.models.generate_content(model=settings.GEMINI_TEXT_MODEL, contents=llm_prompt)
            if resp.text:
                analysis = _scrub_secrets(resp.text.strip())
        except Exception as exc:
            logger.debug("Gemini code assist fallback: %s", exc)

    await _log_audit(
        db,
        proj.id,
        user_id,
        action=f"code_assist:{mode}",
        actor="ai_copilot",
        fact_vs_suggestion="suggestion",
        detail=f"Mode={mode}: {prompt[:160]}",
        citations=citations,
    )
    await db.commit()
    return {
        "project_id": proj.id,
        "mode": mode,
        "read_only": True,
        "analysis": analysis,
        "suggested_snippet": suggestion,
        "citations": citations,
    }


async def answer_delivery_question(
    db: AsyncSession, user_id: str, project_id: str, question: str
) -> dict[str, object] | None:
    intel = await compute_project_intelligence(db, user_id, project_id)
    if intel is None:
        return None
    low = question.lower()
    tasks: list[dict[str, object]] = intel["tasks"]  # type: ignore[assignment]
    events: list[dict[str, object]] = intel["recent_events"]  # type: ignore[assignment]
    metrics: dict[str, object] = intel["metrics"]  # type: ignore[assignment]

    if "capacity" in low or "who" in low or "assign" in low:
        team = await list_team_members(db, user_id)
        avail = [
            f"{tm.name} ({max(0, tm.sprint_capacity_hours - tm.assigned_hours)}h free, status={tm.availability_status}, skills={', '.join(_safe_json_list(tm.skills_json)[:4])})"
            for tm in team
            if tm.availability_status != "on_leave"
        ]
        answer = "Available sprint capacity: " + "; ".join(avail)
        citations = ["team_members"]
    elif "block" in low or "risk" in low or "behind" in low:
        blocked = [t for t in tasks if t["status"] == "blocked"]
        answer = (
            f"Project health is {intel['health_status']}. "
            f"Blocked tasks ({len(blocked)}): "
            + (", ".join(f"{t['title']} ({t['blocker_reason'] or 'no reason'})" for t in blocked) or "None")
            + f". Risk summary: {intel['risk_summary']}"
        )
        citations = [f"task:{t['ticket_key'] or t['id']}" for t in blocked] or [f"project:{project_id}"]
    elif "changed" in low or "pr" in low or "week" in low:
        answer = (
            f"Tracked {len(events)} GitHub/git event(s): "
            + ("; ".join(e["summary"] for e in events[:4]) if events else "No GitHub events ingested yet.")
        )
        citations = [f"event:{e['id']}" for e in events[:4]]
    else:
        answer = (
            f"{intel['name']} ({intel['sprint_name']}): {intel['completion_percent']}% complete ({intel['health_status']}), "
            f"{metrics['ready_for_qa_tasks']} task(s) ready for QA, {metrics['blocked_tasks_count']} blocked, "
            f"CI pass rate {metrics['ci_pass_rate_pct']}%."
        )
        citations = [f"project:{project_id}"]

    return {
        "project_id": project_id,
        "question": question,
        "answer": answer,
        "citations": citations,
        "fact_vs_suggestion": "fact",
    }


async def list_audit_logs(
    db: AsyncSession, user_id: str, project_id: str, limit: int = 30
) -> list[DeliveryAuditLog]:
    return list(
        (
            await db.execute(
                select(DeliveryAuditLog)
                .where(
                    DeliveryAuditLog.project_id == project_id,
                    DeliveryAuditLog.user_id == user_id,
                )
                .order_by(DeliveryAuditLog.created_at.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
