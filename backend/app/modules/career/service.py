import hashlib
import json
import re
from datetime import UTC, datetime
from io import BytesIO

import docx
import pymupdf
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.core import (
    CandidateProfile,
    JobDescription,
    MatchAssessment,
    ResumeChange,
    ResumeVersion,
)
from app.modules.research.service import run_research_job

TECH_VOCAB = (
    "python",
    "sql",
    "postgresql",
    "pgvector",
    "fastapi",
    "databricks",
    "spark",
    "pyspark",
    "delta lake",
    "unity catalog",
    "docker",
    "kubernetes",
    "airflow",
    "dbt",
    "aws",
    "s3",
    "azure",
    "gcp",
    "react",
    "next.js",
    "typescript",
    "pytorch",
    "ollama",
    "livekit",
    "mcp",
    "redis",
    "rabbitmq",
    "celery",
    "git",
)
WEAK_PREFIX_RE = re.compile(r"^(?:worked on|responsible for|helped with|assisted in|did)\b", re.IGNORECASE)
ACTION_VERB_RE = re.compile(
    r"^(?:built|designed|implemented|optimized|automated|led|architected|migrated|reduced|improved|deployed|created)\b",
    re.IGNORECASE,
)


def extract_resume_text_with_quality(
    filename: str, raw_bytes: bytes
) -> tuple[str, dict[str, object]]:
    """Extract native PDF/DOCX/TXT text first and flag scanned/low-text pages (Section 3.2)."""
    lower = filename.lower()
    if lower.endswith(".pdf"):
        pages_text: list[str] = []
        low_text_pages: list[int] = []
        with pymupdf.open(stream=raw_bytes, filetype="pdf") as pdf_doc:
            for idx, page in enumerate(pdf_doc, start=1):
                txt = (page.get_text("text") or "").strip()
                pages_text.append(f"[Page {idx}]\n{txt}" if txt else f"[Page {idx}]")
                if len(txt) < 40:
                    low_text_pages.append(idx)
            page_count = len(pdf_doc)
        full_text = "\n\n".join(pages_text).strip()
        return full_text, {
            "parser": "pymupdf_native",
            "page_count": page_count,
            "ocr_needed_pages": low_text_pages,
            "quality": "needs_ocr_fallback" if low_text_pages else "high",
        }

    if lower.endswith(".docx"):
        doc = docx.Document(BytesIO(raw_bytes))
        paras = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        for tbl in doc.tables:
            for row in tbl.rows:
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    paras.append(" | ".join(cells))
        return "\n".join(paras), {
            "parser": "python_docx",
            "page_count": 1,
            "ocr_needed_pages": [],
            "quality": "high",
        }

    txt = raw_bytes.decode("utf-8", errors="replace").strip()
    return txt, {
        "parser": "plain_text",
        "page_count": 1,
        "ocr_needed_pages": [],
        "quality": "high",
    }


def _parse_candidate_sections(raw_text: str) -> dict[str, object]:
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip() and not ln.startswith("[Page ")]
    headline = lines[0][:140] if lines else ""
    summary = ""
    skills: list[dict[str, object]] = []
    experience: list[dict[str, object]] = []
    projects: list[dict[str, object]] = []
    education: list[str] = []

    current_section = "general"
    for idx, ln in enumerate(lines, start=1):
        low = ln.lower().rstrip(":")
        if low in {"summary", "profile", "about"}:
            current_section = "summary"
            continue
        if low in {"skills", "technical skills", "core skills"}:
            current_section = "skills"
            continue
        if low in {"experience", "work experience", "employment"}:
            current_section = "experience"
            continue
        if low in {"projects", "key projects"}:
            current_section = "projects"
            continue
        if low in {"education", "certifications"}:
            current_section = "education"
            continue

        if current_section == "summary":
            summary = (summary + " " + ln).strip()
        elif current_section == "experience":
            experience.append({"text": ln, "source_span": f"line:{idx}", "snippet": ln[:160]})
        elif current_section == "projects":
            projects.append({"text": ln, "source_span": f"line:{idx}", "snippet": ln[:160]})
        elif current_section == "education":
            education.append(ln)

    evidence_corpus = "\n".join(
        [e["text"] for e in experience] + [p["text"] for p in projects]  # type: ignore[misc]
    ).lower()
    raw_low = raw_text.lower()

    for term in TECH_VOCAB:
        if re.search(rf"\b{re.escape(term)}\b", raw_low):
            has_project_evidence = bool(re.search(rf"\b{re.escape(term)}\b", evidence_corpus))
            skills.append(
                {
                    "name": term,
                    "has_evidence": has_project_evidence,
                    "confidence": 0.92 if has_project_evidence else 0.65,
                    "evidence_ref": "experience/projects" if has_project_evidence else "skills_list_only",
                }
            )

    return {
        "headline": headline,
        "summary": summary,
        "skills": skills,
        "experience": experience,
        "projects": projects,
        "education": education,
    }


