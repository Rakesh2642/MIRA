# MIRA Career Intelligence & Mock Interview Module (v1.0 Architecture)

This document records MIRA's evidence-based, free/open-source Career Intelligence & Mock Interview implementation.

## 1. Core Principles & Limitations
- **Evidence before judgement:** Every extracted resume skill/role retains source provenance; unsupported keywords are flagged (`present_unsupported`) rather than treated as proven experience.
- **Anti-fabrication guardrail:** Resume tailoring proposes diffs (`ResumeChange`) grounded strictly in verified candidate facts and requires explicit user approval before committing or exporting DOCX.
- **ATS score caveat:** MIRA reports an internal diagnostic across parsing quality, structure, impact, keyword evidence, and readability—never claiming to predict vendor ATS outcomes.
- **Provenance labels for questions & company briefs:** `reported`, `repeatedly_reported`, `role_inferred`, `general_practice`, and `unverified`.

## 2. Free / Open-Source Stack Used
- **Resume & JD Extraction:** `PyMuPDF` (native PDF first) + `python-docx` (editable DOCX import and tailored resume export).
- **Local / Adaptive AI:** Ollama (`LLM_PROVIDER=ollama`) or Gemini (`gemini-2.5-flash`) with deterministic fallback banks and explainable rubrics.
- **Mock Interview Engine:** Persistent state (`in_progress -> completed`), modes (`realistic`, `practice`, `rapid_fire`, `deep_dive`, `company`, `resume`, `behavioural`), adaptive follow-ups, 7-dimension 0–5 rubric, 7-day coaching plan, and longitudinal skill trends (`/api/v1/progress/skills`).
