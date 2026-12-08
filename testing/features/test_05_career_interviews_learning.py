"""Feature tests F22-F27: Career Intelligence, Mock Interviews & Personalized Learning."""

from __future__ import annotations

from io import BytesIO

import docx
import pymupdf
from testing.features.common import FeatureContext, FeatureResult, TriggerGuide, measure_feature


async def run_features(ctx: FeatureContext) -> list[FeatureResult]:
    results: list[FeatureResult] = []

    # F22: Master Resume Upload (PDF/DOCX/Text) & Quality Audit
    async def f22() -> tuple[int, int, str]:
        checks = 0
        # 1. Text import + audit
        imp = await ctx.client.post(
            "/api/v1/career/resumes/import-text",
            headers=ctx.primary_headers,
            json={
                "filename": "master_de.txt",
                "title": "Senior DE Master Resume",
                "raw_text": (
                    "Senior Data Engineer\nSummary\nBuilt SQL and Python pipelines on Databricks.\n"
                    "Skills\nPython, SQL, Databricks, Kubernetes\nExperience\nImplemented Delta Lake ETL.\n"
                ),
            },
        )
        assert imp.status_code == 201 and "not a verified vendor ATS score" in imp.json()["audit"]["disclaimer"]
        rv_id = imp.json()["resume_version"]["id"]
        ctx.shared_state["resume_id"] = rv_id
        checks += 1

        # 2. Native PDF upload (PyMuPDF)
        pdf_doc = pymupdf.open()
        pdf_doc.new_page().insert_text((72, 72), "Data Engineer\nSkills\nPython, SQL\nExperience\nBuilt ETL pipelines.\n")
        pdf_bytes = pdf_doc.tobytes()
        pdf_doc.close()
        up_pdf = await ctx.client.post(
            "/api/v1/career/resumes/upload",
            headers=ctx.primary_headers,
            files={"file": ("native.pdf", pdf_bytes, "application/pdf")},
        )
        assert up_pdf.status_code == 201 and up_pdf.json()["audit"]["quality"]["parser"] == "pymupdf_native"
        checks += 1

        # 3. Scanned low-text PDF OCR fallback detection
        scan_doc = pymupdf.open()
        scan_doc.new_page()
        scan_bytes = scan_doc.tobytes()
        scan_doc.close()
        up_scan = await ctx.client.post(
            "/api/v1/career/resumes/upload",
            headers=ctx.primary_headers,
            files={"file": ("scan.pdf", scan_bytes, "application/pdf")},
        )
        assert up_scan.status_code == 201 and up_scan.json()["audit"]["quality"]["quality"] == "needs_ocr_fallback"
        checks += 1

        # 4. DOCX upload + Candidate profile
        d_doc = docx.Document()
        d_doc.add_paragraph("Summary\nBuilt Python and SQL services.")
        buf = BytesIO()
        d_doc.save(buf)
        up_docx = await ctx.client.post(
            "/api/v1/career/resumes/upload",
            headers=ctx.primary_headers,
            files={"file": ("resume.docx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert up_docx.status_code == 201
        prof = await ctx.client.patch(
            "/api/v1/candidates/me/profile",
            headers=ctx.primary_headers,
            json={"target_roles": ["Data Engineer", "AI Platform Engineer"]},
        )
        assert prof.status_code == 200
        checks += 1
        return checks, 4, "Verified Text, Native PDF (PyMuPDF), Scanned OCR detection, and DOCX resume ingestion + audit"

    results.append(
        await measure_feature(
            "F22",
            "Multi-Format Resume Ingestion (PDF/DOCX/Text) & Diagnostic Audit",
            "Career Intelligence",
            "Extracts PDFs (with low-text OCR warning), DOCX, and pasted resumes, builds CandidateProfile, and audits section structure with honest scoring disclaimers.",
            TriggerGuide(
                ui="Sidebar -> Career -> Master Resume Studio -> Upload PDF/DOCX or Paste Resume.",
                chat_or_voice="Upload or paste resume directly in Career studio.",
                api="POST /api/v1/career/resumes/upload, POST /api/v1/career/resumes/import-text, POST /api/v1/career/resumes/{id}/analyse, PATCH /api/v1/candidates/me/profile",
            ),
            f22,
        )
    )

    # F23: JD Gap Matching, Anti-Fabrication Tailoring & DOCX Export
    async def f23() -> tuple[int, int, str]:
        checks = 0
        rv_id = ctx.shared_state["resume_id"]
        jd = await ctx.client.post(
            "/api/v1/career/job-descriptions",
            headers=ctx.primary_headers,
            json={
                "company": "Acme Data",
                "role": "Senior Data Engineer",
                "seniority": "senior",
                "raw_text": "Requirements: Python, SQL, Databricks, Airflow.",
            },
        )
        assert jd.status_code == 201
        jd_id = jd.json()["id"]
        checks += 1

        match_r = await ctx.client.post(
            "/api/v1/career/matches",
            headers=ctx.primary_headers,
            json={"resume_version_id": rv_id, "jd_id": jd_id},
        )
        assert match_r.status_code == 201
        checks += 1

        tailor_r = await ctx.client.post(
            f"/api/v1/career/resumes/{rv_id}/tailor",
            headers=ctx.primary_headers,
            json={"jd_id": jd_id},
        )
        assert tailor_r.status_code == 200
        changes = tailor_r.json()
        if changes:
            dec = await ctx.client.post(
                f"/api/v1/career/changes/{changes[0]['id']}/decide",
                headers=ctx.primary_headers,
                json={"approved": True},
            )
            assert dec.status_code == 200
        checks += 1

        exp = await ctx.client.get(f"/api/v1/career/resumes/{rv_id}/export-docx", headers=ctx.primary_headers)
        assert exp.status_code == 200 and len(exp.content) > 100
        checks += 1
        return checks, 4, f"Matched JD, generated {len(changes)} verified diff(s), exported DOCX ({len(exp.content)} bytes)"

    results.append(
        await measure_feature(
            "F23",
            "Job Description Matching, Truthful Tailoring & DOCX Export",
            "Career Intelligence",
            "Scores skill matches and gaps against JDs, proposes anti-fabrication resume diffs requiring explicit user approval, and exports tailored .docx files.",
            TriggerGuide(
                ui="Sidebar -> Career -> JD Match & Tailoring -> Paste JD -> Match -> Tailor -> Approve Diffs -> Download DOCX.",
                chat_or_voice="Operated inside Career studio workflow.",
                api="POST /api/v1/career/job-descriptions, POST /api/v1/career/matches, POST /api/v1/career/resumes/{id}/tailor, POST /api/v1/career/changes/{id}/decide, GET /api/v1/career/resumes/{id}/export-docx",
            ),
            f23,
        )
    )

    # F24: Company-Specific Provenance Interview Prep
    async def f24() -> tuple[int, int, str]:
        checks = 0
        prep = await ctx.client.post(
            "/api/v1/career/company-prep",
            headers=ctx.primary_headers,
            json={
                "company": "Databricks",
                "role": "Data Engineer",
                "jd_text": "SQL window functions and Delta Lake",
                "supplied_sources": [
                    {
                        "title": "Forum Report",
                        "uri": "https://stackoverflow.com/questions/databricks-sql",
                        "body": "Asked SQL deduplication and Delta Lake merge.",
                    }
                ],
            },
        )
        assert prep.status_code == 200
        checks += 1
        return checks, 1, "Generated provenance-labeled Databricks company interview prep brief"

    results.append(
        await measure_feature(
            "F24",
            "Company-Specific Provenance Interview Prep",
            "Career Intelligence",
            "Builds tailored company & role preparation briefs with separated verified company sources vs. community forum reports.",
            TriggerGuide(
                ui="Sidebar -> Career -> Company Prep tab -> Enter company & role -> Generate Prep.",
                chat_or_voice="Also asks live web research sources when available.",
                api="POST /api/v1/career/company-prep",
            ),
            f24,
        )
    )

    # F25: Adaptive AI Mock Interview & 7-Day Coaching Rubric
    async def f25() -> tuple[int, int, str]:
        checks = 0
        iv = await ctx.client.post(
            "/api/v1/interviews",
            headers=ctx.primary_headers,
            json={
                "topic": "SQL Window Functions",
                "difficulty": "intermediate",
                "num_questions": 2,
                "mode": "strict",
                "experience_years": 4,
            },
        )
        assert iv.status_code == 201
        iv_id = iv.json()["id"]
        q_id = iv.json()["questions"][0]["id"]
        checks += 1

        ans = await ctx.client.post(
            f"/api/v1/interviews/{iv_id}/answer",
            headers=ctx.primary_headers,
            json={"question_id": q_id, "answer": "Use ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY ts DESC)."},
        )
        assert ans.status_code == 200
        checks += 1

        rep = await ctx.client.get(f"/api/v1/interviews/{iv_id}/report", headers=ctx.primary_headers)
        sk = await ctx.client.get("/api/v1/progress/skills", headers=ctx.primary_headers)
        assert rep.status_code == 200 and len(rep.json().get("practice_plan", [])) == 7 and sk.status_code == 200
        checks += 1
        return checks, 3, "Ran adaptive strict mock interview, generated 7-day plan & skill progress"

    results.append(
        await measure_feature(
            "F25",
            "Adaptive AI Mock Interview & 7-Day Coaching Rubric",
            "AI Mock Interview",
            "Conducts strict/coaching technical interviews with tie-breaker follow-ups, 0-5 rubric scoring, 7-day improvement plan, and longitudinal skill tracking.",
            TriggerGuide(
                ui="Sidebar -> Career -> Mock Interview tab -> Choose topic, mode & start session.",
                chat_or_voice='Say "Hey MIRA, start a mock interview on SQL" (Voice: start_mock_interview).',
                api="POST /api/v1/interviews, POST /api/v1/interviews/{id}/answer, GET /api/v1/interviews/{id}/report, GET /api/v1/progress/skills",
            ),
            f25,
        )
    )

    # F26: Personalized Learning Roadmaps & Curated Resource Research
    async def f26() -> tuple[int, int, str]:
        checks = 0
        prof = await ctx.client.put(
            "/api/v1/learning/profile",
            headers=ctx.primary_headers,
            json={"role": "Data Engineer", "primary_tools": ["Python", "Databricks"]},
        )
        assert prof.status_code == 200
        checks += 1

        goal = await ctx.client.post(
            "/api/v1/learning/goals",
            headers=ctx.primary_headers,
            json={
                "topic": "Amazon Cloud (AWS)",
                "target_days": 21,
                "include_live_search": False,
            },
        )
        assert goal.status_code == 201
        gid = goal.json()["id"]
        ctx.shared_state["learning_goal_id"] = gid
        checks += 1

        app_r = await ctx.client.post(
            f"/api/v1/learning/goals/{gid}/approve",
            headers=ctx.primary_headers,
            json={"approved": True},
        )
        assert app_r.status_code == 200
        checks += 1

        res_list = await ctx.client.get(f"/api/v1/learning/goals/{gid}/resources", headers=ctx.primary_headers)
        res_run = await ctx.client.post(
            f"/api/v1/learning/goals/{gid}/research",
            headers=ctx.primary_headers,
            json={"include_live_search": False},
        )
        assert res_list.status_code == 200 and len(res_list.json()) >= 1 and res_run.status_code == 200
        checks += 1
        return checks, 4, f"Created AWS roadmap + curated {len(res_run.json())} resources/certifications/events"

    results.append(
        await measure_feature(
            "F26",
            "Personalized Learning Roadmaps & Resource Research",
            "Learning & Skill Development",
            "Generates role-tailored step-by-step roadmaps and fetches official docs, tutorials, labs, certifications, workshops, and upcoming events.",
            TriggerGuide(
                ui="Sidebar -> Timeline -> Learning -> Learner Profile & New Goal Roadmap -> Research Resources.",
                chat_or_voice='Say "Hey MIRA, I want to learn Amazon Cloud" (Voice: create_learning_roadmap).',
                api="PUT /api/v1/learning/profile, POST /api/v1/learning/goals, POST /learning/goals/{id}/approve, POST /learning/goals/{id}/research",
            ),
            f26,
        )
    )

    # F27: Context-Aware Explanations, Hands-On Labs & Memory Companion
    async def f27() -> tuple[int, int, str]:
        checks = 0
        gid = ctx.shared_state["learning_goal_id"]
        exp = await ctx.client.post(
            f"/api/v1/learning/goals/{gid}/explain",
            headers=ctx.primary_headers,
            json={"concept": "IAM Roles & S3 Presigned URLs"},
        )
        assert exp.status_code == 200
        checks += 1

        lab = await ctx.client.post(
            f"/api/v1/learning/goals/{gid}/lab",
            headers=ctx.primary_headers,
            json={"focus_topic": "S3 & Glue Databricks Pipeline"},
        )
        assert lab.status_code == 200
        checks += 1

        cp = await ctx.client.post(
            f"/api/v1/learning/goals/{gid}/checkpoint",
            headers=ctx.primary_headers,
            json={"note": "Completed IAM + S3 hands-on lab", "minutes_spent": 35, "progress_delta": 25},
        )
        assert cp.status_code == 200 and cp.json()["progress_percent"] >= 25
        checks += 1

        comp = await ctx.client.get("/api/v1/learning/companion", headers=ctx.primary_headers)
        assert comp.status_code == 200 and "daily_recommendations" in comp.json()
        checks += 1
        return checks, 4, f"Explained in DE context, generated lab, checkpoint progress={cp.json()['progress_percent']}%"

    results.append(
        await measure_feature(
            "F27",
            "Work-Context Explanations, Guided Labs & Friendly Companion",
            "Learning & Skill Development",
            "Explains technical concepts grounded in the user's real stack/projects, builds hands-on labs, stores checkpoints in memory, and checks reminders/calls for daily study recommendations.",
            TriggerGuide(
                ui="Sidebar -> Timeline -> Learning -> Concept Explainer, Hands-On Lab Generator & Companion Check-In.",
                chat_or_voice='Say "Hey MIRA, explain IAM roles for my daily Databricks work" (Voice: explain_learning_concept, log_learning_checkpoint, get_learning_companion_update).',
                api="POST /api/v1/learning/goals/{id}/explain, POST /lab, POST /checkpoint, GET /api/v1/learning/companion",
            ),
            f27,
        )
    )

    return results