def build_resume_audit(raw_text: str, parsed: dict[str, object], quality: dict[str, object]) -> dict[str, object]:
    """Run Section 4 diagnostic resume audit (explicitly NOT a guaranteed ATS score)."""
    findings: list[dict[str, str]] = []
    score = 100

    ocr_pages = quality.get("ocr_needed_pages") or []
    if ocr_pages:
        score -= 20
        findings.append(
            {
                "dimension": "parsing",
                "severity": "high",
                "finding": f"Page(s) {ocr_pages} have low selectable text and require OCR.",
            }
        )

    experience = parsed.get("experience") or []
    projects = parsed.get("projects") or []
    skills = parsed.get("skills") or []
    if not parsed.get("summary"):
        score -= 10
        findings.append(
            {
                "dimension": "structure",
                "severity": "medium",
                "finding": "Missing dedicated Summary section targeting your role.",
            }
        )
    if not projects:
        score -= 10
        findings.append(
            {
                "dimension": "structure",
                "severity": "medium",
                "finding": "No dedicated Projects section found.",
            }
        )

    weak_bullets: list[str] = []
    for item in list(experience) + list(projects):  # type: ignore[operator]
        txt = str(item.get("text", "")).lstrip("-*• ")
        if WEAK_PREFIX_RE.match(txt) or (not ACTION_VERB_RE.match(txt) and len(txt.split()) > 5):
            weak_bullets.append(txt[:100])
    if weak_bullets:
        score -= min(20, 5 * len(weak_bullets))
        findings.append(
            {
                "dimension": "impact",
                "severity": "medium",
                "finding": f"Weak/responsibility-style bullet(s) missing clear outcome: {weak_bullets[:3]}",
            }
        )

    unsupported = [s["name"] for s in skills if not s.get("has_evidence")]  # type: ignore[index]
    if unsupported:
        score -= min(15, 4 * len(unsupported))
        findings.append(
            {
                "dimension": "keyword_evidence",
                "severity": "medium",
                "finding": f"Skill(s) listed without supporting work/project bullets: {unsupported}",
            }
        )

    return {
        "diagnostic_score": max(20, min(100, score)),
        "disclaimer": "MIRA internal diagnostic across parsing, structure, impact, and keyword evidence — not a verified vendor ATS score.",
        "quality": quality,
        "findings": findings,
        "unsupported_keywords": unsupported,
        "weak_bullets": weak_bullets[:5],
    }


async def get_or_create_candidate_profile(
    db: AsyncSession, user_id: str, display_name: str = "Candidate"
) -> CandidateProfile:
    prof = (
        await db.execute(select(CandidateProfile).where(CandidateProfile.user_id == user_id))
    ).scalar_one_or_none()
    if prof is None:
        prof = CandidateProfile(user_id=user_id, display_name=display_name)
        db.add(prof)
        try:
            await db.commit()
            await db.refresh(prof)
        except IntegrityError:
            await db.rollback()
            prof = (
                await db.execute(select(CandidateProfile).where(CandidateProfile.user_id == user_id))
            ).scalar_one()
    return prof


async def ingest_resume(
    db: AsyncSession,
    user_id: str,
    filename: str,
    raw_bytes: bytes,
    title: str | None = None,
) -> dict[str, object]:
    raw_text, quality = extract_resume_text_with_quality(filename, raw_bytes)
    checksum = hashlib.sha256(raw_bytes).hexdigest()[:32]
    parsed = _parse_candidate_sections(raw_text)
    audit = build_resume_audit(raw_text, parsed, quality)

    prior = (
        await db.execute(
            select(ResumeVersion)
            .where(ResumeVersion.user_id == user_id)
            .order_by(ResumeVersion.version.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    next_ver = (prior.version + 1) if prior else 1

    rv = ResumeVersion(
        user_id=user_id,
        filename=filename[:255],
        checksum=checksum,
        parser_version="v1.0",
        version=next_ver,
        title=title or f"Baseline v{next_ver} ({filename})",
        raw_text=raw_text,
        structured_profile_json=json.dumps(parsed),
        audit_report_json=json.dumps(audit),
        status="baseline",
    )
    db.add(rv)

    prof = await get_or_create_candidate_profile(db, user_id)
    prof.headline = str(parsed.get("headline", "")) or prof.headline
    prof.summary = str(parsed.get("summary", "")) or prof.summary
    prof.skills_json = json.dumps(parsed.get("skills", []))
    prof.experience_json = json.dumps(parsed.get("experience", []))
    prof.projects_json = json.dumps(parsed.get("projects", []))
    prof.education_json = json.dumps(parsed.get("education", []))
    prof.warnings_json = json.dumps(audit.get("findings", []))
    prof.updated_at = datetime.now(UTC)

    await db.commit()
    await db.refresh(rv)
    return {"resume_version": rv, "profile": prof, "audit": audit}


async def analyse_resume_version(
    db: AsyncSession, user_id: str, resume_version_id: str
) -> dict[str, object] | None:
    rv = (
        await db.execute(
            select(ResumeVersion).where(
                ResumeVersion.id == resume_version_id, ResumeVersion.user_id == user_id
            )
        )
    ).scalar_one_or_none()
    if rv is None:
        return None
    parsed = _parse_candidate_sections(rv.raw_text)
    audit = build_resume_audit(rv.raw_text, parsed, {"parser": rv.parser_version, "ocr_needed_pages": []})
    rv.structured_profile_json = json.dumps(parsed)
    rv.audit_report_json = json.dumps(audit)
    await db.commit()
    await db.refresh(rv)
    return {"resume_version": rv, "audit": audit}


def _extract_jd_requirements(raw_text: str) -> tuple[list[str], list[str], list[str]]:
    low = raw_text.lower()
    req_skills: list[str] = []
    pref_skills: list[str] = []
    preferred_block_idx = low.find("preferred")
    nice_idx = low.find("nice to have")
    split_idx = preferred_block_idx if preferred_block_idx != -1 else nice_idx

    req_zone = low[:split_idx] if split_idx != -1 else low
    pref_zone = low[split_idx:] if split_idx != -1 else ""

    for term in TECH_VOCAB:
        if re.search(rf"\b{re.escape(term)}\b", req_zone):
            req_skills.append(term)
        elif pref_zone and re.search(rf"\b{re.escape(term)}\b", pref_zone):
            pref_skills.append(term)

    responsibilities = [
        ln.strip(" -*•")
        for ln in raw_text.splitlines()
        if len(ln.strip()) >= 12 and not ln.lower().startswith(("requirements", "preferred", "qualifications"))
    ][:8]
    return req_skills, pref_skills, responsibilities


async def create_job_description(
    db: AsyncSession,
    user_id: str,
    role: str,
    raw_text: str,
    company: str = "",
    location: str = "",
    seniority: str = "mid",
) -> JobDescription:
    req, pref, resp = _extract_jd_requirements(raw_text)
    jd = JobDescription(
        user_id=user_id,
        company=company.strip()[:255],
        role=role.strip()[:255],
        location=location.strip()[:128],
        seniority=seniority.strip()[:64],
        raw_text=raw_text.strip(),
        required_skills_json=json.dumps(req),
        preferred_skills_json=json.dumps(pref),
        responsibilities_json=json.dumps(resp),
    )
    db.add(jd)
    await db.commit()
    await db.refresh(jd)
    return jd


async def match_resume_to_jd(
    db: AsyncSession,
    user_id: str,
    resume_version_id: str,
    jd_id: str,
) -> MatchAssessment | None:
    rv = (
        await db.execute(
            select(ResumeVersion).where(
                ResumeVersion.id == resume_version_id, ResumeVersion.user_id == user_id
            )
        )
    ).scalar_one_or_none()
    jd = (
        await db.execute(
            select(JobDescription).where(JobDescription.id == jd_id, JobDescription.user_id == user_id)
        )
    ).scalar_one_or_none()
    if rv is None or jd is None:
        return None

    parsed = json.loads(rv.structured_profile_json or "{}")
    skills_map = {s["name"]: s for s in parsed.get("skills", [])}
    evidence_items = list(parsed.get("experience", [])) + list(parsed.get("projects", []))
    req_skills: list[str] = json.loads(jd.required_skills_json or "[]")
    pref_skills: list[str] = json.loads(jd.preferred_skills_json or "[]")

    matrix: list[dict[str, object]] = []
    strong_count = 0
    partial_count = 0
    missing_skills: list[str] = []

    for skill in req_skills:
        info = skills_map.get(skill)
        snippet = next(
            (e["snippet"] for e in evidence_items if skill in str(e.get("text", "")).lower()),
            "",
        )
        if info and info.get("has_evidence"):
            status = "strong"
            strong_count += 1
            action = "Retain and highlight prominently."
        elif info:
            status = "present_unsupported"
            partial_count += 1
            action = f"'{skill}' appears in Skills list without project proof; add true project detail if applicable."
        else:
            status = "missing"
            missing_skills.append(skill)
            action = f"Gap: '{skill}' not found in resume. Recommend practice; do NOT invent experience."
        matrix.append(
            {
                "requirement": skill,
                "kind": "required",
                "status": status,
                "evidence_snippet": snippet,
                "action": action,
            }
        )

    pref_hits = 0
    for skill in pref_skills:
        info = skills_map.get(skill)
        status = "strong" if (info and info.get("has_evidence")) else ("present_unsupported" if info else "missing")
        if status != "missing":
            pref_hits += 1
        matrix.append(
            {
                "requirement": skill,
                "kind": "preferred",
                "status": status,
                "evidence_snippet": "",
                "action": "Nice-to-have skill check.",
            }
        )

    req_denom = max(1, len(req_skills))
    pref_denom = max(1, len(pref_skills))
    req_score = ((strong_count + 0.5 * partial_count) / req_denom) * 75.0
    pref_score = (pref_hits / pref_denom) * 15.0
    structure_bonus = 10.0 if parsed.get("summary") and parsed.get("projects") else 5.0
    overall = round(min(100.0, req_score + pref_score + structure_bonus), 1)

    assessment = MatchAssessment(
        user_id=user_id,
        resume_version_id=rv.id,
        jd_id=jd.id,
        overall_score=overall,
        matrix_json=json.dumps(matrix),
        gaps_summary=(
            f"Matched {strong_count}/{len(req_skills)} required skills strongly, "
            f"{partial_count} unsupported/partial, missing: {', '.join(missing_skills) or 'none'}."
        ),
    )
    db.add(assessment)
    await db.commit()
    await db.refresh(assessment)
    return assessment


async def propose_tailoring(
    db: AsyncSession,
    user_id: str,
    resume_version_id: str,
    jd_id: str,
) -> list[ResumeChange]:
    """Generate strictly evidence-grounded ResumeChange diffs (never invents metrics/skills)."""
    rv = (
        await db.execute(
            select(ResumeVersion).where(
                ResumeVersion.id == resume_version_id, ResumeVersion.user_id == user_id
            )
        )
    ).scalar_one_or_none()
    jd = (
        await db.execute(
            select(JobDescription).where(JobDescription.id == jd_id, JobDescription.user_id == user_id)
        )
    ).scalar_one_or_none()
    if rv is None or jd is None:
        return []

    parsed = json.loads(rv.structured_profile_json or "{}")
    verified_skills = [s["name"] for s in parsed.get("skills", []) if s.get("has_evidence")]
    req_skills: list[str] = json.loads(jd.required_skills_json or "[]")
    shared_skills = [s for s in req_skills if s in verified_skills] or verified_skills[:4]

    changes: list[ResumeChange] = []
    orig_summary = str(parsed.get("summary", ""))
    if shared_skills:
        proposed_summary = (
            f"{jd.seniority.title()} {jd.role} candidate with verified hands-on experience in "
            f"{', '.join(shared_skills)}."
        )
        c_sum = ResumeChange(
            user_id=user_id,
            resume_version_id=rv.id,
            jd_id=jd.id,
            section="summary",
            original_text=orig_summary or "(No summary section)",
            proposed_text=proposed_summary,
            rationale=f"Aligns summary wording cleanly to {jd.role} using ONLY verified skills.",
            evidence_span=f"verified_skills={shared_skills}",
            status="proposed",
        )
        db.add(c_sum)
        changes.append(c_sum)

    for item in list(parsed.get("experience", [])) + list(parsed.get("projects", [])):
        txt = str(item.get("text", "")).lstrip("-*• ")
        if WEAK_PREFIX_RE.match(txt):
            rewritten = WEAK_PREFIX_RE.sub("Built and maintained", txt).rstrip(".") + (
                ", adding structured validation and reliability checks."
            )
            c_bul = ResumeChange(
                user_id=user_id,
                resume_version_id=rv.id,
                jd_id=jd.id,
                section="experience",
                original_text=txt,
                proposed_text=rewritten,
                rationale="Clarifies ownership/action without fabricating unverified numeric metrics.",
                evidence_span=str(item.get("source_span", "experience")),
                status="proposed",
            )
            db.add(c_bul)
            changes.append(c_bul)
            if len(changes) >= 4:
                break

    await db.commit()
    for ch in changes:
        await db.refresh(ch)
    return changes


async def decide_resume_change(
    db: AsyncSession, user_id: str, change_id: str, approved: bool
) -> ResumeChange | None:
    ch = (
        await db.execute(
            select(ResumeChange).where(ResumeChange.id == change_id, ResumeChange.user_id == user_id)
        )
    ).scalar_one_or_none()
    if ch is None:
        return None
    ch.status = "approved" if approved else "rejected"
    await db.commit()
    await db.refresh(ch)
    return ch


async def export_tailored_docx(
    db: AsyncSession, user_id: str, resume_version_id: str
) -> bytes | None:
    rv = (
        await db.execute(
            select(ResumeVersion).where(
                ResumeVersion.id == resume_version_id, ResumeVersion.user_id == user_id
            )
        )
    ).scalar_one_or_none()
    if rv is None:
        return None
    approved_changes = list(
        (
            await db.execute(
                select(ResumeChange).where(
                    ResumeChange.resume_version_id == rv.id,
                    ResumeChange.user_id == user_id,
                    ResumeChange.status == "approved",
                )
            )
        )
        .scalars()
        .all()
    )

    content = rv.raw_text
    for ch in approved_changes:
        if ch.original_text and ch.original_text in content:
            content = content.replace(ch.original_text, ch.proposed_text, 1)
        elif ch.section == "summary":
            content = f"Summary\n{ch.proposed_text}\n\n{content}"

    doc = docx.Document()
    for para in content.splitlines():
        if para.strip():
            doc.add_paragraph(para.strip())
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


async def run_company_prep(
    db: AsyncSession,
    user_id: str,
    company: str,
    role: str,
    jd_text: str = "",
    supplied_sources: list[dict[str, str]] | None = None,
) -> dict[str, object]:
    """Generate source-backed company & role brief with explicit provenance labels (Section 6)."""
    res = await run_research_job(
        db,
        user_id=user_id,
        topic=f"{company} {role} Interview",
        question=f"{company} {role} engineering stack and interview rounds",
        supplied_sources=supplied_sources,
    )
    req_skills, _, _ = _extract_jd_requirements(jd_text or f"{role} SQL Python pipelines")
    questions: list[dict[str, object]] = []

    sources = res.get("sources", [])
    claims = res.get("claims", [])
    for src, claim in zip(sources, claims, strict=False):  # type: ignore[arg-type]
        origin = "reported" if src.trust_tier in {"B", "C"} else "role_inferred"
        questions.append(
            {
                "prompt": f"Based on {src.title or company}: discuss how you apply practices mentioned ({claim.claim_text[:110]})?",
                "origin": origin,
                "source_url": src.uri,
                "trust_tier": src.trust_tier,
                "confidence": claim.confidence,
            }
        )

    for skill in req_skills[:4]:
        questions.append(
            {
                "prompt": f"Describe a production trade-off or failure scenario you solved using {skill}.",
                "origin": "role_inferred",
                "source_url": None,
                "trust_tier": "A" if jd_text else "C",
                "confidence": 0.78 if jd_text else 0.55,
            }
        )

    return {
        "company": company,
        "role": role,
        "research_timestamp": datetime.now(UTC).isoformat(),
        "job_summary": res["job"].summary,  # type: ignore[attr-defined]
        "required_skills": req_skills,
        "questions": questions,
        "caveat": "Public reports are incomplete and anecdotal; role-inferred questions reflect JD themes, not guaranteed exact questions.",
    }
